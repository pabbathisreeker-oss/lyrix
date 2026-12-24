"""Domain models for parsed lyrics and synchronization metadata."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class LyricsSyncType(Enum):
    """Granularity of genuine timing data present in a lyrics document."""

    WORD_SYNCED = "word_synced"
    LINE_SYNCED = "line_synced"
    PLAIN = "plain"
    INSTRUMENTAL = "instrumental"
    NONE = "none"

    @property
    def display_label(self) -> str:
        """Human-readable label for UI badges."""
        labels = {
            LyricsSyncType.WORD_SYNCED: "Word synchronized",
            LyricsSyncType.LINE_SYNCED: "Line synchronized",
            LyricsSyncType.PLAIN: "Plain",
            LyricsSyncType.INSTRUMENTAL: "Instrumental",
            LyricsSyncType.NONE: "No lyrics",
        }
        return labels[self]


class LyricsParseError(ValueError):
    """Raised when a lyrics document cannot be parsed safely."""


@dataclass(frozen=True, slots=True)
class LyricWord:
    """A single word or token with an authoritative start timestamp."""

    text: str
    start_ms: int
    end_ms: int | None = None


@dataclass(frozen=True, slots=True)
class LyricLine:
    """A single lyric line with optional line-level and word-level timing."""

    text: str
    start_ms: int | None = None
    end_ms: int | None = None
    words: tuple[LyricWord, ...] = ()

    @property
    def has_word_timing(self) -> bool:
        """Return True only when genuine word-level timestamps are present."""
        return len(self.words) > 0


@dataclass(frozen=True, slots=True)
class LyricsDocument:
    """Normalized lyrics document returned by parsing or cache retrieval."""

    sync_type: LyricsSyncType
    lines: tuple[LyricLine, ...] = ()
    plain_text: str = ""
    title: str = ""
    artist: str = ""
    album: str = ""
    duration_seconds: float | None = None
    instrumental: bool = False
    source: str = "lrclib"
    source_id: int | None = None
    raw_synced_lrc: str | None = None
    raw_lyricsfile: str | None = None
    from_cache: bool = False

    @property
    def has_lyrics(self) -> bool:
        """Return True if the document contains displayable lyrics text."""
        return bool(self.lines or self.plain_text.strip())

    @property
    def word_count_timed(self) -> int:
        """Return total number of words with genuine timing data."""
        return sum(len(line.words) for line in self.lines)
