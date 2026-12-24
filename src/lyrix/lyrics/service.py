"""Coordinates LRCLIB retrieval, SQLite caching, and parsing."""

from __future__ import annotations

import asyncio
import threading

from PySide6.QtCore import QObject, Signal

from lyrix.core.logging_config import get_logger
from lyrix.core.models import MediaTrack
from lyrix.database.lyrics_cache import LyricsCacheRepository
from lyrix.lyrics.lrclib_client import (
    LrcLibClient,
    LrcLibError,
    LrcLibRateLimitError,
)
from lyrix.parsing.models import LyricsDocument, LyricsSyncType
from lyrix.parsing.parser import parse_lrclib_record

logger = get_logger(__name__)


class LyricsService:
    """High-level cache-first lyrics retrieval service."""

    def __init__(
        self,
        client: LrcLibClient,
        cache: LyricsCacheRepository | None = None,
    ) -> None:
        self._client = client
        self._cache = cache

    async def fetch_lyrics_for_track(self, track: MediaTrack) -> LyricsDocument:
        """Retrieve and parse lyrics for ``track`` using SQLite cache then LRCLIB."""
        title = track.title.strip()
        artist = track.artist.strip()
        album = track.album.strip()
        duration = track.duration_seconds

        if not title:
            return LyricsDocument(sync_type=LyricsSyncType.NONE, artist=artist, album=album)

        if self._cache is not None:
            cached = self._cache.get(title, artist, album, duration)
            if cached is not None:
                doc = parse_lrclib_record(cached, from_cache=True)
                logger.info(
                    "Lyrics cache hit for '%s' (%s).", title, doc.sync_type.display_label
                )
                return doc

        record = await self._client.find_best_match(
            track_name=title,
            artist_name=artist,
            album_name=album or None,
            duration_seconds=duration,
        )
        if record is None:
            logger.info("No LRCLIB match found for '%s' — '%s'.", title, artist)
            return LyricsDocument(
                sync_type=LyricsSyncType.NONE,
                title=title,
                artist=artist,
                album=album,
                duration_seconds=duration,
            )

        doc = parse_lrclib_record(record, from_cache=False)
        if self._cache is not None and (doc.has_lyrics or doc.instrumental):
            self._cache.put(
                track_name=title,
                artist_name=artist,
                album_name=album,
                duration_seconds=duration,
                sync_type=doc.sync_type.value,
                record=record,
            )

        logger.info(
            "Fetched lyrics from LRCLIB for '%s' (%s, timed_words=%d).",
            title,
            doc.sync_type.display_label,
            doc.word_count_timed,
        )
        return doc

    async def close(self) -> None:
        """Close the underlying LRCLIB client."""
        await self._client.aclose()


class LyricsWorkerService(QObject):
    """Non-blocking background worker bridging ``LyricsService`` to Qt signals."""

    lyrics_loading = Signal(object)
    lyrics_loaded = Signal(object)
    lyrics_error = Signal(str)

    def __init__(self, service: LyricsService, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._service = service
        self._active_request_id: int = 0
        self._last_track_key: tuple[str, str, str] | None = None
        self._lock = threading.Lock()
        self._loop: asyncio.AbstractEventLoop | None = None
        self._thread: threading.Thread | None = None
        self._stopped = False

    def start(self) -> None:
        """Start the dedicated asyncio worker thread (idempotent)."""
        if self._thread is not None and self._thread.is_alive():
            return
        self._stopped = False
        ready = threading.Event()
        thread = threading.Thread(
            target=self._run_loop,
            args=(ready,),
            name="lyrix-lyrics-worker",
            daemon=True,
        )
        self._thread = thread
        thread.start()
        ready.wait(timeout=2.0)

    def stop(self, timeout_seconds: float = 2.0) -> None:
        """Stop the worker thread and close HTTP resources cleanly."""
        self._stopped = True
        loop = self._loop
        if loop is not None and loop.is_running():
            try:
                future = asyncio.run_coroutine_threadsafe(self._service.close(), loop)
                future.result(timeout=timeout_seconds)
            except Exception as exc:
                logger.debug("Error closing lyrics service: %s", exc)
            loop.call_soon_threadsafe(loop.stop)
        if self._thread is not None and self._thread.is_alive():
            self._thread.join(timeout=timeout_seconds)
        self._thread = None
        self._loop = None

    def request_lyrics(self, track: MediaTrack | None, force: bool = False) -> None:
        """Queue an asynchronous lyrics lookup for ``track`` with deduplication."""
        if track is None or not track.title.strip():
            with self._lock:
                self._active_request_id += 1
                self._last_track_key = None
            self.lyrics_loaded.emit(LyricsDocument(sync_type=LyricsSyncType.NONE))
            return

        dedup_key = (
            track.title.strip().casefold(),
            track.artist.strip().casefold(),
            track.album.strip().casefold(),
        )
        with self._lock:
            if not force and dedup_key == self._last_track_key:
                logger.debug("Skipping duplicate lyrics request for '%s'.", track.title)
                return
            self._last_track_key = dedup_key
            self._active_request_id += 1
            request_id = self._active_request_id

        if self._loop is None or not self._loop.is_running() or self._stopped:
            self.start()

        assert self._loop is not None
        self.lyrics_loading.emit(track)
        asyncio.run_coroutine_threadsafe(
            self._execute_request(request_id, track),
            self._loop,
        )

    def _run_loop(self, ready: threading.Event) -> None:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        self._loop = loop
        ready.set()
        try:
            loop.run_forever()
        finally:
            pending = asyncio.all_tasks(loop)
            for task in pending:
                task.cancel()
            if pending:
                loop.run_until_complete(
                    asyncio.gather(*pending, return_exceptions=True)
                )
            loop.close()

    async def _execute_request(self, request_id: int, track: MediaTrack) -> None:
        try:
            doc = await self._service.fetch_lyrics_for_track(track)
        except LrcLibRateLimitError as exc:
            if self._is_latest(request_id):
                self.lyrics_error.emit(str(exc))
            return
        except LrcLibError as exc:
            if self._is_latest(request_id):
                self.lyrics_error.emit(str(exc))
            return
        except Exception as exc:
            logger.exception("Unexpected error retrieving lyrics: %s", exc)
            if self._is_latest(request_id):
                self.lyrics_error.emit("Unable to retrieve lyrics right now.")
            return

        if self._is_latest(request_id):
            self.lyrics_loaded.emit(doc)

    def _is_latest(self, request_id: int) -> bool:
        with self._lock:
            return request_id == self._active_request_id
