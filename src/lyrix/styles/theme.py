"""Visual theme tokens and global Qt stylesheet for LYRIX."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ThemePalette:
    """Color and typography tokens defining the LYRIX dark interface."""

    bg_canvas: str = "#0C0E13"
    bg_sidebar: str = "#12151D"
    bg_surface: str = "#171B25"
    bg_surface_elevated: str = "#1E2330"
    bg_hover: str = "#222838"

    border_subtle: str = "#232836"
    border_strong: str = "#31384C"

    text_primary: str = "#F2F4F8"
    text_secondary: str = "#9CA6BA"
    text_muted: str = "#6B7489"

    accent: str = "#7C6AF6"
    accent_hover: str = "#9081F8"
    accent_soft: str = "rgba(124, 106, 246, 0.16)"
    accent_border: str = "rgba(124, 106, 246, 0.42)"

    status_idle: str = "#6B7489"
    status_ready: str = "#34D399"

    font_family: str = '"Segoe UI Variable", "Segoe UI", "Inter", sans-serif'


DARK_THEME = ThemePalette()


def build_application_stylesheet(palette: ThemePalette = DARK_THEME) -> str:
    """Generate the global QSS stylesheet for the main desktop window."""
    return f"""
QWidget {{
    color: {palette.text_primary};
    font-family: {palette.font_family};
    font-size: 13px;
}}

QMainWindow, #MainWindowRoot {{
    background-color: {palette.bg_canvas};
}}

#Sidebar {{
    background-color: {palette.bg_sidebar};
    border-right: 1px solid {palette.border_subtle};
}}

#BrandTitle {{
    font-size: 18px;
    font-weight: 700;
    letter-spacing: 2px;
    color: {palette.text_primary};
}}

#BrandSubtitle {{
    font-size: 11px;
    font-weight: 500;
    color: {palette.text_muted};
}}

#SidebarSectionLabel {{
    font-size: 10px;
    font-weight: 600;
    letter-spacing: 1.2px;
    color: {palette.text_muted};
    padding-left: 12px;
}}

#NavButton {{
    background-color: transparent;
    border: 1px solid transparent;
    border-radius: 10px;
    padding: 10px 14px;
    text-align: left;
    font-size: 13px;
    font-weight: 500;
    color: {palette.text_secondary};
}}

#NavButton:hover {{
    background-color: {palette.bg_hover};
    color: {palette.text_primary};
}}

#NavButton:checked {{
    background-color: {palette.accent_soft};
    border: 1px solid {palette.accent_border};
    color: {palette.text_primary};
    font-weight: 600;
}}

#SidebarVersionPill {{
    background-color: {palette.bg_surface};
    border: 1px solid {palette.border_subtle};
    border-radius: 10px;
    padding: 10px 12px;
}}

#ContentArea {{
    background-color: {palette.bg_canvas};
}}

#PageTitle {{
    font-size: 24px;
    font-weight: 600;
    color: {palette.text_primary};
}}

#PageSubtitle {{
    font-size: 13px;
    color: {palette.text_secondary};
}}

#Card {{
    background-color: {palette.bg_surface};
    border: 1px solid {palette.border_subtle};
    border-radius: 16px;
}}

#SubCard {{
    background-color: {palette.bg_surface_elevated};
    border: 1px solid {palette.border_subtle};
    border-radius: 12px;
}}

#CardTitle {{
    font-size: 15px;
    font-weight: 600;
    color: {palette.text_primary};
}}

#CardDescription {{
    font-size: 13px;
    color: {palette.text_secondary};
    line-height: 1.4;
}}

#TrackPlaceholderTitle {{
    font-size: 18px;
    font-weight: 600;
    color: {palette.text_primary};
}}

#TrackPlaceholderMeta {{
    font-size: 13px;
    color: {palette.text_secondary};
}}

#StatusBadge {{
    background-color: {palette.bg_surface_elevated};
    border: 1px solid {palette.border_subtle};
    border-radius: 11px;
    padding: 4px 10px;
    font-size: 11px;
    font-weight: 600;
    color: {palette.text_secondary};
}}

