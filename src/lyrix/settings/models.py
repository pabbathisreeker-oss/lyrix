"""Validated application settings schema and defaults."""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from typing import Any

from lyrix.styles.base import AppearanceMode, StyleId
from lyrix.styles.formations import FormationId

_HEX_COLOR_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")

MIN_FONT_SIZE_PT = 12
MAX_FONT_SIZE_PT = 48
MIN_OVERLAY_OPACITY = 0.2
MAX_OVERLAY_OPACITY = 1.0
MIN_OVERLAY_WIDTH = 360
MAX_OVERLAY_WIDTH = 3840
MIN_OVERLAY_HEIGHT = 120
MAX_OVERLAY_HEIGHT = 2160
MIN_TIMING_OFFSET_MS = -5000
MAX_TIMING_OFFSET_MS = 5000


def _clamp_int(value: Any, default: int, minimum: int, maximum: int) -> int:
    if isinstance(value, bool):
        return default
    try:
        ival = int(round(float(value)))
    except (TypeError, ValueError):
        return default
    return max(minimum, min(maximum, ival))


def _clamp_float(value: Any, default: float, minimum: float, maximum: float) -> float:
    if isinstance(value, bool):
        return default
    try:
        fval = float(value)
    except (TypeError, ValueError):
        return default
    return max(minimum, min(maximum, fval))


def _validate_hex_color(value: Any, default: str) -> str:
    if isinstance(value, str) and _HEX_COLOR_RE.match(value.strip()):
        return value.strip().upper()
    return default


def _validate_optional_int(value: Any) -> int | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        return int(round(float(value)))
    except (TypeError, ValueError):
        return None


