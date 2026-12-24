"""End-to-end integration tests for LYRIX music-to-lyrics flow and edge cases."""

from __future__ import annotations

from pathlib import Path

import httpx
from pytestqt.qtbot import QtBot

from lyrix.app.application import LyrixApplication
from lyrix.core.models import (
    MediaSnapshot,
    MediaTrack,
    PlaybackStatus,
    ProviderState,
)
from lyrix.database.db import DatabaseManager
from lyrix.database.lyrics_cache import LyricsCacheRepository
from lyrix.lyrics.lrclib_client import LrcLibClient
from lyrix.lyrics.service import LyricsService, LyricsWorkerService
from lyrix.media.provider import MediaProvider
from lyrix.overlay.overlay_window import LyricsOverlayWindow
from lyrix.parsing.models import LyricsDocument, LyricsSyncType
from lyrix.sync.controller import SyncController

_WORD_SYNC_YAML = """
version: "1.0"
metadata:
  title: "Aurora"
  artist: "North"
  duration_ms: 180000
lines:
  - text: "Colors in the sky"
    start_ms: 1000
    end_ms: 4000
    words:
      - text: "Colors "
        start_ms: 1000
        end_ms: 1800
      - text: "in "
        start_ms: 1800
        end_ms: 2300
      - text: "the "
        start_ms: 2300
        end_ms: 2800
      - text: "sky"
        start_ms: 2800
        end_ms: 4000
""".strip()


class _StaticMediaProvider(MediaProvider):
    def __init__(self, snapshot: MediaSnapshot) -> None:
        self._snapshot = snapshot

    @property
    def name(self) -> str:
        return "StaticTest"

    @property
    def is_available(self) -> bool:
        return True

    async def initialize(self) -> bool:
        return True

    async def get_snapshot(self) -> MediaSnapshot:
        return self._snapshot

    async def close(self) -> None:
        pass


