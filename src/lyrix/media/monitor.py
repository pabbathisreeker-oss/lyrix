"""Background media monitoring service bridging providers to Qt signals."""

from __future__ import annotations

import asyncio
import threading

from PySide6.QtCore import QObject, Signal

from lyrix.core.logging_config import get_logger
from lyrix.core.models import (
    MediaSessionInfo,
    MediaSnapshot,
    MediaTrack,
    PlaybackStatus,
    ProviderState,
)
from lyrix.media.provider import MediaProvider

logger = get_logger(__name__)

DEFAULT_POLL_INTERVAL_SECONDS: float = 0.5


class MediaMonitorService(QObject):
    """Polls a ``MediaProvider`` off the GUI thread and emits Qt change events."""

    snapshot_changed = Signal(object)
    track_changed = Signal(object)
    playback_state_changed = Signal(object)
    sessions_changed = Signal(object)
    artwork_changed = Signal(object)

    def __init__(
        self,
        provider: MediaProvider,
        poll_interval_seconds: float = DEFAULT_POLL_INTERVAL_SECONDS,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._provider = provider
        self._poll_interval = max(0.1, poll_interval_seconds)

        self._thread: threading.Thread | None = None
        self._stop_event = threading.Event()
        self._latest_snapshot = MediaSnapshot(
            provider_state=ProviderState.INITIALIZING,
            connection_message=f"Starting {provider.name}...",
        )

        self._last_track_key: tuple[str, str, str, str] | None = None
        self._last_status: PlaybackStatus | None = None
        self._last_sessions: tuple[MediaSessionInfo, ...] | None = None
        self._last_artwork_bytes: bytes | None = None
        self._last_emit_signature: tuple[object, ...] | None = None
        self._loop: asyncio.AbstractEventLoop | None = None

    @property
    def latest_snapshot(self) -> MediaSnapshot:
        """Return the most recently captured media snapshot."""
        return self._latest_snapshot

    @property
    def is_running(self) -> bool:
        """Return True while the background polling thread is active."""
        return self._thread is not None and self._thread.is_alive()

    def start(self) -> None:
        """Start the background monitoring thread (idempotent)."""
        if self.is_running:
            return
        self._stop_event.clear()
        thread = threading.Thread(
            target=self._thread_entry,
            name="lyrix-media-monitor",
            daemon=True,
        )
        self._thread = thread
        thread.start()
        logger.info(
            "Started media monitor service (provider=%s, interval=%.2fs).",
            self._provider.name,
            self._poll_interval,
        )

    def stop(self, timeout_seconds: float = 2.0) -> None:
        """Stop the background monitoring thread cleanly."""
        self._stop_event.set()
        thread = self._thread
        if thread is not None and thread.is_alive():
            thread.join(timeout=timeout_seconds)
        self._thread = None
        logger.info("Stopped media monitor service.")

    def _thread_entry(self) -> None:
        """Run the dedicated asyncio event loop for media polling."""
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        self._loop = loop
        try:
            loop.run_until_complete(self._poll_loop())
        except Exception:
            logger.exception("Unhandled error in media monitor background loop.")
        finally:
            try:
                loop.run_until_complete(self._provider.close())
            except Exception as exc:
                logger.debug("Error closing media provider: %s", exc)
            self._loop = None
            loop.close()

    def toggle_play_pause(self) -> None:
        """Request play/pause toggle on the active media session."""
        if self._loop is not None and self._loop.is_running():
            asyncio.run_coroutine_threadsafe(self._provider.toggle_play_pause(), self._loop)

    def skip_next(self) -> None:
        """Request skipping to the next track on the active media session."""
        if self._loop is not None and self._loop.is_running():
            asyncio.run_coroutine_threadsafe(self._provider.skip_next(), self._loop)

    def skip_previous(self) -> None:
        """Request skipping to the previous track on the active media session."""
        if self._loop is not None and self._loop.is_running():
            asyncio.run_coroutine_threadsafe(self._provider.skip_previous(), self._loop)

    async def _poll_loop(self) -> None:
        """Initialize the provider and poll until stopped."""
        initialized = await self._provider.initialize()
        if not initialized:
            snapshot = await self._provider.get_snapshot()
            self._process_snapshot(snapshot)
            return

        while not self._stop_event.is_set():
            snapshot = await self._provider.get_snapshot()
            self._process_snapshot(snapshot)
            await asyncio.sleep(self._poll_interval)

    def _process_snapshot(self, snapshot: MediaSnapshot) -> None:
        """Diff incoming snapshots and emit granular Qt change signals."""
        self._latest_snapshot = snapshot

        track: MediaTrack | None = snapshot.track
        track_key = track.identity_key if track is not None else None
        if track_key != self._last_track_key:
            self._last_track_key = track_key
            if track is not None:
                logger.info(
                    "Track changed: %s — %s (%s)",
                    track.title or "<untitled>",
                    track.artist or "<unknown artist>",
                    snapshot.active_app_name or "Unknown App",
                )
            else:
                logger.info("Active track cleared.")
            self.track_changed.emit(track)

        if snapshot.playback_status != self._last_status:
            self._last_status = snapshot.playback_status
            logger.info(
                "Playback state changed: %s",
                snapshot.playback_status.display_label,
            )
            self.playback_state_changed.emit(snapshot.playback_status)

        if snapshot.available_sessions != self._last_sessions:
            self._last_sessions = snapshot.available_sessions
            self.sessions_changed.emit(snapshot.available_sessions)

        if snapshot.artwork_bytes != self._last_artwork_bytes:
            self._last_artwork_bytes = snapshot.artwork_bytes
            self.artwork_changed.emit(snapshot.artwork_bytes)

        rounded_pos = (
            int(snapshot.position_seconds)
            if snapshot.position_seconds is not None
            else None
        )
        rounded_dur = (
            int(snapshot.duration_seconds)
            if snapshot.duration_seconds is not None
            else None
        )
        signature = (
            snapshot.provider_state,
            snapshot.connection_message,
            track_key,
            snapshot.playback_status,
            rounded_pos,
            rounded_dur,
            snapshot.active_app_id,
            snapshot.available_sessions,
        )
        if signature != self._last_emit_signature:
            self._last_emit_signature = signature
            self.snapshot_changed.emit(snapshot)
