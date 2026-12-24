"""Unit tests for the transparent desktop LyricsOverlayWindow."""

from __future__ import annotations

from PySide6.QtCore import Qt
from pytestqt.qtbot import QtBot

from lyrix.overlay.overlay_window import LyricsOverlayWindow, list_available_monitors
from lyrix.parsing.models import (
    LyricLine,
    LyricsDocument,
    LyricsSyncType,
    LyricWord,
)
from lyrix.sync.sync_engine import LyricsSyncEngine
from lyrix.core.models import PlaybackStatus


def test_overlay_flags_are_transparent_topmost_clickthrough_and_no_focus(
    qtbot: QtBot,
) -> None:
    overlay = LyricsOverlayWindow()
    qtbot.addWidget(overlay)

    flags = overlay.windowFlags()
    assert bool(flags & Qt.WindowType.FramelessWindowHint)
    assert bool(flags & Qt.WindowType.WindowStaysOnTopHint)
    assert bool(flags & Qt.WindowType.WindowDoesNotAcceptFocus)
    assert bool(flags & Qt.WindowType.WindowTransparentForInput)
    assert overlay.testAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
    assert overlay.testAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
    assert overlay.testAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
    assert overlay.is_click_through is True
    assert overlay.is_edit_mode is False


def test_overlay_edit_mode_toggles_clickthrough_and_allows_reposition(
    qtbot: QtBot,
) -> None:
    overlay = LyricsOverlayWindow()
    qtbot.addWidget(overlay)

    overlay.set_overlay_visible(True)
    assert overlay.isVisible() is True

    overlay.set_edit_mode(True)
    assert overlay.is_edit_mode is True
    assert overlay.is_click_through is False
    assert not bool(overlay.windowFlags() & Qt.WindowType.WindowTransparentForInput)

    overlay.move(120, 140)
    overlay.resize(540, 160)
    assert overlay.x() == 120
    assert overlay.y() == 140
    assert overlay.width() == 540
    assert overlay.height() == 160

    overlay.set_edit_mode(False)
    assert overlay.is_edit_mode is False
    assert overlay.is_click_through is True
    assert bool(overlay.windowFlags() & Qt.WindowType.WindowTransparentForInput)

    overlay.set_overlay_visible(False)
    assert overlay.isVisible() is False


def test_overlay_displays_prev_current_next_and_active_word(qtbot: QtBot) -> None:
    overlay = LyricsOverlayWindow()
    qtbot.addWidget(overlay)

    doc = LyricsDocument(
        sync_type=LyricsSyncType.WORD_SYNCED,
        lines=(
            LyricLine(text="Previous line", start_ms=1000, end_ms=2500),
            LyricLine(
                text="Current active line",
                start_ms=3000,
                end_ms=6000,
                words=(
                    LyricWord("Current ", 3000, 3800),
                    LyricWord("active ", 3800, 4800),
                    LyricWord("line", 4800, 6000),
                ),
            ),
            LyricLine(text="Next upcoming line", start_ms=7000, end_ms=9000),
        ),
    )

    engine = LyricsSyncEngine()
    engine.set_lyrics(doc, track_key=("song", "artist", "", "spotify"))
    state = engine.update_playback(4.0, PlaybackStatus.PAUSED, track_key=("song", "artist", "", "spotify"))
    assert state is not None

    overlay.set_lyrics_document(doc)
    overlay.apply_sync_state(state)

    data = overlay.render_data
    assert data.previous_line is not None
    assert data.previous_line.text == "Previous line"
    assert data.current_line is not None
    assert data.current_line.text == "Current active line"
    assert data.next_line is not None
    assert data.next_line.text == "Next upcoming line"
    assert data.active_word_index == 1


def test_monitor_enumeration_and_selection(qtbot: QtBot) -> None:
    overlay = LyricsOverlayWindow()
    qtbot.addWidget(overlay)

    monitors = list_available_monitors()
    assert len(monitors) >= 1
    assert overlay.move_to_monitor(0) is True
    assert overlay.current_monitor_index == 0
    # Out-of-range monitor index clamps cleanly without crashing.
    assert overlay.move_to_monitor(99) is True
