"""Unit tests for SyncController and LyricsPreviewPanel live highlight updates."""

from __future__ import annotations

from pytestqt.qtbot import QtBot

from lyrix.core.models import (
    MediaSnapshot,
    MediaTrack,
    PlaybackStatus,
    ProviderState,
)
from lyrix.parsing.models import (
    LyricLine,
    LyricsDocument,
    LyricsSyncType,
    LyricWord,
)
from lyrix.sync.controller import SyncController
from lyrix.sync.sync_engine import SyncState
from lyrix.ui.components.lyrics_preview_panel import LyricsPreviewPanel


def test_sync_controller_emits_and_updates_preview_panel(qtbot: QtBot) -> None:
    controller = SyncController(eval_interval_ms=25)
    panel = LyricsPreviewPanel()
    qtbot.addWidget(panel)

    received: list[SyncState] = []
    controller.sync_state_changed.connect(received.append)
    controller.sync_state_changed.connect(panel.update_sync_state)

    doc = LyricsDocument(
        sync_type=LyricsSyncType.WORD_SYNCED,
        lines=(
            LyricLine(
                text="Hello world",
                start_ms=1000,
                end_ms=3000,
                words=(
                    LyricWord("Hello ", 1000, 1800),
                    LyricWord("world", 1800, 3000),
                ),
            ),
        ),
    )
    panel.update_lyrics(doc)
    controller.set_lyrics(doc)

    snapshot = MediaSnapshot(
        provider_state=ProviderState.CONNECTED,
        track=MediaTrack(title="Test", artist="Artist", source_app_id="Spotify"),
        playback_status=PlaybackStatus.PAUSED,
        position_seconds=2.0,
        duration_seconds=120.0,
    )
    controller.apply_snapshot(snapshot)
    assert received[-1].active_word_index == 1

    controller.adjust_timing_offset_ms(-300)
    assert received[-1].timing_offset_ms == -300
    assert panel.offset_text == "Offset -300ms"
    assert received[-1].active_word_index == 0
