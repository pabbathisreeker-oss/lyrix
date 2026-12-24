"""Unit tests for dominant color palette extraction and SQLite caching."""

from __future__ import annotations

import io
from pathlib import Path

from PIL import Image, ImageDraw

from lyrix.artwork.palette import PaletteExtractor
from lyrix.database.db import DatabaseManager
from lyrix.database.palette_cache import ArtworkPaletteRepository
from lyrix.database.settings_repo import SettingsRepository


def _make_colorful_artwork() -> bytes:
    img = Image.new("RGB", (240, 240), (20, 30, 80))
    draw = ImageDraw.Draw(img)
    draw.rectangle([0, 0, 120, 240], fill=(220, 50, 90))
    draw.rectangle([120, 120, 240, 240], fill=(40, 190, 160))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def test_palette_extraction_and_memory_and_sqlite_persistence(tmp_path: Path) -> None:
    db_path = tmp_path / "palettes.db"
    db = DatabaseManager(db_path=db_path)

    # Confirm adding artwork_palettes preserves existing app_settings.
    settings_repo = SettingsRepository(db)
    settings_repo.save_one("font_size_pt", 24)

    palette_repo = ArtworkPaletteRepository(db)
    extractor = PaletteExtractor(cache_store=palette_repo)

    raw = _make_colorful_artwork()
    palette = extractor.extract_from_bytes("hash-abc", raw)
    assert palette.is_fallback is False
    assert 3 <= len(palette.dominant_colors) <= 5
    assert len(palette.gradient_stops) >= 3
    assert palette.foreground_color.to_hex().startswith("#")
    assert extractor.extraction_count == 1
    assert palette_repo.count() == 1

    # Memory cache hit skips extraction.
    again = extractor.extract_from_bytes("hash-abc", raw)
    assert again == palette
    assert extractor.extraction_count == 1

    # Fresh extractor reads straight from SQLite without re-quantizing.
    fresh_extractor = PaletteExtractor(cache_store=ArtworkPaletteRepository(db))
    persisted = fresh_extractor.extract_from_bytes("hash-abc", raw)
    assert persisted == palette
    assert fresh_extractor.extraction_count == 0

    # Existing settings remain intact.
    assert settings_repo.load_all()["font_size_pt"] == 24


def test_palette_extractor_fallback_on_missing_or_corrupt_bytes() -> None:
    extractor = PaletteExtractor()
    fallback_none = extractor.extract_from_bytes("", None)
    assert fallback_none.is_fallback is True
    assert len(fallback_none.dominant_colors) == 3

    fallback_bad = extractor.extract_from_bytes("bad-hash", b"corrupt image data")
    assert fallback_bad.is_fallback is True
    assert fallback_bad.artwork_hash == "bad-hash"
