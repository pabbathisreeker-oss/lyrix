"""Windows GSMTC media detection provider using WinRT bindings."""

from __future__ import annotations

import sys
from collections.abc import Awaitable, Callable
from datetime import datetime, timedelta, timezone
from typing import Any

from lyrix.core.logging_config import get_logger
from lyrix.core.models import (
    MediaSessionInfo,
    MediaSnapshot,
    MediaTrack,
    PlaybackStatus,
    ProviderState,
    humanize_app_id,
)
from lyrix.media.provider import MediaProvider

logger = get_logger(__name__)

ManagerFactory = Callable[[], Awaitable[Any]]
ClockFunc = Callable[[], datetime]

_STATUS_MAP: dict[str, PlaybackStatus] = {
    "CLOSED": PlaybackStatus.CLOSED,
    "OPENED": PlaybackStatus.OPENED,
    "CHANGING": PlaybackStatus.CHANGING,
    "STOPPED": PlaybackStatus.STOPPED,
    "PLAYING": PlaybackStatus.PLAYING,
    "PAUSED": PlaybackStatus.PAUSED,
}

# Ignore epoch/sentinel timestamps that WinRT emits before a player reports time.
_MIN_VALID_YEAR = 2000


def _import_gsmtc_manager() -> Any | None:
    """Import the WinRT GSMTC session manager class when available."""
    if sys.platform != "win32":
        return None
    try:
        from winrt.windows.media.control import (
            GlobalSystemMediaTransportControlsSessionManager,
        )

        return GlobalSystemMediaTransportControlsSessionManager
    except ImportError:
        return None


def _map_playback_status(raw_status: Any) -> PlaybackStatus:
    """Convert a WinRT playback status enum or value to ``PlaybackStatus``."""
    if raw_status is None:
        return PlaybackStatus.UNKNOWN
    name = getattr(raw_status, "name", None)
    if isinstance(name, str):
        return _STATUS_MAP.get(name.upper(), PlaybackStatus.UNKNOWN)
    return PlaybackStatus.UNKNOWN


def _clean_text(value: Any) -> str:
    """Normalize nullable WinRT string metadata."""
    if not isinstance(value, str):
        return ""
    return value.strip()


def _timedelta_to_seconds(value: Any) -> float | None:
    """Convert a ``datetime.timedelta`` to non-negative seconds."""
    if isinstance(value, timedelta):
        secs = value.total_seconds()
        return secs if secs >= 0 else None
    return None


def _compute_position_and_duration(
    timeline: Any,
    playback_status: PlaybackStatus,
    now_utc: datetime,
) -> tuple[float | None, float | None]:
    """Extract track duration and extrapolated position from timeline properties."""
    if timeline is None:
        return None, None

    start_sec = _timedelta_to_seconds(getattr(timeline, "start_time", None)) or 0.0
    end_sec = _timedelta_to_seconds(getattr(timeline, "end_time", None))
    duration: float | None = None
    if end_sec is not None and end_sec > start_sec:
        duration = end_sec - start_sec

    position = _timedelta_to_seconds(getattr(timeline, "position", None))
    if position is not None and playback_status == PlaybackStatus.PLAYING:
        last_updated = getattr(timeline, "last_updated_time", None)
        if isinstance(last_updated, datetime) and last_updated.year >= _MIN_VALID_YEAR:
            if last_updated.tzinfo is None:
                last_updated = last_updated.replace(tzinfo=timezone.utc)
            delta = (now_utc - last_updated).total_seconds()
            if delta > 0:
                position += delta

    if position is not None:
        if position < 0:
            position = 0.0
        if duration is not None and position > duration:
            position = duration

    return position, duration