def test_end_to_end_word_sync_and_deduplication(
    qtbot: QtBot, tmp_path: Path
) -> None:
    calls = 0

    def handler(_req: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(
            200,
            json={
                "id": 500,
                "trackName": "Aurora",
                "artistName": "North",
                "duration": 180,
                "hasWordSync": True,
                "lyricsfile": _WORD_SYNC_YAML,
            },
        )

    db = DatabaseManager(db_path=tmp_path / "integration.db")
    service = LyricsService(
        client=LrcLibClient(transport=httpx.MockTransport(handler)),
        cache=LyricsCacheRepository(db),
    )
    worker = LyricsWorkerService(service=service)
    sync_controller = SyncController(eval_interval_ms=30)
    overlay = LyricsOverlayWindow()
    qtbot.addWidget(overlay)

    loaded: list[LyricsDocument] = []
    worker.lyrics_loaded.connect(loaded.append)
    worker.lyrics_loaded.connect(overlay.set_lyrics_document)
    worker.lyrics_loaded.connect(sync_controller.set_lyrics)
    sync_controller.sync_state_changed.connect(overlay.apply_sync_state)

    track = MediaTrack(title="Aurora", artist="North", duration_seconds=180.0)
    worker.start()
    try:
        worker.request_lyrics(track)
        worker.request_lyrics(track)  # Duplicate request must be deduplicated
        qtbot.waitUntil(lambda: len(loaded) == 1, timeout=2000)

        assert calls == 1
        assert loaded[0].sync_type == LyricsSyncType.WORD_SYNCED

        # Drive playback and confirm overlay highlights correct word.
        snap = MediaSnapshot(
            provider_state=ProviderState.CONNECTED,
            track=track,
            playback_status=PlaybackStatus.PLAYING,
            position_seconds=2.5,
            duration_seconds=180.0,
        )
        sync_controller.apply_snapshot(snap)
        assert sync_controller._timer.isActive() is True
        assert overlay.render_data.active_word_index == 2  # "the "

        # Pause stops idle polling timer automatically.
        paused_snap = MediaSnapshot(
            provider_state=ProviderState.CONNECTED,
            track=track,
            playback_status=PlaybackStatus.PAUSED,
            position_seconds=1.2,
            duration_seconds=180.0,
        )
        sync_controller.apply_snapshot(paused_snap)
        assert sync_controller._timer.isActive() is False
        assert overlay.render_data.active_word_index == 0  # "Colors "
    finally:
        sync_controller.stop()
        worker.stop()


def test_offline_and_rate_limit_and_not_found_edge_cases(
    qtbot: QtBot, tmp_path: Path
) -> None:
    db = DatabaseManager(db_path=tmp_path / "edge.db")

    # 1. Offline / network unavailable
    def offline_handler(_req: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("No internet")

    offline_worker = LyricsWorkerService(
        LyricsService(LrcLibClient(transport=httpx.MockTransport(offline_handler)))
    )
    offline_errors: list[str] = []
    offline_worker.lyrics_error.connect(offline_errors.append)
    offline_worker.start()
    try:
        offline_worker.request_lyrics(MediaTrack(title="Track A", artist="Artist A"))
        qtbot.waitUntil(lambda: len(offline_errors) == 1, timeout=2000)
        assert "network error" in offline_errors[0].lower()
    finally:
        offline_worker.stop()

    # 2. HTTP 429 rate limit
    def rate_limit_handler(_req: httpx.Request) -> httpx.Response:
        return httpx.Response(429, headers={"Retry-After": "12"})

    rl_worker = LyricsWorkerService(
        LyricsService(LrcLibClient(transport=httpx.MockTransport(rate_limit_handler)))
    )
    rl_errors: list[str] = []
    rl_worker.lyrics_error.connect(rl_errors.append)
    rl_worker.start()
    try:
        rl_worker.request_lyrics(MediaTrack(title="Track B", artist="Artist B"))
        qtbot.waitUntil(lambda: len(rl_errors) == 1, timeout=2000)
        assert "12" in rl_errors[0]
    finally:
        rl_worker.stop()

    # 3. Not found (404)
    def not_found_handler(_req: httpx.Request) -> httpx.Response:
        return httpx.Response(404)

    nf_worker = LyricsWorkerService(
        LyricsService(
            LrcLibClient(transport=httpx.MockTransport(not_found_handler)),
            cache=LyricsCacheRepository(db),
        )
    )
    nf_docs: list[LyricsDocument] = []
    nf_worker.lyrics_loaded.connect(nf_docs.append)
    nf_worker.start()
    try:
        nf_worker.request_lyrics(MediaTrack(title="Missing Song", artist="Nobody"))
        qtbot.waitUntil(lambda: len(nf_docs) == 1, timeout=2000)
        assert nf_docs[0].sync_type == LyricsSyncType.NONE
    finally:
        nf_worker.stop()


def test_app_closes_cleanly_during_active_playback_and_preserves_temp_offset(
    qtbot: QtBot, tmp_path: Path
) -> None:
    snap = MediaSnapshot(
        provider_state=ProviderState.CONNECTED,
        track=MediaTrack(title="Live Song", artist="Band", source_app_id="Spotify"),
        playback_status=PlaybackStatus.PLAYING,
        position_seconds=12.0,
        duration_seconds=200.0,
        active_app_id="Spotify",
        active_app_name="Spotify",
    )

    def not_found(_req: httpx.Request) -> httpx.Response:
        return httpx.Response(404)

    db = DatabaseManager(db_path=tmp_path / "close.db")
    lyrics_service = LyricsService(
        client=LrcLibClient(transport=httpx.MockTransport(not_found)),
        cache=LyricsCacheRepository(db),
    )
    app = LyrixApplication(
        argv=["lyrix-test"],
        media_provider=_StaticMediaProvider(snap),
        lyrics_service=lyrics_service,
        db_manager=db,
    )
    window = app.initialize()
    qtbot.addWidget(window)
    assert app.overlay_window is not None
    qtbot.addWidget(app.overlay_window)
    assert app._sync_controller is not None

    # Temporary per-track offset adjustment must survive unrelated setting updates.
    app._sync_controller.set_timing_offset_ms(350)
    app._settings_manager.update(font_size_pt=26)
    assert app._sync_controller.engine.timing_offset_ms == 350

    # Start workers/monitor and shut down gracefully mid-playback.
    assert app._lyrics_worker is not None
    assert app._media_monitor is not None
    app._lyrics_worker.start()
    app._media_monitor.start()
    app._sync_controller.start()
    app.shutdown()

    assert app._media_monitor is None
    assert app._lyrics_worker is None
    assert app._sync_controller is None
    assert app.overlay_window is None
