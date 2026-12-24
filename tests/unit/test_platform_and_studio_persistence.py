"""Unit tests for Immersive Studio SQLite persistence and Windows platform utilities."""

from __future__ import annotations

from pathlib import Path

from pytestqt.qtbot import QtBot

from lyrix.app.application import LyrixApplication
from lyrix.database.db import DatabaseManager
from lyrix.database.settings_repo import SettingsRepository
from lyrix.platform.power import set_keep_screen_awake
from lyrix.platform.tray import SystemTrayController, build_default_tray_icon
from lyrix.settings.models import AppSettings
from lyrix.ui.main_window import MainWindow


def test_immersive_studio_settings_validation_and_persistence(tmp_path: Path) -> None:
    raw = {
        "background_mode": "invalid_mode",
        "blur_intensity": 5.0,
        "dark_overlay_opacity": -1.0,
        "glow_intensity": 2.0,
        "saturation": 10.0,
        "animation_intensity": 0.01,
        "animations_enabled": False,
        "keep_screen_awake": True,
        "minimize_to_tray": True,
    }
    validated = AppSettings.from_dict(raw)
    assert validated.background_mode == "dynamic_artwork"
    assert validated.blur_intensity == 1.0
    assert validated.dark_overlay_opacity == 0.0
    assert validated.glow_intensity == 1.0
    assert validated.saturation == 2.0
    assert validated.animation_intensity == 0.1
    assert validated.animations_enabled is False
    assert validated.keep_screen_awake is True
    assert validated.minimize_to_tray is True

    db_path = tmp_path / "studio.db"
    db = DatabaseManager(db_path=db_path)
    app1 = LyrixApplication(argv=["lyrix-test"], db_manager=db)
    win1 = app1.initialize()
    assert app1._immersive_bridge is not None
    app1._immersive_bridge.setBackgroundMode("blurred_artwork")
    app1._immersive_bridge.setBlurIntensity(0.85)
    app1._immersive_bridge.setDarkOverlayOpacity(0.55)
    app1._immersive_bridge.setGlowIntensity(0.4)
    app1._immersive_bridge.setAnimationsEnabled(False)
    app1.shutdown()
    win1.close()

    # Fresh app instance restores Immersive Studio settings from SQLite.
    app2 = LyrixApplication(argv=["lyrix-test"], db_manager=DatabaseManager(db_path=db_path))
    win2 = app2.initialize()
    assert app2._immersive_bridge is not None
    assert app2._immersive_bridge.backgroundMode == "blurred_artwork"
    assert app2._immersive_bridge.blurIntensity == 0.85
    assert app2._immersive_bridge.darkOverlayOpacity == 0.55
    assert app2._immersive_bridge.glowIntensity == 0.4
    assert app2._immersive_bridge.animationsEnabled is False
    app2.shutdown()
    win2.close()


def test_tray_icon_and_minimize_to_tray_behavior(qtbot: QtBot) -> None:
    icon = build_default_tray_icon()
    assert not icon.isNull()

    tray = SystemTrayController()
    tray.stop()  # Safe even if never started.

    window = MainWindow()
    qtbot.addWidget(window)
    window.show()
    window.set_minimize_to_tray(True)

    # Normal close hides to tray instead of emitting closing.
    closed_events: list[bool] = []
    window.closing.connect(lambda: closed_events.append(True))
    window.close()
    assert window.isVisible() is False
    assert closed_events == []

    # Quit path emits closing cleanly.
    window.prepare_for_quit()
    window.close()
    assert closed_events == [True]


def test_keep_screen_awake_toggles_cleanly() -> None:
    assert isinstance(set_keep_screen_awake(True), bool)
    assert isinstance(set_keep_screen_awake(False), bool)