@dataclass(frozen=True, slots=True)
class AppSettings:
    """Strongly typed, validated user preferences persisted in SQLite."""

    # Appearance & Typography
    font_family: str = "Segoe UI"
    font_size_pt: int = 21
    text_color: str = "#F6F8FC"
    highlight_color: str = "#9C8CFF"
    secondary_text_color: str = "#BAC2D4"
    style_id: str = StyleId.KARAOKE.value
    appearance_mode: str = AppearanceMode.DARK.value

    # Overlay Geometry & Visibility
    overlay_opacity: float = 1.0
    overlay_x: int | None = None
    overlay_y: int | None = None
    overlay_width: int = 760
    overlay_height: int = 190
    monitor_index: int = 0
    overlay_visible: bool = False

    # Behavior & Timing
    start_with_windows: bool = False
    timing_offset_ms: int = 0
    keep_screen_awake: bool = False
    minimize_to_tray: bool = False

    # Immersive & Studio Visuals
    background_mode: str = "dynamic_artwork"
    blur_intensity: float = 0.65
    dark_overlay_opacity: float = 0.45
    glow_intensity: float = 0.60
    saturation: float = 1.0
    animation_intensity: float = 0.70
    animations_enabled: bool = True
    show_clock: bool = True
    show_date: bool = True

    # Ambient Edge Glow (independently configurable)
    edge_glow_enabled: bool = True
    edge_glow_intensity: float = 0.75
    edge_glow_speed: float = 1.0
    edge_glow_thickness: int = 18
    edge_glow_opacity: float = 0.75

    # Immersive Lyric Formation
    lyric_formation: str = FormationId.CONSTELLATION.value
    formation_intensity: float = 0.75

    def validated(self) -> AppSettings:
        """Return a copy with every field clamped/validated to safe bounds."""
        defaults = AppSettings()

        font_family = (
            self.font_family.strip()
            if isinstance(self.font_family, str) and self.font_family.strip()
            else defaults.font_family
        )

        valid_styles = {s.value for s in StyleId}
        style_id = self.style_id if self.style_id in valid_styles else defaults.style_id

        valid_modes = {m.value for m in AppearanceMode}
        appearance_mode = (
            self.appearance_mode
            if self.appearance_mode in valid_modes
            else defaults.appearance_mode
        )

        valid_bg_modes = {"full_artwork", "blurred_artwork", "dynamic_artwork"}
        bg_mode = (
            self.background_mode
            if self.background_mode in valid_bg_modes
            else defaults.background_mode
        )

        valid_formations = {f.value for f in FormationId}
        formation = (
            self.lyric_formation
            if self.lyric_formation in valid_formations
            else defaults.lyric_formation
        )

        return AppSettings(
            font_family=font_family,
            font_size_pt=_clamp_int(
                self.font_size_pt, defaults.font_size_pt, MIN_FONT_SIZE_PT, MAX_FONT_SIZE_PT
            ),
            text_color=_validate_hex_color(self.text_color, defaults.text_color),
            highlight_color=_validate_hex_color(
                self.highlight_color, defaults.highlight_color
            ),
            secondary_text_color=_validate_hex_color(
                self.secondary_text_color, defaults.secondary_text_color
            ),
            style_id=style_id,
            appearance_mode=appearance_mode,
            overlay_opacity=round(
                _clamp_float(
                    self.overlay_opacity,
                    defaults.overlay_opacity,
                    MIN_OVERLAY_OPACITY,
                    MAX_OVERLAY_OPACITY,
                ),
                2,
            ),
            overlay_x=_validate_optional_int(self.overlay_x),
            overlay_y=_validate_optional_int(self.overlay_y),
            overlay_width=_clamp_int(
                self.overlay_width, defaults.overlay_width, MIN_OVERLAY_WIDTH, MAX_OVERLAY_WIDTH
            ),
            overlay_height=_clamp_int(
                self.overlay_height,
                defaults.overlay_height,
                MIN_OVERLAY_HEIGHT,
                MAX_OVERLAY_HEIGHT,
            ),
            monitor_index=max(0, _clamp_int(self.monitor_index, 0, 0, 32)),
            overlay_visible=bool(self.overlay_visible),
            start_with_windows=bool(self.start_with_windows),
            timing_offset_ms=_clamp_int(
                self.timing_offset_ms,
                defaults.timing_offset_ms,
                MIN_TIMING_OFFSET_MS,
                MAX_TIMING_OFFSET_MS,
            ),
            keep_screen_awake=bool(self.keep_screen_awake),
            minimize_to_tray=bool(self.minimize_to_tray),
            background_mode=bg_mode,
            blur_intensity=round(_clamp_float(self.blur_intensity, 0.65, 0.0, 1.0), 2),
            dark_overlay_opacity=round(
                _clamp_float(self.dark_overlay_opacity, 0.45, 0.0, 0.9), 2
            ),
            glow_intensity=round(_clamp_float(self.glow_intensity, 0.60, 0.0, 1.0), 2),
            saturation=round(_clamp_float(self.saturation, 1.0, 0.0, 2.0), 2),
            animation_intensity=round(
                _clamp_float(self.animation_intensity, 0.70, 0.1, 2.0), 2
            ),
            animations_enabled=bool(self.animations_enabled),
            show_clock=bool(self.show_clock),
            show_date=bool(self.show_date),
            edge_glow_enabled=bool(self.edge_glow_enabled),
            edge_glow_intensity=round(_clamp_float(self.edge_glow_intensity, 0.75, 0.0, 1.0), 2),
            edge_glow_speed=round(_clamp_float(self.edge_glow_speed, 1.0, 0.2, 3.0), 2),
            edge_glow_thickness=_clamp_int(self.edge_glow_thickness, 18, 4, 48),
            edge_glow_opacity=round(_clamp_float(self.edge_glow_opacity, 0.75, 0.0, 1.0), 2),
            lyric_formation=formation,
            formation_intensity=round(_clamp_float(self.formation_intensity, 0.75, 0.2, 1.5), 2),
        )

    def to_dict(self) -> dict[str, Any]:
        """Serialize settings to a plain JSON-compatible dictionary."""
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> AppSettings:
        """Build a validated ``AppSettings`` instance from partial raw data."""
        defaults = cls()
        return cls(
            font_family=data.get("font_family", defaults.font_family),
            font_size_pt=data.get("font_size_pt", defaults.font_size_pt),
            text_color=data.get("text_color", defaults.text_color),
            highlight_color=data.get("highlight_color", defaults.highlight_color),
            secondary_text_color=data.get(
                "secondary_text_color", defaults.secondary_text_color
            ),
            style_id=data.get("style_id", defaults.style_id),
            appearance_mode=data.get("appearance_mode", defaults.appearance_mode),
            overlay_opacity=data.get("overlay_opacity", defaults.overlay_opacity),
            overlay_x=data.get("overlay_x", defaults.overlay_x),
            overlay_y=data.get("overlay_y", defaults.overlay_y),
            overlay_width=data.get("overlay_width", defaults.overlay_width),
            overlay_height=data.get("overlay_height", defaults.overlay_height),
            monitor_index=data.get("monitor_index", defaults.monitor_index),
            overlay_visible=data.get("overlay_visible", defaults.overlay_visible),
            start_with_windows=data.get(
                "start_with_windows", defaults.start_with_windows
            ),
            timing_offset_ms=data.get("timing_offset_ms", defaults.timing_offset_ms),
            keep_screen_awake=data.get("keep_screen_awake", defaults.keep_screen_awake),
            minimize_to_tray=data.get("minimize_to_tray", defaults.minimize_to_tray),
            background_mode=data.get("background_mode", defaults.background_mode),
            blur_intensity=data.get("blur_intensity", defaults.blur_intensity),
            dark_overlay_opacity=data.get(
                "dark_overlay_opacity", defaults.dark_overlay_opacity
            ),
            glow_intensity=data.get("glow_intensity", defaults.glow_intensity),
            saturation=data.get("saturation", defaults.saturation),
            animation_intensity=data.get(
                "animation_intensity", defaults.animation_intensity
            ),
            animations_enabled=data.get(
                "animations_enabled", defaults.animations_enabled
            ),
            show_clock=data.get("show_clock", defaults.show_clock),
            show_date=data.get("show_date", defaults.show_date),
            edge_glow_enabled=data.get("edge_glow_enabled", defaults.edge_glow_enabled),
            edge_glow_intensity=data.get("edge_glow_intensity", defaults.edge_glow_intensity),
            edge_glow_speed=data.get("edge_glow_speed", defaults.edge_glow_speed),
            edge_glow_thickness=data.get("edge_glow_thickness", defaults.edge_glow_thickness),
            edge_glow_opacity=data.get("edge_glow_opacity", defaults.edge_glow_opacity),
            lyric_formation=data.get("lyric_formation", defaults.lyric_formation),
            formation_intensity=data.get("formation_intensity", defaults.formation_intensity),
        ).validated()
