"""Unit tests for ImmersiveAppBridge, image source selection, and overlay lifecycle."""

from __future__ import annotations

import io
from pathlib import Path

import pytest
from PIL import Image
from PySide6.QtCore import QSize
from PySide6.QtQuick import QQuickView
from pytestqt.qtbot import QtBot

from lyrix.app.application import LyrixApplication
from lyrix.artwork.models import ArtworkResult
from lyrix.artwork.palette import PaletteExtractor
from lyrix.artwork.processor import ArtworkProcessor
from lyrix.bridge.app_bridge import ImmersiveAppBridge
from lyrix.bridge.artwork_provider import ArtworkImageProvider
from lyrix.core.models import PlaybackStatus
from lyrix.database.db import DatabaseManager
from lyrix.database.settings_repo import SettingsRepository
from lyrix.immersive.window import ImmersiveWindow
from lyrix.parsing.models import (
    LyricLine,
    LyricsDocument,
    LyricsSyncType,
    LyricWord,
)
from lyrix.sync.sync_engine import LyricsSyncEngine


def _sample_artwork_bytes(size: tuple[int, int] = (1600, 1600)) -> bytes:
    img = Image.new("RGB", size, (40, 90, 180))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def test_bridge_switching_background_modes_preserves_playback_and_lyrics() -> None:
    bridge = ImmersiveAppBridge()
    doc = LyricsDocument(
        sync_type=LyricsSyncType.WORD_SYNCED,
        lines=(
            LyricLine("Prev line", 1000, 2500),
            LyricLine(
                "Current active line",
                3000,
                6000,
                words=(
                    LyricWord("Current ", 3000, 3800),
                    LyricWord("active ", 3800, 4800),
                    LyricWord("line", 4800, 6000),
                ),
            ),
            LyricLine("Next line", 7000, 9000),
        ),
    )
    engine = LyricsSyncEngine()
    engine.set_lyrics(doc, track_key=("song", "artist", "", "spotify"))
    state = engine.update_playback(
        4.1, PlaybackStatus.PAUSED, track_key=("song", "artist", "", "spotify")
    )
    assert state is not None

    bridge.set_lyrics_document(doc)
    bridge.apply_sync_state(state)

    for mode in ("full_artwork", "blurred_artwork", "dynamic_artwork"):
        bridge.setBackgroundMode(mode)
        assert bridge.backgroundMode == mode
        assert bridge.positionMs == 4100
        assert bridge.activeWordIndex == 1
        assert bridge.prevLineText == "Prev line"
        assert bridge.currentLineText == "Current active line"
        assert bridge.nextLineText == "Next line"


def test_bridge_line_synced_and_plain_do_not_produce_duplicate_word_lists() -> None:
    bridge = ImmersiveAppBridge()
    line_doc = LyricsDocument(
        sync_type=LyricsSyncType.LINE_SYNCED,
        lines=(LyricLine("Synced line only", 2000),),
    )
    engine = LyricsSyncEngine()
    engine.set_lyrics(line_doc, track_key=("s", "a", "", "p"))
    state = engine.update_playback(2.5, PlaybackStatus.PAUSED, track_key=("s", "a", "", "p"))
    assert state is not None

    bridge.set_lyrics_document(line_doc)
    bridge.apply_sync_state(state)
    assert bridge.currentLineText == "Synced line only"
    assert bridge.currentWords == []
    assert bridge.activeWordIndex == -1


def test_artwork_provider_serves_distinct_full_and_bg_images() -> None:
    processor = ArtworkProcessor(full_max_dim=1024, background_max_dim=320)
    processed = processor.process(_sample_artwork_bytes((1600, 1600)))
    assert processed is not None

    palette = PaletteExtractor().extract_from_bytes(
        processed.artwork_hash, processed.background_image_bytes
    )
    bridge = ImmersiveAppBridge()
    bridge.apply_artwork_result(ArtworkResult(artwork=processed, palette=palette))

    assert bridge.fullArtworkUrl == f"image://artwork/full/{processed.artwork_hash}"
    assert bridge.bgArtworkUrl == f"image://artwork/bg/{processed.artwork_hash}"

    provider = ArtworkImageProvider(processor)
    full_img = provider.requestImage(
        f"full/{processed.artwork_hash}", QSize(), QSize()
    )
    bg_img = provider.requestImage(
        f"bg/{processed.artwork_hash}", QSize(), QSize()
    )
    assert full_img.width() == 1024
    assert bg_img.width() == 320


@pytest.mark.parametrize(
    "resolution",
    [(1920, 1080), (2560, 1440), (3840, 2160)],
)
def test_immersive_scene_qml_loads_and_resizes_across_resolutions(
    qtbot: QtBot, resolution: tuple[int, int]
) -> None:
    bridge = ImmersiveAppBridge()
    processor = ArtworkProcessor()
    window = ImmersiveWindow(bridge=bridge, artwork_processor=processor)
    try:
        view = window._ensure_view()
        assert view.status() == QQuickView.Status.Ready, [
            e.toString() for e in view.errors()
        ]
        root_obj = view.rootObject()
        assert root_obj is not None
        root_obj.setWidth(resolution[0])
        root_obj.setHeight(resolution[1])
        assert root_obj.width() == resolution[0]
        assert root_obj.height() == resolution[1]
    finally:
        window.close()


def test_immersive_hides_and_restores_existing_overlay_lifecycle(
    qtbot: QtBot, tmp_path: Path
) -> None:
    db_path = tmp_path / "lifecycle.db"
    db = DatabaseManager(db_path=db_path)
    SettingsRepository(db).save_one("overlay_visible", True)

    app = LyrixApplication(argv=["lyrix-test"], db_manager=db)
    win = app.initialize()
    qtbot.addWidget(win)
    assert app.overlay_window is not None
    qtbot.addWidget(app.overlay_window)
    assert app.overlay_window.isVisible() is True

    app.enter_immersive()
    assert app.overlay_window.isVisible() is False
    assert app._immersive_window is not None
    assert app._immersive_window.is_visible is True

    app.exit_immersive()
    assert app._immersive_window.is_visible is False
    assert app.overlay_window.isVisible() is True

    app.shutdown()
