"""Base interfaces and metadata for LYRIX visual lyric styles."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from enum import Enum

from PySide6.QtCore import QRect
from PySide6.QtGui import QColor, QPainter

from lyrix.overlay.models import OverlayRenderData


class StyleId(Enum):
    """Identifiers for the five original LYRIX overlay visual styles."""

    KARAOKE = "karaoke"
    MINIMAL = "minimal"
    FLOATING = "floating"
    TYPEWRITER = "typewriter"
    NATIVE_DESIGN = "native_design"


class AppearanceMode(Enum):
    """Overlay color polarity."""

    DARK = "dark"
    LIGHT = "light"


@dataclass(frozen=True, slots=True)
class StyleMetadata:
    """Display metadata for a lyric visual style."""

    style_id: StyleId
    name: str
    description: str
    supports_light_mode: bool = True


@dataclass(frozen=True, slots=True)
class StylePalette:
    """Color palette resolved for a given ``AppearanceMode``."""

    primary_text: QColor
    muted_text: QColor
    accent: QColor
    completed_text: QColor
    bubble_bg: QColor
    bubble_active_bg: QColor
    bubble_border: QColor
    shadow: QColor


def get_style_palette(
    mode: AppearanceMode,
    text_color: str | None = None,
    highlight_color: str | None = None,
    secondary_text_color: str | None = None,
) -> StylePalette:
    """Return an original LYRIX color palette for ``mode`` with optional overrides."""
    if mode == AppearanceMode.LIGHT:
        base = StylePalette(
            primary_text=QColor(22, 26, 36, 245),
            muted_text=QColor(72, 82, 102, 185),
            accent=QColor(102, 82, 235, 255),
            completed_text=QColor(34, 38, 52, 240),
            bubble_bg=QColor(246, 248, 252, 225),
            bubble_active_bg=QColor(235, 232, 255, 242),
            bubble_border=QColor(198, 206, 222, 210),
            shadow=QColor(255, 255, 255, 130),
        )
    else:
        base = StylePalette(
            primary_text=QColor(246, 248, 252, 250),
            muted_text=QColor(186, 194, 212, 160),
            accent=QColor(156, 140, 255, 255),
            completed_text=QColor(240, 242, 250, 245),
            bubble_bg=QColor(22, 26, 36, 215),
            bubble_active_bg=QColor(40, 35, 74, 235),
            bubble_border=QColor(68, 76, 102, 195),
            shadow=QColor(0, 0, 0, 175),
        )

    primary = QColor(text_color) if text_color else base.primary_text
    accent = QColor(highlight_color) if highlight_color else base.accent
    muted = QColor(secondary_text_color) if secondary_text_color else base.muted_text
    if not primary.isValid():
        primary = base.primary_text
    if not accent.isValid():
        accent = base.accent
    if not muted.isValid():
        muted = base.muted_text

    return StylePalette(
        primary_text=primary,
        muted_text=muted,
        accent=accent,
        completed_text=primary,
        bubble_bg=base.bubble_bg,
        bubble_active_bg=base.bubble_active_bg,
        bubble_border=base.bubble_border,
        shadow=base.shadow,
    )


class LyricStyleRenderer(ABC):
    """Abstract renderer implemented by each independent LYRIX lyric style."""

    @property
    @abstractmethod
    def metadata(self) -> StyleMetadata:
        """Return style identifier, title, and description."""

    @abstractmethod
    def render(
        self,
        painter: QPainter,
        rect: QRect,
        data: OverlayRenderData,
        appearance: AppearanceMode,
        scale: float = 1.0,
    ) -> None:
        """Paint lyrics inside ``rect`` using ``data`` and ``appearance``."""
