"""Dominant color extraction, gradient generation, and palette caching."""

from __future__ import annotations

import colorsys
import io
import threading
from collections import OrderedDict
from typing import Protocol

from PIL import Image, UnidentifiedImageError

from lyrix.artwork.models import ArtworkPalette, RgbColor, make_fallback_palette
from lyrix.core.logging_config import get_logger

logger = get_logger(__name__)

DEFAULT_COLOR_COUNT: int = 5
DEFAULT_MIN_COLOR_COUNT: int = 3
DEFAULT_MIN_DISTANCE: float = 42.0
DEFAULT_PALETTE_CACHE_ENTRIES: int = 64


class PaletteCacheStore(Protocol):
    """Protocol implemented by persistent palette repositories."""

    def get(self, artwork_hash: str) -> ArtworkPalette | None: ...

    def put(self, palette: ArtworkPalette) -> None: ...


def _shift_color(color: RgbColor, hue_shift: float, sat_mult: float, val_mult: float) -> RgbColor:
    """Create a complementary or darkened color variant via HSV adjustment."""
    h, s, v = colorsys.rgb_to_hsv(color.r / 255.0, color.g / 255.0, color.b / 255.0)
    h = (h + hue_shift) % 1.0
    s = max(0.0, min(1.0, s * sat_mult))
    v = max(0.0, min(1.0, v * val_mult))
    r, g, b = colorsys.hsv_to_rgb(h, s, v)
    return RgbColor(round(r * 255), round(g * 255), round(b * 255))


def _choose_foreground_colors(base_bg: RgbColor) -> tuple[RgbColor, RgbColor]:
    """Select high-contrast primary and secondary foreground colors."""
    light_fg = RgbColor(246, 248, 252)
    light_sec = RgbColor(196, 204, 222)
    dark_fg = RgbColor(18, 22, 32)
    dark_sec = RgbColor(66, 74, 94)

    if light_fg.contrast_ratio(base_bg) >= dark_fg.contrast_ratio(base_bg):
        return light_fg, light_sec
    return dark_fg, dark_sec


def _choose_accent_color(colors: tuple[RgbColor, ...], bg: RgbColor) -> RgbColor:
    """Pick the most vibrant color that remains legible against ``bg``."""
    best = colors[0]
    best_score = -1.0
    for c in colors:
        _h, s, v = colorsys.rgb_to_hsv(c.r / 255.0, c.g / 255.0, c.b / 255.0)
        score = s * 0.7 + v * 0.3
        if score > best_score:
            best_score = score
            best = c

    # Gently brighten/lift dark accents for dark backgrounds.
    if bg.relative_luminance < 0.3 and best.relative_luminance < 0.25:
        return _shift_color(best, 0.0, 1.15, 1.55)
    return best


def _extract_distinct_dominant_colors(
    image: Image.Image,
    target_count: int = DEFAULT_COLOR_COUNT,
    min_distance: float = DEFAULT_MIN_DISTANCE,
) -> tuple[RgbColor, ...]:
    """Extract 3–5 distinct dominant colors using Pillow median-cut quantization."""
    working = image.convert("RGB")
    working.thumbnail((128, 128), Image.Resampling.BILINEAR)

    quantized = working.quantize(colors=16, method=Image.Quantize.MEDIANCUT)
    raw_palette = quantized.getpalette() or []
    counts = quantized.getcolors(maxcolors=256) or []
    counts.sort(key=lambda item: item[0], reverse=True)

    candidates: list[RgbColor] = []
    for _count, index in counts:
        offset = index * 3
        if offset + 2 < len(raw_palette):
            candidates.append(
                RgbColor(
                    raw_palette[offset],
                    raw_palette[offset + 1],
                    raw_palette[offset + 2],
                )
            )

    if not candidates:
        return make_fallback_palette().dominant_colors

    selected: list[RgbColor] = []
    # First pass: enforce minimum perceptual RGB distance.
    for color in candidates:
        if all(color.distance_to(existing) >= min_distance for existing in selected):
            selected.append(color)
            if len(selected) >= target_count:
                break

    # Second pass: relax distance if fewer than 3 colors were found (monochrome art).
    if len(selected) < DEFAULT_MIN_COLOR_COUNT:
        for color in candidates:
            if all(color.distance_to(existing) >= 10.0 for existing in selected):
                selected.append(color)
                if len(selected) >= DEFAULT_MIN_COLOR_COUNT:
                    break

    # Final fallback: synthesize subtle complementary/tinted stops so we always have 3–5.
    anchor = selected[0]
    shifts = (0.08, -0.08, 0.42)
    idx = 0
    while len(selected) < DEFAULT_MIN_COLOR_COUNT:
        selected.append(_shift_color(anchor, shifts[idx % len(shifts)], 1.05, 0.8 + 0.25 * idx))
        idx += 1

    return tuple(selected[:target_count])


