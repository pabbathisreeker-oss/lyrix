"""Unit tests for LyricsSyncEngine covering word/line sync, interpolation, and seeking."""

from __future__ import annotations

from lyrix.core.models import PlaybackStatus
from lyrix.parsing.models import (
    LyricLine,
    LyricsDocument,
    LyricsSyncType,
    LyricWord,
)
from lyrix.sync.sync_engine import LyricsSyncEngine


class _FakeMonotonicClock:
    def __init__(self, start: float = 100.0) -> None:
        self.now = start

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


def _sample_word_synced_doc() -> LyricsDocument:
    return LyricsDocument(
        sync_type=LyricsSyncType.WORD_SYNCED,
        lines=(
            LyricLine(
                text="We shine bright",
                start_ms=1000,
                end_ms=4000,
                words=(
                    LyricWord(text="We ", start_ms=1000, end_ms=1800),
                    LyricWord(text="shine ", start_ms=1800, end_ms=2800),
                    LyricWord(text="bright", start_ms=2800, end_ms=4000),
                ),
            ),
            LyricLine(
                text="Into the night",
                start_ms=5000,
                end_ms=8000,
                words=(
                    LyricWord(text="Into ", start_ms=5000, end_ms=5700),
                    LyricWord(text="the ", start_ms=5700, end_ms=6300),
                    LyricWord(text="night", start_ms=6300, end_ms=8000),
                ),
            ),
        ),
    )


def _sample_line_synced_doc() -> LyricsDocument:
    return LyricsDocument(
        sync_type=LyricsSyncType.LINE_SYNCED,
        lines=(
            LyricLine(text="First line", start_ms=2000),
            LyricLine(text="Second line", start_ms=6000),
        ),
    )


def test_word_level_highlighting_and_interpolation() -> None:
    clock = _FakeMonotonicClock(10.0)
    engine = LyricsSyncEngine(monotonic_clock=clock)
    track_a = ("song a", "artist", "", "spotify")

    engine.set_lyrics(_sample_word_synced_doc(), track_key=track_a)
    state = engine.update_playback(1.0, PlaybackStatus.PLAYING, track_key=track_a)
    assert state is not None
    assert state.active_line_index == 0
    assert state.active_word_index == 0
    assert state.active_word is not None
    assert state.active_word.text == "We "

    # Small monotonic advance inside same word suppresses redundant update.
    clock.advance(0.4)
    assert engine.evaluate() is None

    # Crossing into second word emits updated state.
    clock.advance(0.5)  # 1.9s
    state2 = engine.evaluate()
    assert state2 is not None
    assert state2.active_word_index == 1
    assert state2.active_word is not None
    assert state2.active_word.text == "shine "

    # Crossing into third word emits updated state.
    clock.advance(1.0)  # 2.9s
    state3 = engine.evaluate()
    assert state3 is not None
    assert state3.active_word_index == 2
    assert state3.active_word is not None
    assert state3.active_word.text == "bright"


def test_line_level_fallback_never_estimates_words() -> None:
    clock = _FakeMonotonicClock(0.0)
    engine = LyricsSyncEngine(monotonic_clock=clock)
    track_a = ("song lrc", "artist", "", "spotify")

    engine.set_lyrics(_sample_line_synced_doc(), track_key=track_a)
    state = engine.update_playback(3.5, PlaybackStatus.PLAYING, track_key=track_a)
    assert state is not None
    assert state.sync_mode == LyricsSyncType.LINE_SYNCED
    assert state.active_line_index == 0
    assert state.active_line is not None
    assert state.active_line.text == "First line"
    assert state.active_word_index is None
    assert state.active_word is None


def test_pause_resume_and_seeking_forward_and_backward() -> None:
    clock = _FakeMonotonicClock(0.0)
    engine = LyricsSyncEngine(monotonic_clock=clock)
    track_a = ("song a", "artist", "", "spotify")

    engine.set_lyrics(_sample_word_synced_doc(), track_key=track_a)
    engine.update_playback(1.1, PlaybackStatus.PLAYING, track_key=track_a)

    # Pause freezes interpolated position even as monotonic clock advances.
    engine.update_playback(None, PlaybackStatus.PAUSED, track_key=track_a)
    clock.advance(5.0)
    assert engine.current_position_ms() == 1100
    assert engine.evaluate() is None

    # Resume continues from frozen anchor.
    engine.update_playback(None, PlaybackStatus.PLAYING, track_key=track_a)
    clock.advance(1.0)  # 2.1s -> word "shine "
    resumed = engine.evaluate()
    assert resumed is not None
    assert resumed.active_word_index == 1

    # Seek forward to second line, word "night".
    forward = engine.update_playback(6.5, PlaybackStatus.PLAYING, track_key=track_a)
    assert forward is not None
    assert forward.active_line_index == 1
    assert forward.active_word_index == 2

    # Seek backward to first line, word "We ".
    backward = engine.update_playback(1.2, PlaybackStatus.PLAYING, track_key=track_a)
    assert backward is not None
    assert backward.active_line_index == 0
    assert backward.active_word_index == 0


def test_per_track_timing_offset_and_reset_on_track_change() -> None:
    clock = _FakeMonotonicClock(0.0)
    engine = LyricsSyncEngine(monotonic_clock=clock)
    track_a = ("song a", "artist", "", "spotify")
    track_b = ("song b", "artist", "", "spotify")

    engine.set_lyrics(_sample_word_synced_doc(), track_key=track_a)
    engine.update_playback(1.5, PlaybackStatus.PAUSED, track_key=track_a)
    assert engine.last_state is not None
    assert engine.last_state.active_word_index == 0

    # Positive +500ms offset advances effective time to 2.0s -> word index 1.
    shifted = engine.set_timing_offset_ms(500)
    assert shifted is not None
    assert shifted.timing_offset_ms == 500
    assert shifted.active_word_index == 1

    # New track resets timing offset automatically back to 0ms.
    engine.update_playback(1.5, PlaybackStatus.PAUSED, track_key=track_b)
    assert engine.timing_offset_ms == 0
    assert engine.last_state is not None
    assert engine.last_state.active_word_index == 0