class WindowsGsmtcProvider(MediaProvider):
    """Detects media sessions and playback state via Windows GSMTC (WinRT).

    Uses only OS-level media transport controls and does not access any
    proprietary streaming service APIs.
    """

    def __init__(
        self,
        manager_factory: ManagerFactory | None = None,
        clock: ClockFunc | None = None,
    ) -> None:
        self._custom_manager_factory = manager_factory
        self._clock: ClockFunc = clock or (lambda: datetime.now(timezone.utc))
        self._manager: Any | None = None
        self._available: bool = False
        self._last_error: str | None = None
        self._cached_artwork_track_key: tuple[str, str, str, str] | None = None
        self._cached_artwork_bytes: bytes | None = None
        self._active_session: Any | None = None

    @property
    def name(self) -> str:
        """Return the provider display name."""
        return "Windows GSMTC"

    @property
    def is_available(self) -> bool:
        """Return whether the WinRT GSMTC API is usable on this system."""
        return self._available

    async def initialize(self) -> bool:
        """Acquire the GSMTC session manager asynchronously."""
        factory = self._custom_manager_factory
        if factory is None:
            manager_cls = _import_gsmtc_manager()
            if manager_cls is None:
                self._available = False
                self._last_error = (
                    "Windows GSMTC API is unavailable (requires Windows and winrt bindings)."
                )
                logger.warning(self._last_error)
                return False
            factory = manager_cls.request_async

        try:
            self._manager = await factory()
            self._available = self._manager is not None
            self._last_error = None if self._available else "GSMTC session manager returned None."
            if self._available:
                logger.info("Initialized Windows GSMTC media provider.")
            return self._available
        except Exception as exc:
            self._manager = None
            self._available = False
            self._last_error = f"Failed to initialize Windows GSMTC: {exc}"
            logger.exception("Failed to initialize Windows GSMTC.")
            return False

    async def get_snapshot(self) -> MediaSnapshot:
        """Poll the current GSMTC sessions and active playback information."""
        now_utc = self._clock()
        if not self._available or self._manager is None:
            return MediaSnapshot(
                provider_state=ProviderState.UNAVAILABLE,
                connection_message=self._last_error or "Windows GSMTC is unavailable.",
                timestamp_utc=now_utc,
            )

        try:
            raw_sessions = list(self._manager.get_sessions() or [])
        except Exception as exc:
            logger.warning("Failed to enumerate GSMTC sessions: %s", exc)
            return MediaSnapshot(
                provider_state=ProviderState.ERROR,
                connection_message=f"Could not read media sessions: {exc}",
                timestamp_utc=now_utc,
            )

        try:
            current_session = self._manager.get_current_session()
        except Exception as exc:
            logger.warning("Failed to retrieve current GSMTC session: %s", exc)
            current_session = None

        active_session = self._select_active_session(current_session, raw_sessions)
        active_app_id = self._safe_app_id(active_session) if active_session is not None else None

        session_infos = tuple(
            self._build_session_info(session, active_session)
            for session in raw_sessions
        )

        if active_session is None:
            self._active_session = None
            self._cached_artwork_track_key = None
            self._cached_artwork_bytes = None
            return MediaSnapshot(
                provider_state=ProviderState.NO_SESSION,
                connection_message="Connected · No media sessions detected",
                available_sessions=session_infos,
                timestamp_utc=now_utc,
            )

        self._active_session = active_session
        playback_status = self._safe_playback_status(active_session)
        title, artist, album, thumbnail_ref = await self._safe_media_properties_with_thumb(
            active_session
        )
        timeline = self._safe_timeline_properties(active_session)
        position_sec, duration_sec = _compute_position_and_duration(
            timeline, playback_status, now_utc
        )

        track = MediaTrack(
            title=title,
            artist=artist,
            album=album,
            duration_seconds=duration_sec,
            source_app_id=active_app_id,
        )
        # Read GSMTC thumbnail when the track changes, or retry if a player
        # exposes the thumbnail slightly after updating title/artist.
        if (
            track.identity_key != self._cached_artwork_track_key
            or (self._cached_artwork_bytes is None and thumbnail_ref is not None)
        ):
            self._cached_artwork_track_key = track.identity_key
            self._cached_artwork_bytes = await self._safe_read_thumbnail(thumbnail_ref)

        active_app_name = humanize_app_id(active_app_id)
        session_count = len(session_infos)
        plural = "session" if session_count == 1 else "sessions"

        return MediaSnapshot(
            provider_state=ProviderState.CONNECTED,
            connection_message=f"Connected · {session_count} {plural}",
            track=track,
            playback_status=playback_status,
            position_seconds=position_sec,
            duration_seconds=duration_sec,
            active_app_id=active_app_id,
            active_app_name=active_app_name,
            available_sessions=session_infos,
            artwork_bytes=self._cached_artwork_bytes,
            timestamp_utc=now_utc,
        )

    async def close(self) -> None:
        """Release the GSMTC session manager reference."""
        self._manager = None
        self._active_session = None
        self._available = False
        self._cached_artwork_track_key = None
        self._cached_artwork_bytes = None
        logger.debug("Closed Windows GSMTC media provider.")

    async def toggle_play_pause(self) -> bool:
        """Send play/pause toggle to the active GSMTC session."""
        session = self._active_session
        if session is None:
            return False
        try:
            return bool(await session.try_toggle_play_pause_async())
        except Exception as exc:
            logger.debug("GSMTC play/pause failed: %s", exc)
            return False

    async def skip_next(self) -> bool:
        """Skip to next track on the active GSMTC session."""
        session = self._active_session
        if session is None:
            return False
        try:
            return bool(await session.try_skip_next_async())
        except Exception as exc:
            logger.debug("GSMTC skip next failed: %s", exc)
            return False

    async def skip_previous(self) -> bool:
        """Skip to previous track on the active GSMTC session."""
        session = self._active_session
        if session is None:
            return False
        try:
            return bool(await session.try_skip_previous_async())
        except Exception as exc:
            logger.debug("GSMTC skip previous failed: %s", exc)
            return False

    def _select_active_session(
        self, current_session: Any | None, sessions: list[Any]
    ) -> Any | None:
        """Choose the most relevant active session.

        Prefers the OS-reported current session. If none is reported, prefers
        any currently playing session, otherwise falls back to the first session.
        """
        if current_session is not None:
            return current_session
        if not sessions:
            return None
        for session in sessions:
            if self._safe_playback_status(session) == PlaybackStatus.PLAYING:
                return session
        return sessions[0]

    def _build_session_info(self, session: Any, active_session: Any | None) -> MediaSessionInfo:
        """Build a normalized ``MediaSessionInfo`` from a WinRT session."""
        app_id = self._safe_app_id(session)
        is_active = session is active_session or (
            active_session is not None and app_id == self._safe_app_id(active_session)
        )
        return MediaSessionInfo(
            app_id=app_id,
            display_name=humanize_app_id(app_id),
            playback_status=self._safe_playback_status(session),
            is_active=is_active,
        )

    @staticmethod
    def _safe_app_id(session: Any) -> str:
        try:
            raw_id = getattr(session, "source_app_user_model_id", "")
            return _clean_text(raw_id) or "Unknown"
        except Exception:
            return "Unknown"

    @staticmethod
    def _safe_playback_status(session: Any) -> PlaybackStatus:
        try:
            info = session.get_playback_info()
            return _map_playback_status(getattr(info, "playback_status", None))
        except Exception as exc:
            logger.debug("Could not read playback info: %s", exc)
            return PlaybackStatus.UNKNOWN

    @staticmethod
    async def _safe_media_properties_with_thumb(
        session: Any,
    ) -> tuple[str, str, str, Any | None]:
        try:
            props = await session.try_get_media_properties_async()
            if props is None:
                return "", "", "", None
            return (
                _clean_text(getattr(props, "title", "")),
                _clean_text(getattr(props, "artist", "")),
                _clean_text(getattr(props, "album_title", "")),
                getattr(props, "thumbnail", None),
            )
        except Exception as exc:
            logger.debug("Could not read media properties: %s", exc)
            return "", "", "", None

    @staticmethod
    async def _safe_read_thumbnail(thumbnail_ref: Any | None) -> bytes | None:
        """Read raw image bytes from a WinRT ``IRandomAccessStreamReference``."""
        if thumbnail_ref is None:
            return None
        try:
            from winrt.windows.storage.streams import DataReader

            stream = await thumbnail_ref.open_read_async()
            try:
                size = int(getattr(stream, "size", 0))
                if size <= 0 or size > 20 * 1024 * 1024:
                    return None
                reader = DataReader(stream)
                try:
                    await reader.load_async(size)
                    buf = bytearray(size)
                    reader.read_bytes(buf)
                    return bytes(buf)
                finally:
                    reader.close()
            finally:
                close_fn = getattr(stream, "close", None)
                if callable(close_fn):
                    close_fn()
        except Exception as exc:
            logger.debug("Could not read GSMTC thumbnail stream: %s", exc)
            return None

    @staticmethod
    def _safe_timeline_properties(session: Any) -> Any | None:
        try:
            return session.get_timeline_properties()
        except Exception as exc:
            logger.debug("Could not read timeline properties: %s", exc)
            return None
