"""Unit tests for LYRIX Ambient Edge Glow settings, bridge, and QML loading."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtQuick import QQuickView
from pytestqt.qtbot import QtBot

from lyrix.app.application import LyrixApplication
from lyrix.artwork.processor import ArtworkProcessor
from lyrix.bridge.app_bridge import ImmersiveAppBridge
from lyrix.database.db import DatabaseManager
from lyrix.immersive.window import ImmersiveWindow
from lyrix.settings.models import AppSettings


def test_edge_glow_settings_validation_and_persistence(
    qtbot: QtBot, tmp_path: Path
) -> None:
    clamped = AppSettings.from_dict(
        {
            "edge_glow_enabled": False,
            "edge_glow_intensity": 9.0,
            "edge_glow_speed": 0.01,
            "edge_glow_thickness": 200,
            "edge_glow_opacity": -0.5,
        }
    )
    assert clamped.edge_glow_enabled is False
    assert clamped.edge_glow_intensity == 1.0
    assert clamped.edge_glow_speed == 0.2
    assert clamped.edge_glow_thickness == 48
    assert clamped.edge_glow_opacity == 0.0

    db_path = tmp_path / "edge_glow.db"
    app1 = LyrixApplication(argv=["lyrix-test"], db_manager=DatabaseManager(db_path))
    win1 = app1.initialize()
    qtbot.addWidget(win1)
    assert app1._immersive_bridge is not None
    app1._immersive_bridge.setEdgeGlowEnabled(True)
    app1._immersive_bridge.setEdgeGlowIntensity(0.9)
    app1._immersive_bridge.setEdgeGlowSpeed(1.8)
    app1._immersive_bridge.setEdgeGlowThickness(24)
    app1._immersive_bridge.setEdgeGlowOpacity(0.65)
    app1.shutdown()

    app2 = LyrixApplication(argv=["lyrix-test"], db_manager=DatabaseManager(db_path))
    win2 = app2.initialize()
    qtbot.addWidget(win2)
    assert app2._immersive_bridge is not None
    assert app2._immersive_bridge.edgeGlowEnabled is True
    assert app2._immersive_bridge.edgeGlowIntensity == 0.9
    assert app2._immersive_bridge.edgeGlowSpeed == 1.8
    assert app2._immersive_bridge.edgeGlowThickness == 24
    assert app2._immersive_bridge.edgeGlowOpacity == 0.65
    app2.shutdown()


def test_ambient_edge_glow_loads_across_all_immersive_modes(qtbot: QtBot) -> None:
    bridge = ImmersiveAppBridge()
    window = ImmersiveWindow(bridge=bridge, artwork_processor=ArtworkProcessor())
    try:
        view = window._ensure_view()
        assert view.status() == QQuickView.Status.Ready, [
            e.toString() for e in view.errors()
        ]
        for mode in ("full_artwork", "blurred_artwork", "dynamic_artwork"):
            bridge.setBackgroundMode(mode)
            assert bridge.backgroundMode == mode
            assert bridge.edgeGlowEnabled is True
    finally:
        window.close()
