"""SQLite repository for caching extracted artwork color palettes."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone

from lyrix.artwork.models import ArtworkPalette
from lyrix.core.logging_config import get_logger
from lyrix.database.db import DatabaseManager

logger = get_logger(__name__)


class ArtworkPaletteRepository:
    """Persists dominant color palettes keyed by artwork SHA-256 hash."""

    def __init__(self, db_manager: DatabaseManager) -> None:
        self._db = db_manager

    def get(self, artwork_hash: str) -> ArtworkPalette | None:
        """Retrieve a cached ``ArtworkPalette`` by SHA-256 hex digest."""
        if not artwork_hash or not artwork_hash.strip():
            return None
        try:
            self._db.initialize()
            with self._db.connect() as conn:
                row = conn.execute(
                    "SELECT palette_json FROM artwork_palettes WHERE artwork_hash = ?",
                    (artwork_hash.strip(),),
                ).fetchone()
        except sqlite3.Error as exc:
            logger.warning("SQLite artwork palette read failed: %s", exc)
            return None

        if row is None:
            return None

        try:
            data = json.loads(row["palette_json"])
            if not isinstance(data, dict):
                return None
            return ArtworkPalette.from_dict(data)
        except (KeyError, ValueError, TypeError, json.JSONDecodeError) as exc:
            logger.warning(
                "Skipping corrupt cached palette for hash %s: %s", artwork_hash, exc
            )
            return None

    def put(self, palette: ArtworkPalette) -> None:
        """Insert or update an extracted palette in SQLite."""
        if not palette.artwork_hash or palette.is_fallback:
            return
        try:
            self._db.initialize()
            payload = json.dumps(palette.to_dict(), ensure_ascii=False)
            created_at = datetime.now(timezone.utc).isoformat()
            with self._db.connect() as conn:
                conn.execute(
                    """
                    INSERT INTO artwork_palettes (
                        artwork_hash, palette_json, created_at_utc
                    ) VALUES (?, ?, ?)
                    ON CONFLICT(artwork_hash) DO UPDATE SET
                        palette_json = excluded.palette_json,
                        created_at_utc = excluded.created_at_utc
                    """,
                    (palette.artwork_hash, payload, created_at),
                )
                conn.commit()
        except sqlite3.Error as exc:
            logger.warning("SQLite artwork palette write failed: %s", exc)

    def count(self) -> int:
        """Return total number of cached artwork palettes."""
        self._db.initialize()
        with self._db.connect() as conn:
            row = conn.execute(
                "SELECT COUNT(*) AS cnt FROM artwork_palettes"
            ).fetchone()
        return int(row["cnt"]) if row is not None else 0

    def clear(self) -> None:
        """Delete all cached artwork palettes."""
        self._db.initialize()
        with self._db.connect() as conn:
            conn.execute("DELETE FROM artwork_palettes")
            conn.commit()
