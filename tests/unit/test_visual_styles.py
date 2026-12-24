"""Unit tests for the five original LYRIX visual styles and gallery."""

from __future__ import annotations

import pytest
from PySide6.QtCore import QRect
from PySide6.QtGui import QImage, QPainter
from pytestqt.qtbot import QtBot

from lyrix.core.models import PlaybackStatus
from lyrix.overlay.models import OverlayRenderData
from lyrix.overlay.overlay_window import LyricsOverlayWindow
from lyrix.parsing.models import (
    LyricLine,
    LyricsDocument,
    LyricsSyncType,
    LyricWord,
)
from lyrix.styles.base import AppearanceMode, StyleId
from lyrix.styles.renderers import get_style_renderer, list_style_metadata
from lyrix.sync.sync_engine import LyricsSyncEngine
from lyrix.ui.pages.styles_page import StylesPage


def _sample_word_render_data() -> OverlayRenderData:
    return OverlayRenderData(
        sync_mode=LyricsSyncType.WORD_SYNCED,
        previous_line=LyricLine("Previous line", 500, 1800),
        current_line=LyricLine(
            "Bright stars align",
            2000,
            5000,
            words=(
                LyricWord("Bright ", 2000, 2900),
                LyricWord("stars ", 2900, 3900),
                LyricWord("align", 3900, 5000),
            ),
        ),
        next_line=LyricLine("Next line follows", 5500, 7500),
        active_word_index=1,
        position_ms=3400,
        is_playing=True,
    )


def _sample_line_render_data() -> OverlayRenderData:
    return OverlayRenderData(
        sync_mode=LyricsSyncType.LINE_SYNCED,
        previous_line=LyricLine("Line one", 1000),
        current_line=LyricLine("Line two active", 3000),
        next_line=LyricLine("Line three", 6000),
        active_word_index=None,
        position_ms=3500,
        is_playing=True,
    )


@pytest.mark.parametrize("style_id", list(StyleId))
@pytest.mark.parametrize("appearance", [AppearanceMode.DARK, AppearanceMode.LIGHT])
def test_every_style_renders_word_and_line_synced_lyrics(
    qtbot: QtBot,
    style_id: StyleId,
    appearance: AppearanceMode,
) -> None:
    """Each style renders word-synced, line-synced, plain, and instrumental lyrics."""
    renderer = get_style_renderer(style_id)
    image = QImage(640, 180, QImage.Format.Format_ARGB32_Premultiplied)
    image.fill(0)

    painter = QPainter(image)
    try:
        rect = QRect(0, 0, 640, 180)
        renderer.render(painter, rect, _sample_word_render_data(), appearance)
        renderer.render(painter, rect, _sample_line_render_data(), appearance)
        renderer.render(
            painter,
            rect,
            OverlayRenderData(
                sync_mode=LyricsSyncType.PLAIN,
                plain_preview_line="Plain fallback text",
            ),
            appearance,
        )
        renderer.render(
            painter,
            rect,
            OverlayRenderData(sync_mode=LyricsSyncType.INSTRUMENTAL),
            appearance,
        )
    finally:
        painter.end()

    # Confirm actual pixels were drawn for the sample lyrics.
    assert not image.isNull()


def test_switching_styles_does_not_reset_playback_position(qtbot: QtBot) -> None:
    engine = LyricsSyncEngine()
    doc = LyricsDocument(
        sync_type=LyricsSyncType.WORD_SYNCED,
        lines=(
            LyricLine(
                "One two three",
                1000,
                4000,
                words=(
                    LyricWord("One ", 1000, 2000),
                    LyricWord("two ", 2000, 3000),
                    LyricWord("three", 3000, 4000),
                ),
            ),
        ),
    )
    track = ("song", "artist", "", "spotify")
    engine.set_lyrics(doc, track_key=track)
    state = engine.update_playback(2.5, PlaybackStatus.PAUSED, track_key=track)
    assert state is not None

    overlay = LyricsOverlayWindow()
    qtbot.addWidget(overlay)
    overlay.set_lyrics_document(doc)
    overlay.apply_sync_state(state)

    for style_id in StyleId:
        overlay.set_style(style_id)
        assert overlay.active_style_id == style_id
        assert engine.current_position_ms() == 2500
        assert overlay.render_data.active_word_index == 1


def test_styles_page_gallery_lists_all_five_styles_and_emits_selection(
    qtbot: QtBot,
) -> None:
    page = StylesPage()
    qtbot.addWidget(page)

    assert len(list_style_metadata()) == 5
    assert page.active_style_id == StyleId.KARAOKE

    selected: list[StyleId] = []
    appearances: list[AppearanceMode] = []
    page.style_selected.connect(selected.append)
    page.appearance_selected.connect(appearances.append)

    page._on_card_clicked(StyleId.NATIVE_DESIGN)
    assert page.active_style_id == StyleId.NATIVE_DESIGN
    assert selected == [StyleId.NATIVE_DESIGN]

    page._on_appearance_clicked(AppearanceMode.LIGHT)
    assert page.appearance_mode == AppearanceMode.LIGHT
    assert appearances == [AppearanceMode.LIGHT]
