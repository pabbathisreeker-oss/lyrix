"""Monotonic-clock lyrics synchronization engine.

Uses media provider timeline updates as the authoritative anchor and a
monotonic clock solely to interpolate playback position smoothly between
updates. Never estimates word timestamps from line-level LRC data.
"""

from __future__ import annotations

import time
from bisect import bisect_right
from collections.abc import Callable
from dataclasses import dataclass

from lyrix.core.logging_config import get_logger
from lyrix.core.models import MediaSnapshot, PlaybackStatus
from lyrix.parsing.models import (
    LyricLine,
    LyricsDocument,
    LyricsSyncType,
    LyricWord,
)

logger = get_logger(__name__)

ClockFunc = Callable[[], float]
TrackKey = tuple[str, str, str, str]


@dataclass(frozen=True, slots=True)
class SyncState:
    """Resolved synchronization state for a given point in playback."""

    track_key: TrackKey | None
    sync_mode: LyricsSyncType
    position_ms: int
    active_line_index: int | None
    active_line: LyricLine | None
    active_word_index: int | None
    active_word: LyricWord | None
    next_line: LyricLine | None
    is_playing: bool
    timing_offset_ms: int

    @property
    def change_key(self) -> tuple[object, ...]:
        """Tuple identifying meaningful UI-visible state changes.

        Excludes raw ``position_ms`` so subscribers are not spammed on every
        clock tick when the active line and word have not changed.
        """
        return (
            self.track_key,
            self.sync_mode,
            self.active_line_index,
            self.active_word_index,
            self.is_playing,
            self.timing_offset_ms,
        )


def _find_active_line_index(
    line_starts_ms: list[int],
    lines: list[LyricLine],
    position_ms: int,
) -> int | None:
    """Return the index of the line active at ``position_ms`` via binary search."""
    if not line_starts_ms:
        return None
    idx = bisect_right(line_starts_ms, position_ms) - 1
    if idx < 0:
        return None

    candidate = lines[idx]
    if candidate.end_ms is not None and position_ms > candidate.end_ms:
        # Past an explicit line end; remain on no active line only if another
        # line hasn't started yet.
        return None
    return idx


def _find_active_word_index(line: LyricLine, position_ms: int) -> int | None:
    """Return the index of the active word using genuine word timestamps only."""
    if not line.has_word_timing:
        return None

    starts = [word.start_ms for word in line.words]
    idx = bisect_right(starts, position_ms) - 1
    if idx < 0:
        return None

    word = line.words[idx]
    if word.end_ms is not None and position_ms > word.end_ms:
        return None
    return idx


