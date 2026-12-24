"""Unit tests for LyrixApplication lifecycle management."""

from __future__ import annotations

from pytestqt.qtbot import QtBot

from lyrix.app.application import LyrixApplication


def test_application_initialize_and_idempotent_shutdown(qtbot: QtBot) -> None:
    """Application initializes the main window and shuts down idempotently."""
    app = LyrixApplication(argv=["lyrix-test"])
    window = app.initialize()
    qtbot.addWidget(window)

    assert app.main_window is window
    assert window.current_page_key == "now_playing"

    app.shutdown()
    app.shutdown()  # Safe to call repeatedly.
    window.close()
