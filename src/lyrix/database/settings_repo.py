"""SQLite repository for persisting LYRIX application settings."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from typing import Any

from lyrix.core.logging_config import get_logger
from lyrix.database.db import DatabaseManager

logger = get_logger(__name__)


class SettingsRepository:
    """Reads and writes individual setting entries in SQLite immediately."""

    def __init__(self, db_manager: DatabaseManager) -> None:
        self._db = db_manager

    def load_all(self) -> dict[str, Any]:
        """Return all stored key-value settings decoded from JSON."""
        self._db.initialize()
        result: dict[str, Any] = {}
        try:
            with self._db.connect() as conn:
                rows = conn.execute(
                    "SELECT key, value_json FROM app_settings"
                ).fetchall()
        except sqlite3.Error as exc:
            logger.warning("Failed to load settings from SQLite: %s", exc)
            return result

        for row in rows:
            try:
                result[str(row["key"])] = json.loads(row["value_json"])
            except json.JSONDecodeError as exc:
                logger.warning(
                    "Skipping corrupt setting '%s': %s", row["key"], exc
                )
        return result

    def save_many(self, values: dict[str, Any]) -> None:
        """Upsert multiple setting entries atomically in a single transaction."""
        if not values:
            return
        self._db.initialize()
        updated_at = datetime.now(timezone.utc).isoformat()
        params = [
            (key, json.dumps(val), updated_at) for key, val in values.items()
        ]
        try:
            with self._db.connect() as conn:
                conn.executemany(
                    """
                    INSERT INTO app_settings (key, value_json, updated_at_utc)
                    VALUES (?, ?, ?)
                    ON CONFLICT(key) DO UPDATE SET
                        value_json = excluded.value_json,
                        updated_at_utc = excluded.updated_at_utc
                    """,
                    params,
                )
                conn.commit()
        except sqlite3.Error as exc:
            logger.warning("Failed to persist settings to SQLite: %s", exc)

    def save_one(self, key: str, value: Any) -> None:
        """Persist a single setting entry immediately."""
        self.save_many({key: value})

    def clear(self) -> None:
        """Delete all saved settings entries."""
        self._db.initialize()
        try:
            with self._db.connect() as conn:
                conn.execute("DELETE FROM app_settings")
                conn.commit()
        except sqlite3.Error as exc:
            logger.warning("Failed to clear settings table: %s", exc)
