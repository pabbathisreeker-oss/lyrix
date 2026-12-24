"""SQLite database initialization and connection management."""

from __future__ import annotations

import os
import sqlite3
from pathlib import Path

from lyrix.core.constants import APP_NAME
from lyrix.core.logging_config import get_logger

logger = get_logger(__name__)


def get_default_database_path() -> Path:
    """Return the default SQLite database file path for LYRIX."""
    local_app_data = os.environ.get("LOCALAPPDATA")
    if local_app_data:
        base_dir = Path(local_app_data) / APP_NAME / "data"
    else:
        base_dir = Path.home() / ".lyrix" / "data"
    return base_dir / "lyrix.db"


_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS lyrics_cache (
    cache_key TEXT PRIMARY KEY,
    lrclib_id INTEGER,
    track_name TEXT NOT NULL,
    artist_name TEXT NOT NULL,
    album_name TEXT NOT NULL DEFAULT '',
    duration_seconds REAL,
    sync_type TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    fetched_at_utc TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_lyrics_cache_lookup
    ON lyrics_cache (track_name, artist_name);

CREATE TABLE IF NOT EXISTS app_settings (
    key TEXT PRIMARY KEY,
    value_json TEXT NOT NULL,
    updated_at_utc TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS artwork_palettes (
    artwork_hash TEXT PRIMARY KEY,
    palette_json TEXT NOT NULL,
    created_at_utc TEXT NOT NULL
);
"""


class DatabaseManager:
    """Manages SQLite schema setup and short-lived parameterized connections."""

    def __init__(self, db_path: Path | None = None) -> None:
        self._db_path = db_path or get_default_database_path()
        self._initialized = False

    @property
    def db_path(self) -> Path:
        """Return the active SQLite database file path."""
        return self._db_path

    def initialize(self) -> None:
        """Ensure the database directory and schema tables exist."""
        if self._initialized:
            return
        self._db_path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as conn:
            conn.executescript(_SCHEMA_SQL)
            conn.commit()
        self._initialized = True
        logger.info("Initialized SQLite database at %s", self._db_path)

    def connect(self) -> sqlite3.Connection:
        """Open a SQLite connection configured with row access and WAL mode."""
        conn = sqlite3.connect(str(self._db_path), timeout=5.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA foreign_keys=ON;")
        return conn
