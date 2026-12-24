"""Asynchronous background worker for album artwork processing and palettes."""

from __future__ import annotations

import threading
from concurrent.futures import ThreadPoolExecutor

from PySide6.QtCore import QObject, Signal

from lyrix.artwork.models import ArtworkResult, make_fallback_palette
from lyrix.artwork.palette import PaletteExtractor
from lyrix.artwork.processor import ArtworkProcessor, compute_artwork_hash
from lyrix.core.logging_config import get_logger

logger = get_logger(__name__)


class ArtworkWorkerService(QObject):
    """Processes album artwork and extracts dominant palettes off the UI thread."""

    artwork_ready = Signal(object)

    def __init__(
        self,
        processor: ArtworkProcessor,
        palette_extractor: PaletteExtractor,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._processor = processor
        self._palette_extractor = palette_extractor
        self._executor = ThreadPoolExecutor(
            max_workers=1, thread_name_prefix="lyrix-artwork"
        )
        self._lock = threading.Lock()
        self._last_hash: str | None = None
        self._active_request_id: int = 0
        self._stopped = False

    def submit_artwork(self, raw_bytes: bytes | None, force: bool = False) -> None:
        """Queue asynchronous artwork processing, deduplicating identical hashes."""
        if self._stopped:
            return

        if not raw_bytes:
            with self._lock:
                if not force and self._last_hash is None:
                    return
                self._last_hash = None
                self._active_request_id += 1
            self.artwork_ready.emit(
                ArtworkResult(artwork=None, palette=make_fallback_palette(), from_cache=True)
            )
            return

        artwork_hash = compute_artwork_hash(raw_bytes)
        with self._lock:
            if not force and artwork_hash == self._last_hash:
                return
            self._last_hash = artwork_hash
            self._active_request_id += 1
            request_id = self._active_request_id

        self._executor.submit(self._run_job, request_id, raw_bytes)

    def stop(self) -> None:
        """Shut down the artwork worker thread cleanly."""
        self._stopped = True
        self._executor.shutdown(wait=False, cancel_futures=True)

    def _run_job(self, request_id: int, raw_bytes: bytes) -> None:
        try:
            was_cached = self._processor.get_cached(compute_artwork_hash(raw_bytes)) is not None
            processed = self._processor.process(raw_bytes)
            if processed is None:
                result = ArtworkResult(
                    artwork=None,
                    palette=make_fallback_palette(),
                    from_cache=False,
                )
            else:
                palette = self._palette_extractor.extract_from_bytes(
                    processed.artwork_hash,
                    processed.background_image_bytes,
                )
                result = ArtworkResult(
                    artwork=processed,
                    palette=palette,
                    from_cache=was_cached,
                )
        except Exception as exc:
            logger.warning("Artwork worker job failed: %s", exc)
            result = ArtworkResult(
                artwork=None,
                palette=make_fallback_palette(),
                from_cache=False,
            )

        with self._lock:
            if request_id != self._active_request_id or self._stopped:
                return
        self.artwork_ready.emit(result)
