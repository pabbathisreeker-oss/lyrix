"""SQLite repository for caching LRCLIB lyric records."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from typing import Any

from lyrix.core.logging_config import get_logger
from lyrix.database.db import DatabaseManager

logger = get_logger(__name__)


def build_cache_key(
    track_name: str,
    artist_name: str,
    album_name: str = "",
    duration_seconds: float | None = None,
) -> str:
    """Create a normalized, deterministic cache key for a track lookup."""
    norm_track = track_name.strip().casefold()
    norm_artist = artist_name.strip().casefold()
    norm_album = album_name.strip().casefold()
    # Bucket duration to nearest whole second to tolerate tiny timeline jitter.
    dur_part = str(round(duration_seconds)) if duration_seconds is not None else ""
    return f"{norm_track}|{norm_artist}|{norm_album}|{dur_part}"


class LyricsCacheRepository:
    """Stores and retrieves raw LRCLIB JSON records in SQLite."""

    def __init__(self, db_manager: DatabaseManager) -> None:
        self._db = db_manager

    def get(
        self,
        track_name: str,
        artist_name: str,
        album_name: str = "",
        duration_seconds: float | None = None,
    ) -> dict[str, Any] | None:
        """Look up a cached LRCLIB record.

        Checks the exact normalized key first, then falls back to a match
        without album/duration when available.
        """
        self._db.initialize()
        exact_key = build_cache_key(track_name, artist_name, album_name, duration_seconds)
        fallback_key = build_cache_key(track_name, artist_name, "", None)

        try:
            with self._db.connect() as conn:
                row = conn.execute(
                    "SELECT payload_json FROM lyrics_cache WHERE cache_key = ?",
                    (exact_key,),
                ).fetchone()
                if row is None and fallback_key != exact_key:
                    row = conn.execute(
                        "SELECT payload_json FROM lyrics_cache WHERE cache_key = ?",
                        (fallback_key,),
                    ).fetchone()
        except sqlite3.Error as exc:
            logger.warning("SQLite lyrics cache read failed: %s", exc)
            return None

        if row is None:
            return None

        try:
            payload = json.loads(row["payload_json"])
            return payload if isinstance(payload, dict) else None
        except json.JSONDecodeError as exc:
            logger.warning("Corrupt JSON in lyrics cache entry: %s", exc)
            return None

    def put(
        self,
        track_name: str,
        artist_name: str,
        album_name: str,
        duration_seconds: float | None,
        sync_type: str,
        record: dict[str, Any],
    ) -> None:
        """Insert or update a cached LRCLIB record."""
        self._db.initialize()
        cache_key = build_cache_key(track_name, artist_name, album_name, duration_seconds)
        payload_json = json.dumps(record, ensure_ascii=False)
        lrclib_id = record.get("id") if isinstance(record.get("id"), int) else None
        fetched_at = datetime.now(timezone.utc).isoformat()

        try:
            with self._db.connect() as conn:
                conn.execute(
                    """
                    INSERT INTO lyrics_cache (
                        cache_key, lrclib_id, track_name, artist_name,
                        album_name, duration_seconds, sync_type,
                        payload_json, fetched_at_utc
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(cache_key) DO UPDATE SET
                        lrclib_id = excluded.lrclib_id,
                        sync_type = excluded.sync_type,
                        payload_json = excluded.payload_json,
                        fetched_at_utc = excluded.fetched_at_utc
                    """,
                    (
                        cache_key,
                        lrclib_id,
                        track_name.strip(),
                        artist_name.strip(),
                        album_name.strip(),
                        duration_seconds,
                        sync_type,
                        payload_json,
                        fetched_at,
                    ),
                )
                conn.commit()
        except sqlite3.Error as exc:
            logger.warning("SQLite lyrics cache write failed: %s", exc)

    def count(self) -> int:
        """Return total number of cached lyric entries."""
        self._db.initialize()
        with self._db.connect() as conn:
            row = conn.execute("SELECT COUNT(*) AS cnt FROM lyrics_cache").fetchone()
        return int(row["cnt"]) if row is not None else 0

    def clear(self) -> None:
        """Remove all cached lyric records."""
        self._db.initialize()
        with self._db.connect() as conn:
            conn.execute("DELETE FROM lyrics_cache")
            conn.commit()
