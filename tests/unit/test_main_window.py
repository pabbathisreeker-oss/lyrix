"""Unit tests for the LYRIX main window and sidebar navigation."""

from __future__ import annotations

from pytestqt.qtbot import QtBot

from lyrix.ui.main_window import MainWindow


def test_main_window_initial_state(qtbot: QtBot) -> None:
    """Window opens on Now Playing with all expected sidebar destinations."""
    window = MainWindow()
    qtbot.addWidget(window)

    assert window.windowTitle() == "LYRIX"
    assert window.sidebar.navigation_keys == ("now_playing", "styles", "settings")
    assert window.current_page_key == "now_playing"
    assert window.content_stack.currentWidget() is window.now_playing_page

    card = window.now_playing_page.music_status_card
    assert "No Media" in card.status_text
    assert card.track_title == "No track playing"


def test_sidebar_switches_central_pages(qtbot: QtBot) -> None:
    """Clicking sidebar navigation switches the central QStackedWidget."""
    window = MainWindow()
    qtbot.addWidget(window)

    window.sidebar.page_selected.emit("styles")
    assert window.current_page_key == "styles"
    assert window.content_stack.currentWidget() is window.styles_page

    window.sidebar.page_selected.emit("settings")
    assert window.current_page_key == "settings"
    assert window.content_stack.currentWidget() is window.settings_page

    window.navigate_to("unknown_page")
    assert window.current_page_key == "settings"


def test_main_window_emits_closing_signal(qtbot: QtBot) -> None:
    """Closing the window emits the lifecycle closing signal cleanly."""
    window = MainWindow()
    qtbot.addWidget(window)

    with qtbot.waitSignal(window.closing, timeout=1000):
        window.close()
