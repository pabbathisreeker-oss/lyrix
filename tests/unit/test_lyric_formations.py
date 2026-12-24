"""Tests for all 8 Immersive lyric formations, sync preservation, and Styles gallery."""

from __future__ import annotations

from pathlib import Path

import pytest
from PySide6.QtQuick import QQuickItem, QQuickView
from pytestqt.qtbot import QtBot

from lyrix.app.application import LyrixApplication
from lyrix.artwork.processor import ArtworkProcessor
from lyrix.bridge.app_bridge import ImmersiveAppBridge
from lyrix.core.models import PlaybackStatus
from lyrix.database.db import DatabaseManager
from lyrix.immersive.window import ImmersiveWindow
from lyrix.parsing.models import (
    LyricLine,
    LyricsDocument,
    LyricsSyncType,
    LyricWord,
)
from lyrix.settings.models import AppSettings
from lyrix.styles.base import StyleId
from lyrix.styles.formations import FormationId, list_formation_metadata
from lyrix.sync.sync_engine import LyricsSyncEngine
from lyrix.ui.pages.styles_page import StylesPage


def _sample_word_doc() -> LyricsDocument:
    return LyricsDocument(
        sync_type=LyricsSyncType.WORD_SYNCED,
        lines=(
            LyricLine("Prev line", 1000, 2500),
            LyricLine(
                "Whatever it takes for love",
                3000,
                7000,
                words=(
                    LyricWord("Whatever ", 3000, 3800),
                    LyricWord("it ", 3800, 4400),
                    LyricWord("takes ", 4400, 5200),
                    LyricWord("for ", 5200, 6000),
                    LyricWord("love", 6000, 7000),
                ),
            ),
            LyricLine("Next line", 7500, 9500),
        ),
    )


@pytest.mark.parametrize("formation", list(FormationId))
def test_every_formation_loads_and_preserves_sync_state(
    qtbot: QtBot, formation: FormationId
) -> None:
    engine = LyricsSyncEngine()
    doc = _sample_word_doc()
    track = ("song", "artist", "", "spotify")
    engine.set_lyrics(doc, track_key=track)
    state = engine.update_playback(5.5, PlaybackStatus.PLAYING, track_key=track)
    assert state is not None

    bridge = ImmersiveAppBridge()
    bridge.set_lyrics_document(doc)
    bridge.apply_sync_state(state)

    window = ImmersiveWindow(bridge=bridge, artwork_processor=ArtworkProcessor())
    try:
        view = window._ensure_view()
        assert view.status() == QQuickView.Status.Ready, [
            e.toString() for e in view.errors()
        ]
        bridge.setLyricFormation(formation.value)
        assert bridge.lyricFormation == formation.value
        qtbot.waitUntil(
            lambda: (
                (loader := view.rootObject().findChild(QQuickItem, "formationLoader")) is not None
                and loader.property("item") is not None
            ),
            timeout=2000,
        )
        loader = view.rootObject().findChild(QQuickItem, "formationLoader")
        assert loader is not None
        loaded_item = loader.property("item")
        assert loaded_item is not None
        assert loaded_item.property("bridge") is bridge
        assert bridge.activeWordIndex == 3
        assert bridge.positionMs == 5500
        assert engine.current_position_ms() >= 5500

        # Line-synced fallback preserves syncMode without inventing word timings.
        line_doc = LyricsDocument(
            sync_type=LyricsSyncType.LINE_SYNCED,
            lines=(LyricLine("Line synced only", 2000),),
        )
        engine.set_lyrics(line_doc, track_key=track)
        line_state = engine.update_playback(2.5, PlaybackStatus.PAUSED, track_key=track)
        assert line_state is not None
        bridge.set_lyrics_document(line_doc)
        bridge.apply_sync_state(line_state)
        assert bridge.syncMode == "line_synced"
        assert bridge.currentWords == []
    finally:
        window.close()


def test_styles_page_shows_both_qpainter_styles_and_eight_formations(
    qtbot: QtBot,
) -> None:
    page = StylesPage()
    qtbot.addWidget(page)

    assert len(list_formation_metadata()) == 8
    assert page.active_style_id == StyleId.KARAOKE
    assert page.active_formation_id == FormationId.CONSTELLATION

    chosen: list[FormationId] = []
    page.formation_selected.connect(chosen.append)
    page._on_formation_clicked(FormationId.GALAXY_SPIRAL)

    assert page.active_formation_id == FormationId.GALAXY_SPIRAL
    assert chosen == [FormationId.GALAXY_SPIRAL]
    # Existing QPainter style selection remains intact.
    assert page.active_style_id == StyleId.KARAOKE


def test_formation_persists_in_sqlite_across_restarts(
    qtbot: QtBot, tmp_path: Path
) -> None:
    clamped = AppSettings.from_dict(
        {"lyric_formation": "bogus", "formation_intensity": 9.9}
    )
    assert clamped.lyric_formation == FormationId.CONSTELLATION.value
    assert clamped.formation_intensity == 1.5

    db_path = tmp_path / "formations.db"
    app1 = LyrixApplication(argv=["lyrix-test"], db_manager=DatabaseManager(db_path))
    win1 = app1.initialize()
    qtbot.addWidget(win1)
    assert app1._immersive_bridge is not None
    app1._immersive_bridge.setLyricFormation(FormationId.WAVEFORM.value)
    app1._immersive_bridge.setFormationIntensity(1.2)
    app1.shutdown()

    app2 = LyrixApplication(argv=["lyrix-test"], db_manager=DatabaseManager(db_path))
    win2 = app2.initialize()
    qtbot.addWidget(win2)
    assert app2._immersive_bridge is not None
    assert app2._immersive_bridge.lyricFormation == FormationId.WAVEFORM.value
    assert app2._immersive_bridge.formationIntensity == 1.2
    assert win2.styles_page.active_formation_id == FormationId.WAVEFORM
    app2.shutdown()
