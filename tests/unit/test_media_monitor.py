"""Unit tests for MediaMonitorService event emission and lifecycle."""

from __future__ import annotations

from pytestqt.qtbot import QtBot

from lyrix.core.models import (
    MediaSnapshot,
    MediaTrack,
    PlaybackStatus,
    ProviderState,
)
from lyrix.media.monitor import MediaMonitorService
from lyrix.media.provider import MediaProvider


class _ScriptedProvider(MediaProvider):
    def __init__(self, snapshots: list[MediaSnapshot]) -> None:
        self._snapshots = snapshots
        self._index = 0
        self.closed = False

    @property
    def name(self) -> str:
        return "Scripted"

    @property
    def is_available(self) -> bool:
        return True

    async def initialize(self) -> bool:
        return True

    async def get_snapshot(self) -> MediaSnapshot:
        snap = self._snapshots[min(self._index, len(self._snapshots) - 1)]
        self._index += 1
        return snap

    async def close(self) -> None:
        self.closed = True


def test_monitor_emits_track_and_state_changes(qtbot: QtBot) -> None:
    first = MediaSnapshot(
        provider_state=ProviderState.CONNECTED,
        connection_message="Connected · 1 session",
        track=MediaTrack(title="Song One", artist="Artist A", source_app_id="Spotify"),
        playback_status=PlaybackStatus.PLAYING,
        position_seconds=10.0,
        duration_seconds=180.0,
        active_app_id="Spotify",
        active_app_name="Spotify",
    )
    second = MediaSnapshot(
        provider_state=ProviderState.CONNECTED,
        connection_message="Connected · 1 session",
        track=MediaTrack(title="Song Two", artist="Artist B", source_app_id="Spotify"),
        playback_status=PlaybackStatus.PAUSED,
        position_seconds=2.0,
        duration_seconds=210.0,
        active_app_id="Spotify",
        active_app_name="Spotify",
    )

    provider = _ScriptedProvider([first, second])
    monitor = MediaMonitorService(provider=provider, poll_interval_seconds=0.1)

    track_events: list[MediaTrack | None] = []
    state_events: list[PlaybackStatus] = []
    monitor.track_changed.connect(track_events.append)
    monitor.playback_state_changed.connect(state_events.append)

    monitor.start()
    try:
        qtbot.waitUntil(lambda: len(track_events) >= 2, timeout=2000)
        qtbot.waitUntil(lambda: len(state_events) >= 2, timeout=2000)
    finally:
        monitor.stop()

    assert [t.title for t in track_events if t is not None] == ["Song One", "Song Two"]
    assert state_events == [PlaybackStatus.PLAYING, PlaybackStatus.PAUSED]
    assert provider.closed is True
