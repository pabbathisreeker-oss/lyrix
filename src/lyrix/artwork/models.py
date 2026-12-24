"""Domain models for processed album artwork and extracted color palettes."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True, slots=True)
class RgbColor:
    """Immutable 8-bit RGB color representation."""

    r: int
    g: int
    b: int

    def __post_init__(self) -> None:
        object.__setattr__(self, "r", max(0, min(255, int(self.r))))
        object.__setattr__(self, "g", max(0, min(255, int(self.g))))
        object.__setattr__(self, "b", max(0, min(255, int(self.b))))

    def to_hex(self) -> str:
        """Return uppercase ``#RRGGBB`` hex representation."""
        return f"#{self.r:02X}{self.g:02X}{self.b:02X}"

    def to_rgb_tuple(self) -> tuple[int, int, int]:
        """Return ``(r, g, b)`` integer tuple."""
        return (self.r, self.g, self.b)

    @classmethod
    def from_hex(cls, hex_color: str) -> RgbColor:
        """Parse a ``#RRGGBB`` hex string into an ``RgbColor``."""
        cleaned = hex_color.strip().lstrip("#")
        if len(cleaned) != 6:
            raise ValueError(f"Expected 6-digit hex color, got: {hex_color!r}")
        return cls(
            r=int(cleaned[0:2], 16),
            g=int(cleaned[2:4], 16),
            b=int(cleaned[4:6], 16),
        )

    @property
    def relative_luminance(self) -> float:
        """Compute WCAG 2.x relative luminance in ``[0.0, 1.0]``."""

        def _linearize(channel: int) -> float:
            srgb = channel / 255.0
            if srgb <= 0.03928:
                return srgb / 12.92
            return ((srgb + 0.055) / 1.055) ** 2.4

        return (
            0.2126 * _linearize(self.r)
            + 0.7152 * _linearize(self.g)
            + 0.0722 * _linearize(self.b)
        )

    def distance_to(self, other: RgbColor) -> float:
        """Return Euclidean distance in RGB space to ``other``."""
        return math.sqrt(
            (self.r - other.r) ** 2
            + (self.g - other.g) ** 2
            + (self.b - other.b) ** 2
        )

    def contrast_ratio(self, other: RgbColor) -> float:
        """Return WCAG contrast ratio between this color and ``other``."""
        lum1 = self.relative_luminance
        lum2 = other.relative_luminance
        lighter = max(lum1, lum2)
        darker = min(lum1, lum2)
        return (lighter + 0.05) / (darker + 0.05)


@dataclass(frozen=True, slots=True)
class ArtworkPalette:
    """Extracted dominant colors, gradient stops, and readable foreground colors."""

    artwork_hash: str
    dominant_colors: tuple[RgbColor, ...]
    gradient_stops: tuple[RgbColor, ...]
    foreground_color: RgbColor
    secondary_foreground_color: RgbColor
    accent_color: RgbColor
    is_fallback: bool = False

    def dominant_hex(self) -> tuple[str, ...]:
        """Return dominant colors as uppercase hex strings."""
        return tuple(c.to_hex() for c in self.dominant_colors)

    def gradient_hex(self) -> tuple[str, ...]:
        """Return complementary gradient stops as uppercase hex strings."""
        return tuple(c.to_hex() for c in self.gradient_stops)

    def to_dict(self) -> dict[str, Any]:
        """Serialize palette to a JSON-compatible dictionary."""
        return {
            "artwork_hash": self.artwork_hash,
            "dominant_colors": [c.to_hex() for c in self.dominant_colors],
            "gradient_stops": [c.to_hex() for c in self.gradient_stops],
            "foreground_color": self.foreground_color.to_hex(),
            "secondary_foreground_color": self.secondary_foreground_color.to_hex(),
            "accent_color": self.accent_color.to_hex(),
            "is_fallback": self.is_fallback,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> ArtworkPalette:
        """Deserialize a palette dictionary produced by ``to_dict()``."""
        return cls(
            artwork_hash=str(data["artwork_hash"]),
            dominant_colors=tuple(
                RgbColor.from_hex(h) for h in data.get("dominant_colors", [])
            ),
            gradient_stops=tuple(
                RgbColor.from_hex(h) for h in data.get("gradient_stops", [])
            ),
            foreground_color=RgbColor.from_hex(data["foreground_color"]),
            secondary_foreground_color=RgbColor.from_hex(
                data["secondary_foreground_color"]
            ),
            accent_color=RgbColor.from_hex(data["accent_color"]),
            is_fallback=bool(data.get("is_fallback", False)),
        )


def make_fallback_palette(artwork_hash: str = "fallback") -> ArtworkPalette:
    """Return a cohesive dark LYRIX fallback palette when artwork is missing."""
    dominant = (
        RgbColor(18, 22, 34),
        RgbColor(34, 30, 62),
        RgbColor(124, 106, 246),
    )
    gradients = (
        RgbColor(14, 17, 26),
        RgbColor(30, 26, 58),
        RgbColor(74, 58, 168),
    )
    return ArtworkPalette(
        artwork_hash=artwork_hash,
        dominant_colors=dominant,
        gradient_stops=gradients,
        foreground_color=RgbColor(246, 248, 252),
        secondary_foreground_color=RgbColor(186, 194, 212),
        accent_color=RgbColor(156, 140, 255),
        is_fallback=True,
    )


@dataclass(frozen=True, slots=True)
class ProcessedArtwork:
    """Decoded, orientation-corrected, aspect-preserved artwork renditions."""

    artwork_hash: str
    full_image_bytes: bytes
    background_image_bytes: bytes
    full_size: tuple[int, int]
    background_size: tuple[int, int]
    original_size: tuple[int, int]
    image_format: str = "PNG"

    @property
    def cache_byte_size(self) -> int:
        """Approximate memory footprint of stored image payloads in bytes."""
        return len(self.full_image_bytes) + len(self.background_image_bytes)


@dataclass(frozen=True, slots=True)
class ArtworkResult:
    """Combined output of artwork processing and palette extraction."""

    artwork: ProcessedArtwork | None
    palette: ArtworkPalette
    from_cache: bool = False
