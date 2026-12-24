"""Shared domain models for media playback and detection."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum


class PlaybackStatus(Enum):
    """Normalized playback state across all media providers."""

    CLOSED = "closed"
    OPENED = "opened"
    CHANGING = "changing"
    STOPPED = "stopped"
    PLAYING = "playing"
    PAUSED = "paused"
    UNKNOWN = "unknown"

    @property
    def display_label(self) -> str:
        """Human-readable label suitable for status badges."""
        return self.value.capitalize()


class ProviderState(Enum):
    """Operational state of a media detection provider."""

    INITIALIZING = "initializing"
    CONNECTED = "connected"
    NO_SESSION = "no_session"
    UNAVAILABLE = "unavailable"
    ERROR = "error"

    @property
    def display_label(self) -> str:
        """Human-readable provider connection label."""
        labels = {
            ProviderState.INITIALIZING: "Initializing",
            ProviderState.CONNECTED: "Connected",
            ProviderState.NO_SESSION: "Connected · No Active Session",
            ProviderState.UNAVAILABLE: "Unavailable",
            ProviderState.ERROR: "Error",
        }
        return labels[self]


@dataclass(frozen=True, slots=True)
class MediaTrack:
    """Normalized track metadata exposed by a media provider."""

    title: str = ""
    artist: str = ""
    album: str = ""
    duration_seconds: float | None = None
    source_app_id: str | None = None

    @property
    def identity_key(self) -> tuple[str, str, str, str]:
        """Stable key used to detect track changes."""
        return (
            self.title.strip().casefold(),
            self.artist.strip().casefold(),
            self.album.strip().casefold(),
            (self.source_app_id or "").strip().casefold(),
        )

    @property
    def has_metadata(self) -> bool:
        """Return True when at least a title or artist is present."""
        return bool(self.title.strip() or self.artist.strip())


@dataclass(frozen=True, slots=True)
class MediaSessionInfo:
    """Summary of an available OS media session."""

    app_id: str
    display_name: str
    playback_status: PlaybackStatus = PlaybackStatus.UNKNOWN
    is_active: bool = False


@dataclass(frozen=True, slots=True)
class MediaSnapshot:
    """Point-in-time snapshot of media provider status and active playback."""

    provider_state: ProviderState = ProviderState.INITIALIZING
    connection_message: str = "Initializing media provider..."
    track: MediaTrack | None = None
    playback_status: PlaybackStatus = PlaybackStatus.UNKNOWN
    position_seconds: float | None = None
    duration_seconds: float | None = None
    active_app_id: str | None = None
    active_app_name: str | None = None
    available_sessions: tuple[MediaSessionInfo, ...] = ()
    artwork_bytes: bytes | None = None
    timestamp_utc: datetime = field(
        default_factory=lambda: datetime.now(timezone.utc)
    )


def format_duration(seconds: float | None) -> str:
    """Format a duration in seconds as ``m:ss`` or ``h:mm:ss``.

    Returns ``--:--`` when ``seconds`` is ``None`` or negative.
    """
    if seconds is None or seconds < 0:
        return "--:--"
    total_seconds = int(seconds)
    hours, remainder = divmod(total_seconds, 3600)
    minutes, secs = divmod(remainder, 60)
    if hours > 0:
        return f"{hours}:{minutes:02d}:{secs:02d}"
    return f"{minutes}:{secs:02d}"


def humanize_app_id(app_id: str | None) -> str:
    """Convert a Windows AUMID or process identifier to a friendly app name."""
    if not app_id or not app_id.strip():
        return "Unknown App"

    cleaned = app_id.strip()
    lowered = cleaned.lower()

    known_apps: tuple[tuple[str, str], ...] = (
        ("spotify", "Spotify"),
        ("operasoftware.opera", "Opera"),
        ("opera", "Opera"),
        ("msedge", "Microsoft Edge"),
        ("chrome", "Google Chrome"),
        ("firefox", "Firefox"),
        ("brave", "Brave"),
        ("music.ui", "Windows Media Player"),
        ("zune", "Windows Media Player"),
        ("applemusic", "Apple Music"),
        ("itunes", "iTunes"),
        ("vlc", "VLC Media Player"),
        ("foobar2000", "foobar2000"),
        ("tidal", "TIDAL"),
        ("deezer", "Deezer"),
        ("youtube", "YouTube"),
    )
    for token, label in known_apps:
        if token in lowered:
            return label

    # Strip trailing ".exe" or package family suffixes for readability.
    if "!" in cleaned:
        cleaned = cleaned.split("!", 1)[0]
    if cleaned.lower().endswith(".exe"):
        cleaned = cleaned[:-4]
    segment = cleaned.split(".")[-1]
    return segment if segment and not segment.isdigit() else cleaned
