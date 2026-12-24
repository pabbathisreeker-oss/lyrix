"""Unit tests for the SQLite lyrics cache repository."""

from __future__ import annotations

from pathlib import Path

from lyrix.database.db import DatabaseManager
from lyrix.database.lyrics_cache import LyricsCacheRepository


def test_lyrics_cache_roundtrip_and_fallback(tmp_path: Path) -> None:
    db = DatabaseManager(db_path=tmp_path / "test_lyrix.db")
    cache = LyricsCacheRepository(db)

    payload = {
        "id": 7,
        "trackName": "Starlight",
        "artistName": "Muse",
        "albumName": "Black Holes",
        "duration": 240,
        "syncedLyrics": "[00:10.00]Far away",
    }
    cache.put("Starlight", "Muse", "Black Holes", 240.2, "line_synced", payload)
    assert cache.count() == 1

    # Exact key (case-insensitive, duration rounded to whole second).
    hit = cache.get("  starlight ", "MUSE", "black holes", 240.0)
    assert hit == payload

    # Miss with different album/duration falls back only if generic entry exists.
    assert cache.get("Starlight", "Muse", "Other", 180.0) is None

    cache.put("Starlight", "Muse", "", None, "line_synced", payload)
    fallback_hit = cache.get("Starlight", "Muse", "Other", 180.0)
    assert fallback_hit == payload

    cache.clear()
    assert cache.count() == 0
