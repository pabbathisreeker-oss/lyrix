"""Unit tests for the MediaDiagnosticPanel UI component."""

from __future__ import annotations

from pytestqt.qtbot import QtBot

from lyrix.core.models import (
    MediaSessionInfo,
    MediaSnapshot,
    MediaTrack,
    PlaybackStatus,
    ProviderState,
)
from lyrix.ui.components.media_diagnostic_panel import MediaDiagnosticPanel


def test_diagnostic_panel_displays_snapshot_fields(qtbot: QtBot) -> None:
    panel = MediaDiagnosticPanel()
    qtbot.addWidget(panel)

    snapshot = MediaSnapshot(
        provider_state=ProviderState.CONNECTED,
        connection_message="Connected · 1 session",
        track=MediaTrack(title="Starlight", artist="Muse", source_app_id="Spotify"),
        playback_status=PlaybackStatus.PLAYING,
        position_seconds=75.0,
        duration_seconds=240.0,
        active_app_id="Spotify",
        active_app_name="Spotify",
        available_sessions=(
            MediaSessionInfo(
                app_id="Spotify",
                display_name="Spotify",
                playback_status=PlaybackStatus.PLAYING,
                is_active=True,
            ),
        ),
    )

    panel.update_snapshot(snapshot)
    assert panel.connection_status_text == "Connected · 1 session"
    assert panel.media_app_text == "Spotify"
    assert panel.song_text == "Starlight"
    assert panel.artist_text == "Muse"
    assert panel.position_text == "1:15 / 4:00"
