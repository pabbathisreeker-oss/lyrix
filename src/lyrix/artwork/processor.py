"""Album artwork decoding, orientation correction, resizing, and LRU cache."""

from __future__ import annotations

import hashlib
import io
import threading
from collections import OrderedDict

from PIL import Image, ImageOps, UnidentifiedImageError

from lyrix.artwork.models import ProcessedArtwork
from lyrix.core.logging_config import get_logger

logger = get_logger(__name__)

DEFAULT_FULL_MAX_DIM: int = 1024
DEFAULT_BG_MAX_DIM: int = 320
DEFAULT_CACHE_MAX_ENTRIES: int = 24
DEFAULT_CACHE_MAX_BYTES: int = 48 * 1024 * 1024  # 48 MB


def compute_artwork_hash(raw_bytes: bytes) -> str:
    """Return the lowercase SHA-256 hex digest of raw artwork bytes."""
    return hashlib.sha256(raw_bytes).hexdigest()


def _resize_preserve_aspect(image: Image.Image, max_dim: int) -> Image.Image:
    """Resize ``image`` so its longest edge is at most ``max_dim`` without stretching.

    Never upscales images already smaller than ``max_dim``.
    """
    width, height = image.size
    if width <= 0 or height <= 0:
        return image
    longest = max(width, height)
    if longest <= max_dim:
        return image.copy()

    scale = max_dim / float(longest)
    new_width = max(1, int(round(width * scale)))
    new_height = max(1, int(round(height * scale)))
    return image.resize((new_width, new_height), Image.Resampling.LANCZOS)


def _encode_image(image: Image.Image, has_alpha: bool) -> bytes:
    """Encode a Pillow image cleanly into PNG bytes."""
    buffer = io.BytesIO()
    fmt = "PNG" if has_alpha else "JPEG"
    save_kwargs: dict[str, object] = {}
    if fmt == "JPEG":
        save_kwargs = {"quality": 90, "optimize": True}
    else:
        save_kwargs = {"optimize": True}
    image.save(buffer, format=fmt, **save_kwargs)
    return buffer.getvalue()


class ArtworkProcessor:
    """Decodes, normalizes, resizes, and LRU-caches album artwork via Pillow."""

    def __init__(
        self,
        full_max_dim: int = DEFAULT_FULL_MAX_DIM,
        background_max_dim: int = DEFAULT_BG_MAX_DIM,
        max_cache_entries: int = DEFAULT_CACHE_MAX_ENTRIES,
        max_cache_bytes: int = DEFAULT_CACHE_MAX_BYTES,
    ) -> None:
        self._full_max_dim = max(64, int(full_max_dim))
        self._bg_max_dim = max(32, int(background_max_dim))
        self._max_entries = max(1, int(max_cache_entries))
        self._max_bytes = max(1024, int(max_cache_bytes))

        self._lock = threading.Lock()
        self._cache: OrderedDict[str, ProcessedArtwork] = OrderedDict()
        self._cached_bytes: int = 0
        self._decode_count: int = 0

    @property
    def cache_entry_count(self) -> int:
        """Return the number of artworks currently stored in the LRU cache."""
        with self._lock:
            return len(self._cache)

    @property
    def cache_byte_size(self) -> int:
        """Return total approximate byte footprint of cached artwork payloads."""
        with self._lock:
            return self._cached_bytes

    @property
    def decode_count(self) -> int:
        """Return how many times raw bytes were actually decoded (cache misses)."""
        with self._lock:
            return self._decode_count

    def get_cached(self, artwork_hash: str) -> ProcessedArtwork | None:
        """Fetch a cached ``ProcessedArtwork`` and promote it as most-recently-used."""
        with self._lock:
            entry = self._cache.get(artwork_hash)
            if entry is not None:
                self._cache.move_to_end(artwork_hash)
            return entry

    def process(self, raw_bytes: bytes | None) -> ProcessedArtwork | None:
        """Decode and resize ``raw_bytes`` into full and background renditions.

        Returns ``None`` on missing, empty, corrupted, or unsupported images.
        Identical inputs (same SHA-256 hash) are served directly from LRU cache.
        """
        if not raw_bytes:
            return None

        artwork_hash = compute_artwork_hash(raw_bytes)
        cached = self.get_cached(artwork_hash)
        if cached is not None:
            return cached

        try:
            with Image.open(io.BytesIO(raw_bytes)) as opened:
                opened.load()
                transposed = ImageOps.exif_transpose(opened)
                has_alpha = transposed.mode in ("RGBA", "LA") or (
                    transposed.mode == "P" and "transparency" in transposed.info
                )
                target_mode = "RGBA" if has_alpha else "RGB"
                normalized = (
                    transposed
                    if transposed.mode == target_mode
                    else transposed.convert(target_mode)
                )

                original_size = normalized.size
                if original_size[0] <= 0 or original_size[1] <= 0:
                    logger.warning("Ignoring zero-dimension artwork image.")
                    return None

                full_img = _resize_preserve_aspect(normalized, self._full_max_dim)
                bg_img = _resize_preserve_aspect(normalized, self._bg_max_dim)

                full_bytes = _encode_image(full_img, has_alpha=has_alpha)
                bg_bytes = _encode_image(bg_img, has_alpha=has_alpha)
                image_format = "PNG" if has_alpha else "JPEG"

                result = ProcessedArtwork(
                    artwork_hash=artwork_hash,
                    full_image_bytes=full_bytes,
                    background_image_bytes=bg_bytes,
                    full_size=full_img.size,
                    background_size=bg_img.size,
                    original_size=original_size,
                    image_format=image_format,
                )
        except (UnidentifiedImageError, OSError, ValueError, SyntaxError) as exc:
            logger.warning("Failed to decode album artwork: %s", exc)
            return None
        except Exception as exc:
            logger.warning("Unexpected error processing album artwork: %s", exc)
            return None

        self._store_in_cache(result)
        return result

    def clear_cache(self) -> None:
        """Remove all cached artwork renditions from memory."""
        with self._lock:
            self._cache.clear()
            self._cached_bytes = 0

    def _store_in_cache(self, entry: ProcessedArtwork) -> None:
        entry_size = entry.cache_byte_size
        with self._lock:
            self._decode_count += 1
            if entry.artwork_hash in self._cache:
                old = self._cache.pop(entry.artwork_hash)
                self._cached_bytes -= old.cache_byte_size

            self._cache[entry.artwork_hash] = entry
            self._cached_bytes += entry_size
            self._cache.move_to_end(entry.artwork_hash)

            while len(self._cache) > self._max_entries or (
                self._cached_bytes > self._max_bytes and len(self._cache) > 1
            ):
                _evicted_hash, evicted = self._cache.popitem(last=False)
                self._cached_bytes -= evicted.cache_byte_size
