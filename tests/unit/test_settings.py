"""Unit tests for Settings validation, SQLite persistence, and SettingsPage UI."""

from __future__ import annotations

from pathlib import Path

from pytestqt.qtbot import QtBot

from lyrix.app.application import LyrixApplication
from lyrix.database.db import DatabaseManager
from lyrix.database.settings_repo import SettingsRepository
from lyrix.settings.manager import SettingsManager
from lyrix.settings.models import AppSettings
from lyrix.styles.base import StyleId
from lyrix.ui.pages.settings_page import SettingsPage


def test_app_settings_validation_clamps_out_of_bounds_and_bad_values() -> None:
    raw = {
        "font_family": "   ",
        "font_size_pt": 999,
        "text_color": "not-a-color",
        "highlight_color": "#ff00aa",
        "secondary_text_color": "#123456",
        "overlay_opacity": 0.01,
        "overlay_width": 50,
        "overlay_height": 9999,
        "monitor_index": -3,
        "timing_offset_ms": 99999,
        "style_id": "invalid_style",
        "appearance_mode": "invalid_mode",
    }
    settings = AppSettings.from_dict(raw)
    assert settings.font_family == "Segoe UI"
    assert settings.font_size_pt == 48
    assert settings.text_color == "#F6F8FC"
    assert settings.highlight_color == "#FF00AA"
    assert settings.secondary_text_color == "#123456"
    assert settings.overlay_opacity == 0.2
    assert settings.overlay_width == 360
    assert settings.overlay_height == 2160
    assert settings.monitor_index == 0
    assert settings.timing_offset_ms == 5000
    assert settings.style_id == StyleId.KARAOKE.value
    assert settings.appearance_mode == "dark"


def test_settings_persist_across_restarts_and_reset(tmp_path: Path) -> None:
    startup_calls: list[bool] = []
    db_path = tmp_path / "settings.db"

    db1 = DatabaseManager(db_path=db_path)
    mgr1 = SettingsManager(
        repository=SettingsRepository(db1),
        startup_handler=lambda enabled: (startup_calls.append(enabled) or True),
    )
    mgr1.load()
    mgr1.update(
        font_family="Arial",
        font_size_pt=28,
        text_color="#FFFFFF",
        highlight_color="#00FFAA",
        secondary_text_color="#AAAAAA",
        overlay_opacity=0.85,
        overlay_x=150,
        overlay_y=220,
        overlay_width=820,
        overlay_height=210,
        monitor_index=1,
        overlay_visible=True,
        start_with_windows=True,
        timing_offset_ms=-250,
        style_id=StyleId.FLOATING.value,
    )
    assert startup_calls == [True]

    # Simulate fresh process restart reading from the same SQLite file.
    db2 = DatabaseManager(db_path=db_path)
    mgr2 = SettingsManager(
        repository=SettingsRepository(db2),
        startup_handler=lambda enabled: (startup_calls.append(enabled) or True),
    )
    restored = mgr2.load()
    assert restored.font_family == "Arial"
    assert restored.font_size_pt == 28
    assert restored.text_color == "#FFFFFF"
    assert restored.highlight_color == "#00FFAA"
    assert restored.secondary_text_color == "#AAAAAA"
    assert restored.overlay_opacity == 0.85
    assert restored.overlay_x == 150
    assert restored.overlay_y == 220
    assert restored.overlay_width == 820
    assert restored.overlay_height == 210
    assert restored.monitor_index == 1
    assert restored.overlay_visible is True
    assert restored.start_with_windows is True
    assert restored.timing_offset_ms == -250
    assert restored.style_id == StyleId.FLOATING.value

    reset = mgr2.reset_to_defaults()
    assert reset == AppSettings()
    assert startup_calls[-1] is False


def test_settings_page_loads_and_emits_changes(qtbot: QtBot) -> None:
    page = SettingsPage()
    qtbot.addWidget(page)

    emitted: list[tuple[str, object]] = []
    page.setting_changed.connect(lambda k, v: emitted.append((k, v)))

    custom = AppSettings(
        font_size_pt=30,
        overlay_opacity=0.75,
        timing_offset_ms=300,
        overlay_width=900,
        overlay_height=220,
        start_with_windows=True,
    )
    page.load_settings(custom)
    assert page.font_size_slider.value() == 30
    assert page.opacity_slider.value() == 75
    assert page.offset_slider.value() == 300
    assert page.width_spin.value() == 900
    assert page.height_spin.value() == 220
    assert page.startup_toggle.isChecked() is True
    assert emitted == []  # Loading must not echo redundant saves.

    page.font_size_slider.setValue(32)
    assert ("font_size_pt", 32) in emitted


def test_application_restores_persisted_settings_on_init(
    qtbot: QtBot, tmp_path: Path
) -> None:
    db_path = tmp_path / "app.db"
    repo = SettingsRepository(DatabaseManager(db_path=db_path))
    repo.save_many(
        {
            "overlay_width": 640,
            "overlay_height": 160,
            "overlay_opacity": 0.7,
            "style_id": StyleId.MINIMAL.value,
            "timing_offset_ms": 400,
        }
    )

    app = LyrixApplication(
        argv=["lyrix-test"],
        db_manager=DatabaseManager(db_path=db_path),
    )
    window = app.initialize()
    qtbot.addWidget(window)
    assert app.overlay_window is not None
    qtbot.addWidget(app.overlay_window)

    assert app.overlay_window.active_style_id == StyleId.MINIMAL
    assert app.overlay_window.width() == 640
    assert app.overlay_window.height() == 160
    assert window.styles_page.active_style_id == StyleId.MINIMAL
    assert app._sync_controller is not None
    assert app._sync_controller.engine.timing_offset_ms == 400

    app.shutdown()
