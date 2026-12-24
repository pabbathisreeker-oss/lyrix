"""Unit tests for cache-first LyricsService coordination."""

from __future__ import annotations

from pathlib import Path

import httpx
import pytest

from lyrix.core.models import MediaTrack
from lyrix.database.db import DatabaseManager
from lyrix.database.lyrics_cache import LyricsCacheRepository
from lyrix.lyrics.lrclib_client import LrcLibClient
from lyrix.lyrics.service import LyricsService
from lyrix.parsing.models import LyricsSyncType


@pytest.mark.asyncio
async def test_lyrics_service_caches_lrclib_response(tmp_path: Path) -> None:
    request_count = 0

    def handler(_request: httpx.Request) -> httpx.Response:
        nonlocal request_count
        request_count += 1
        return httpx.Response(
            200,
            json={
                "id": 101,
                "trackName": "Time",
                "artistName": "Pink Floyd",
                "albumName": "DSOTM",
                "duration": 413,
                "syncedLyrics": "[00:10.00]Ticking away the moments",
            },
        )

    db = DatabaseManager(db_path=tmp_path / "cache.db")
    cache = LyricsCacheRepository(db)
    client = LrcLibClient(transport=httpx.MockTransport(handler))
    service = LyricsService(client=client, cache=cache)

    track = MediaTrack(
        title="Time", artist="Pink Floyd", album="DSOTM", duration_seconds=413.0
    )
    try:
        first = await service.fetch_lyrics_for_track(track)
        second = await service.fetch_lyrics_for_track(track)
    finally:
        await service.close()

    assert request_count == 1
    assert first.from_cache is False
    assert first.sync_type == LyricsSyncType.LINE_SYNCED
    assert second.from_cache is True
    assert second.sync_type == LyricsSyncType.LINE_SYNCED
    assert cache.count() == 1
