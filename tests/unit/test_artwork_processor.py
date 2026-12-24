"""Unit tests for ArtworkProcessor resizing, hashing, LRU cache, and errors."""

from __future__ import annotations

import hashlib
import io

from PIL import Image

from lyrix.artwork.processor import ArtworkProcessor


def _make_image_bytes(
    size: tuple[int, int],
    color: tuple[int, int, int] | tuple[int, int, int, int],
    fmt: str = "PNG",
    mode: str = "RGB",
) -> bytes:
    img = Image.new(mode, size, color)
    buf = io.BytesIO()
    img.save(buf, format=fmt)
    return buf.getvalue()


def test_processor_resizes_preserving_aspect_ratio_and_hashes() -> None:
    raw = _make_image_bytes((2048, 1024), (120, 40, 200), fmt="JPEG")
    processor = ArtworkProcessor(full_max_dim=1024, background_max_dim=320)

    processed = processor.process(raw)
    assert processed is not None
    assert processed.artwork_hash == hashlib.sha256(raw).hexdigest()
    assert processed.original_size == (2048, 1024)
    assert processed.full_size == (1024, 512)
    assert processed.background_size == (320, 160)
    assert processor.decode_count == 1

    # Cache hit skips re-decoding completely.
    again = processor.process(raw)
    assert again is processed
    assert processor.decode_count == 1


def test_processor_does_not_upscale_small_images_and_keeps_alpha() -> None:
    raw = _make_image_bytes((200, 150), (80, 160, 240, 180), fmt="PNG", mode="RGBA")
    processor = ArtworkProcessor()

    processed = processor.process(raw)
    assert processed is not None
    assert processed.full_size == (200, 150)
    assert processed.background_size == (200, 150)
    assert processed.image_format == "PNG"


def test_processor_handles_empty_and_invalid_image_bytes() -> None:
    processor = ArtworkProcessor()
    assert processor.process(None) is None
    assert processor.process(b"") is None
    assert processor.process(b"not a valid image payload") is None
    assert processor.decode_count == 0


def test_processor_lru_cache_eviction() -> None:
    processor = ArtworkProcessor(max_cache_entries=2)
    raw1 = _make_image_bytes((120, 120), (255, 0, 0))
    raw2 = _make_image_bytes((120, 120), (0, 255, 0))
    raw3 = _make_image_bytes((120, 120), (0, 0, 255))

    p1 = processor.process(raw1)
    p2 = processor.process(raw2)
    assert p1 is not None and p2 is not None
    # Touch p1 so p2 becomes least-recently-used.
    assert processor.get_cached(p1.artwork_hash) is p1

    p3 = processor.process(raw3)
    assert p3 is not None
    assert processor.cache_entry_count == 2
    assert processor.get_cached(p1.artwork_hash) is not None
    assert processor.get_cached(p2.artwork_hash) is None
    assert processor.get_cached(p3.artwork_hash) is not None
