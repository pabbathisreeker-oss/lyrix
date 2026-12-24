"""Data models for desktop overlay rendering and monitor selection."""

from __future__ import annotations

from dataclasses import dataclass

from lyrix.parsing.models import LyricLine, LyricsSyncType


@dataclass(frozen=True, slots=True)
class MonitorInfo:
    """Metadata describing an available desktop display."""

    index: int
    name: str
    width: int
    height: int
    x: int
    y: int

    @property
    def display_label(self) -> str:
        """Human-readable label for monitor selection dropdowns."""
        clean_name = self.name.strip()
        if not clean_name or clean_name.startswith("\\\\.\\") or clean_name.upper().startswith("DISPLAY"):
            return f"Display {self.index + 1} ({self.width}×{self.height})"
        return f"Display {self.index + 1} · {clean_name} ({self.width}×{self.height})"


@dataclass(frozen=True, slots=True)
class OverlayRenderData:
    """Lightweight view model consumed by ``LyricsOverlayWindow``."""

    sync_mode: LyricsSyncType = LyricsSyncType.NONE
    previous_line: LyricLine | None = None
    current_line: LyricLine | None = None
    next_line: LyricLine | None = None
    active_word_index: int | None = None
    position_ms: int = 0
    plain_preview_line: str = ""
    is_playing: bool = False
    # Optional user customization overrides from Settings
    font_family: str = "Segoe UI"
    font_size_pt: int = 21
    text_color: str | None = None
    highlight_color: str | None = None
    secondary_text_color: str | None = None