class LyricsSyncEngine:
    """Computes the currently active lyric line and word for playback position.

    Responsibilities:
    - Anchor playback position to media provider timeline reports.
    - Interpolate smoothly between reports with a monotonic clock while playing.
    - Hold position accurately when paused or stopped.
    - Handle seeking forward/backward immediately on new timeline reports.
    - Support per-track timing offset that resets on track changes.
    - Avoid redundant updates by emitting only when highlight state changes.
    """

    def __init__(self, monotonic_clock: ClockFunc | None = None) -> None:
        self._clock: ClockFunc = monotonic_clock or time.monotonic

        self._lyrics: LyricsDocument = LyricsDocument(sync_type=LyricsSyncType.NONE)
        self._timed_lines: list[LyricLine] = []
        self._line_starts_ms: list[int] = []

        self._track_key: TrackKey | None = None
        self._anchor_position_ms: float = 0.0
        self._anchor_monotonic: float = self._clock()
        self._duration_ms: int | None = None
        self._is_playing: bool = False
        self._timing_offset_ms: int = 0

        self._last_change_key: tuple[object, ...] | None = None
        self._last_state: SyncState | None = None

    @property
    def lyrics(self) -> LyricsDocument:
        """Return the currently loaded lyrics document."""
        return self._lyrics

    @property
    def timing_offset_ms(self) -> int:
        """Return the active per-track timing offset in milliseconds."""
        return self._timing_offset_ms

    @property
    def is_playing(self) -> bool:
        """Return True when playback is currently active."""
        return self._is_playing

    @property
    def last_state(self) -> SyncState | None:
        """Return the most recently emitted ``SyncState``, if any."""
        return self._last_state

    def set_lyrics(
        self,
        document: LyricsDocument,
        track_key: TrackKey | None = None,
    ) -> SyncState | None:
        """Load a parsed lyrics document and force re-evaluation."""
        if track_key is not None and track_key != self._track_key:
            self._handle_track_change(track_key)

        self._lyrics = document
        if document.sync_type in (LyricsSyncType.WORD_SYNCED, LyricsSyncType.LINE_SYNCED):
            timed = [line for line in document.lines if line.start_ms is not None]
            timed.sort(key=lambda ln: ln.start_ms or 0)
            self._timed_lines = timed
            self._line_starts_ms = [ln.start_ms for ln in timed if ln.start_ms is not None]
        else:
            self._timed_lines = []
            self._line_starts_ms = []

        self._last_change_key = None
        logger.debug(
            "Sync engine loaded lyrics (%s, timed_lines=%d).",
            document.sync_type.display_label,
            len(self._timed_lines),
        )
        return self.evaluate(force=True)

    def clear_lyrics(self) -> SyncState | None:
        """Clear loaded lyrics and return the updated empty sync state."""
        return self.set_lyrics(LyricsDocument(sync_type=LyricsSyncType.NONE))

    def set_timing_offset_ms(self, offset_ms: int) -> SyncState | None:
        """Set a per-track timing offset in milliseconds."""
        self._timing_offset_ms = int(offset_ms)
        logger.info("Set per-track lyrics timing offset to %dms.", self._timing_offset_ms)
        return self.evaluate()

    def adjust_timing_offset_ms(self, delta_ms: int) -> SyncState | None:
        """Adjust the current per-track timing offset by ``delta_ms``."""
        return self.set_timing_offset_ms(self._timing_offset_ms + int(delta_ms))

    def apply_snapshot(self, snapshot: MediaSnapshot) -> SyncState | None:
        """Update playback anchor and track identity from a ``MediaSnapshot``."""
        track_key = snapshot.track.identity_key if snapshot.track is not None else None
        return self.update_playback(
            position_seconds=snapshot.position_seconds,
            status=snapshot.playback_status,
            track_key=track_key,
            duration_seconds=snapshot.duration_seconds,
        )

    def update_playback(
        self,
        position_seconds: float | None,
        status: PlaybackStatus,
        track_key: TrackKey | None = None,
        duration_seconds: float | None = None,
    ) -> SyncState | None:
        """Update playback state and anchor position from the media provider."""
        now_mono = self._clock()

        if track_key != self._track_key:
            self._handle_track_change(track_key, now_mono=now_mono)

        if duration_seconds is not None and duration_seconds >= 0:
            self._duration_ms = int(round(duration_seconds * 1000.0))
        elif track_key is None:
            self._duration_ms = None

        new_playing = status == PlaybackStatus.PLAYING

        if position_seconds is not None:
            reported_ms = max(0.0, position_seconds * 1000.0)
            if self._duration_ms is not None:
                reported_ms = min(reported_ms, float(self._duration_ms))
            # Re-anchor unconditionally on fresh media timeline data so seeks
            # forward/backward and clock drift corrections apply immediately.
            self._anchor_position_ms = reported_ms
            self._anchor_monotonic = now_mono
        else:
            # Freeze interpolated position cleanly on pause/stop transitions.
            if self._is_playing and not new_playing:
                self._anchor_position_ms = self._interpolated_position_ms(now_mono)
                self._anchor_monotonic = now_mono
            elif not self._is_playing and new_playing:
                self._anchor_monotonic = now_mono

        self._is_playing = new_playing
        return self.evaluate()

    def current_position_ms(self) -> int:
        """Return the current un-offset playback position in milliseconds."""
        return int(round(self._interpolated_position_ms(self._clock())))

    def effective_position_ms(self) -> int:
        """Return playback position adjusted by the per-track timing offset."""
        raw = self.current_position_ms() + self._timing_offset_ms
        return max(0, raw)

    def evaluate(self, force: bool = False) -> SyncState | None:
        """Evaluate the current line/word highlight state.

        Returns ``None`` if the highlight state has not changed since the last
        emission (unless ``force=True``).
        """
        pos_ms = self.effective_position_ms()
        sync_mode = self._lyrics.sync_type

        active_line_idx: int | None = None
        active_line: LyricLine | None = None
        active_word_idx: int | None = None
        active_word: LyricWord | None = None
        next_line: LyricLine | None = None

        if sync_mode in (LyricsSyncType.WORD_SYNCED, LyricsSyncType.LINE_SYNCED):
            active_line_idx = _find_active_line_index(
                self._line_starts_ms, self._timed_lines, pos_ms
            )
            if active_line_idx is not None:
                active_line = self._timed_lines[active_line_idx]
                if (
                    sync_mode == LyricsSyncType.WORD_SYNCED
                    and active_line.has_word_timing
                ):
                    active_word_idx = _find_active_word_index(active_line, pos_ms)
                    if active_word_idx is not None:
                        active_word = active_line.words[active_word_idx]

                next_idx = active_line_idx + 1
                if next_idx < len(self._timed_lines):
                    next_line = self._timed_lines[next_idx]
            elif self._timed_lines:
                # Before the first timed line starts, expose it as upcoming.
                upcoming_idx = bisect_right(self._line_starts_ms, pos_ms)
                if upcoming_idx < len(self._timed_lines):
                    next_line = self._timed_lines[upcoming_idx]

        state = SyncState(
            track_key=self._track_key,
            sync_mode=sync_mode,
            position_ms=pos_ms,
            active_line_index=active_line_idx,
            active_line=active_line,
            active_word_index=active_word_idx,
            active_word=active_word,
            next_line=next_line,
            is_playing=self._is_playing,
            timing_offset_ms=self._timing_offset_ms,
        )

        if not force and state.change_key == self._last_change_key:
            return None

        self._last_change_key = state.change_key
        self._last_state = state
        return state

    def _interpolated_position_ms(self, now_mono: float) -> float:
        """Compute playback position using the monotonic anchor."""
        pos = self._anchor_position_ms
        if self._is_playing:
            elapsed_ms = max(0.0, (now_mono - self._anchor_monotonic) * 1000.0)
            pos += elapsed_ms
        if self._duration_ms is not None:
            pos = min(pos, float(self._duration_ms))
        return max(0.0, pos)

    def _handle_track_change(
        self,
        new_track_key: TrackKey | None,
        now_mono: float | None = None,
    ) -> None:
        """Reset track-scoped state, including timing offset, on track change."""
        mono = now_mono if now_mono is not None else self._clock()
        self._track_key = new_track_key
        self._timing_offset_ms = 0
        self._anchor_position_ms = 0.0
        self._anchor_monotonic = mono
        self._duration_ms = None
        self._last_change_key = None
        logger.debug("Track changed in sync engine; reset timing offset to 0ms.")
