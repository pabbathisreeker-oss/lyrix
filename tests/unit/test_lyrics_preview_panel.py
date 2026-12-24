"""Unit tests for the LyricsPreviewPanel UI component."""

from __future__ import annotations

from pytestqt.qtbot import QtBot

from lyrix.parsing.models import (
    LyricLine,
    LyricsDocument,
    LyricsSyncType,
    LyricWord,
)
from lyrix.ui.components.lyrics_preview_panel import LyricsPreviewPanel


def test_lyrics_preview_panel_renders_all_sync_types(qtbot: QtBot) -> None:
    panel = LyricsPreviewPanel()
    qtbot.addWidget(panel)

    word_doc = LyricsDocument(
        sync_type=LyricsSyncType.WORD_SYNCED,
        lines=(
            LyricLine(
                text="Hello world",
                start_ms=1000,
                words=(
                    LyricWord("Hello ", 1000, 1400),
                    LyricWord("world", 1400, 1900),
                ),
            ),
        ),
        from_cache=True,
    )
    panel.update_lyrics(word_doc)
    assert panel.sync_badge_text == "Word synchronized"
    assert panel.source_badge_text == "Cached"
    assert "[2w]" in panel.preview_text

    line_doc = LyricsDocument(
        sync_type=LyricsSyncType.LINE_SYNCED,
        lines=(LyricLine(text="Synced line only", start_ms=12000),),
        from_cache=False,
    )
    panel.update_lyrics(line_doc)
    assert panel.sync_badge_text == "Line synchronized"
    assert panel.source_badge_text == "LRCLIB"
    assert "[0:12]" in panel.preview_text

    plain_doc = LyricsDocument(
        sync_type=LyricsSyncType.PLAIN,
        lines=(LyricLine(text="Plain line"),),
        plain_text="Plain line",
    )
    panel.update_lyrics(plain_doc)
    assert panel.sync_badge_text == "Plain"
    assert panel.preview_text == "Plain line"

    panel.show_error("Rate limited by LRCLIB; retry after 30s.")
    assert panel.sync_badge_text == "Unavailable"