def _build_gradient_stops(dominant: tuple[RgbColor, ...]) -> tuple[RgbColor, ...]:
    """Derive smooth complementary background gradient stops from dominant colors."""
    stops: list[RgbColor] = []
    for idx, color in enumerate(dominant[:3]):
        # Slightly deepen stops for legibility behind clock and lyrics.
        val_factor = 0.55 if idx == 0 else (0.72 if idx == 1 else 0.85)
        stops.append(_shift_color(color, 0.0, 1.08, val_factor))
    # Add one complementary ambient stop for Dynamic Artwork motion.
    stops.append(_shift_color(dominant[0], 0.14, 1.15, 0.78))
    return tuple(stops)


class PaletteExtractor:
    """Extracts and caches dominant color palettes keyed by artwork SHA-256 hash."""

    def __init__(
        self,
        cache_store: PaletteCacheStore | None = None,
        max_memory_entries: int = DEFAULT_PALETTE_CACHE_ENTRIES,
        color_count: int = DEFAULT_COLOR_COUNT,
        min_distance: float = DEFAULT_MIN_DISTANCE,
    ) -> None:
        self._store = cache_store
        self._max_entries = max(1, int(max_memory_entries))
        self._color_count = max(DEFAULT_MIN_COLOR_COUNT, min(5, int(color_count)))
        self._min_distance = max(0.0, float(min_distance))

        self._lock = threading.Lock()
        self._memory_cache: OrderedDict[str, ArtworkPalette] = OrderedDict()
        self._extraction_count: int = 0

    @property
    def extraction_count(self) -> int:
        """Return how many times Pillow quantization was executed (cache misses)."""
        with self._lock:
            return self._extraction_count

    @property
    def memory_cache_count(self) -> int:
        """Return number of palettes currently held in memory."""
        with self._lock:
            return len(self._memory_cache)

    def extract_from_bytes(
        self,
        artwork_hash: str,
        image_bytes: bytes | None,
    ) -> ArtworkPalette:
        """Return a cached or freshly extracted palette for ``artwork_hash``."""
        if not artwork_hash or not image_bytes:
            return make_fallback_palette(artwork_hash or "fallback")

        cached = self._get_from_memory(artwork_hash)
        if cached is not None:
            return cached

        if self._store is not None:
            persisted = self._store.get(artwork_hash)
            if persisted is not None:
                self._put_in_memory(persisted)
                return persisted

        try:
            with Image.open(io.BytesIO(image_bytes)) as img:
                img.load()
                dominant = _extract_distinct_dominant_colors(
                    img,
                    target_count=self._color_count,
                    min_distance=self._min_distance,
                )
        except (UnidentifiedImageError, OSError, ValueError, SyntaxError) as exc:
            logger.warning("Failed to extract palette from artwork: %s", exc)
            return make_fallback_palette(artwork_hash)

        gradients = _build_gradient_stops(dominant)
        fg, sec_fg = _choose_foreground_colors(gradients[0])
        accent = _choose_accent_color(dominant, gradients[0])

        palette = ArtworkPalette(
            artwork_hash=artwork_hash,
            dominant_colors=dominant,
            gradient_stops=gradients,
            foreground_color=fg,
            secondary_foreground_color=sec_fg,
            accent_color=accent,
            is_fallback=False,
        )

        with self._lock:
            self._extraction_count += 1
        self._put_in_memory(palette)

        if self._store is not None:
            self._store.put(palette)

        return palette

    def clear_memory_cache(self) -> None:
        """Remove all in-memory cached palettes."""
        with self._lock:
            self._memory_cache.clear()

    def _get_from_memory(self, artwork_hash: str) -> ArtworkPalette | None:
        with self._lock:
            entry = self._memory_cache.get(artwork_hash)
            if entry is not None:
                self._memory_cache.move_to_end(artwork_hash)
            return entry

    def _put_in_memory(self, palette: ArtworkPalette) -> None:
        with self._lock:
            if palette.artwork_hash in self._memory_cache:
                self._memory_cache.move_to_end(palette.artwork_hash)
            self._memory_cache[palette.artwork_hash] = palette
            while len(self._memory_cache) > self._max_entries:
                self._memory_cache.popitem(last=False)