#AlbumArtPlaceholder {{
    background: qlineargradient(
        x1: 0, y1: 0, x2: 1, y2: 1,
        stop: 0 #23203A,
        stop: 1 #171B25
    );
    border: 1px solid {palette.border_strong};
    border-radius: 14px;
    color: {palette.accent_hover};
    font-size: 26px;
}}

#LyricsPreviewHint {{
    font-size: 14px;
    color: {palette.text_muted};
}}

#MutedLabel {{
    font-size: 12px;
    color: {palette.text_muted};
}}

#AccentDot {{
    background-color: {palette.accent};
    border-radius: 4px;
}}

#IdleDot {{
    background-color: {palette.status_idle};
    border-radius: 4px;
}}

#Divider {{
    background-color: {palette.border_subtle};
    max-height: 1px;
    min-height: 1px;
    border: none;
}}

#ProgressTrack {{
    background-color: {palette.bg_surface_elevated};
    border-radius: 3px;
    min-height: 5px;
    max-height: 5px;
}}

#PlaybackProgress {{
    background-color: {palette.bg_surface_elevated};
    border: none;
    border-radius: 3px;
}}

#PlaybackProgress::chunk {{
    background-color: {palette.accent};
    border-radius: 3px;
}}

#DiagnosticKey {{
    font-size: 12px;
    font-weight: 500;
    color: {palette.text_muted};
    min-width: 140px;
}}

#DiagnosticValue {{
    font-size: 13px;
    font-weight: 500;
    color: {palette.text_primary};
}}

#LyricsPreviewText {{
    background-color: {palette.bg_surface_elevated};
    border: 1px solid {palette.border_subtle};
    border-radius: 10px;
    padding: 12px 14px;
    font-family: "Consolas", "Cascadia Mono", monospace;
    font-size: 12px;
    color: {palette.text_primary};
}}

#ControlButton, #PrimaryControlButton {{
    border-radius: 10px;
    padding: 7px 14px;
    font-size: 12px;
    font-weight: 600;
}}

#ControlButton {{
    background-color: {palette.bg_surface_elevated};
    border: 1px solid {palette.border_strong};
    color: {palette.text_primary};
}}

#ControlButton:hover {{
    background-color: {palette.bg_hover};
}}

#ControlButton:checked {{
    background-color: {palette.accent_soft};
    border: 1px solid {palette.accent_border};
    color: {palette.text_primary};
}}

#PrimaryControlButton {{
    background-color: {palette.accent};
    border: 1px solid {palette.accent};
    color: #FFFFFF;
}}

#PrimaryControlButton:hover {{
    background-color: {palette.accent_hover};
}}

#PrimaryControlButton:checked {{
    background-color: {palette.bg_surface_elevated};
    border: 1px solid {palette.accent_border};
    color: {palette.text_primary};
}}

#OverlayCombo {{
    background-color: {palette.bg_surface_elevated};
    border: 1px solid {palette.border_subtle};
    border-radius: 8px;
    padding: 6px 10px;
    font-size: 12px;
    color: {palette.text_primary};
}}

#StyleGalleryCard {{
    background-color: {palette.bg_surface};
    border: 1px solid {palette.border_subtle};
    border-radius: 16px;
}}

#StyleGalleryCard:hover {{
    border: 1px solid {palette.border_strong};
}}

#StyleGalleryCard[selected="true"] {{
    background-color: {palette.bg_surface_elevated};
    border: 1.5px solid {palette.accent};
}}

QScrollBar:vertical {{
    background: transparent;
    width: 8px;
    margin: 2px;
}}

QScrollBar::handle:vertical {{
    background: {palette.border_strong};
    border-radius: 4px;
    min-height: 28px;
}}

QScrollBar::handle:vertical:hover {{
    background: {palette.text_muted};
}}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
    height: 0px;
}}
"""
