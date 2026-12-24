"""Sidebar navigation component for the LYRIX main window."""

from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QButtonGroup,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from lyrix.core.constants import (
    APP_DESCRIPTION,
    APP_DISPLAY_NAME,
    APP_VERSION,
    SIDEBAR_WIDTH,
)


@dataclass(frozen=True, slots=True)
class NavigationItem:
    """Metadata describing a sidebar navigation destination."""

    key: str
    label: str
    glyph: str


NAV_ITEMS: tuple[NavigationItem, ...] = (
    NavigationItem(key="now_playing", label="Now Playing", glyph="♪"),
    NavigationItem(key="styles", label="Styles", glyph="✦"),
    NavigationItem(key="settings", label="Settings", glyph="⚙"),
)


class Sidebar(QFrame):
    """Left navigation rail providing top-level page switching."""

    page_selected = Signal(str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("Sidebar")
        self.setFixedWidth(SIDEBAR_WIDTH)
        self._buttons: dict[str, QPushButton] = {}
        self._button_group = QButtonGroup(self)
        self._button_group.setExclusive(True)
        self._build_ui()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 26, 18, 20)
        layout.setSpacing(6)

        # Brand header
        brand_block = QVBoxLayout()
        brand_block.setContentsMargins(8, 0, 8, 22)
        brand_block.setSpacing(3)

        brand_row = QHBoxLayout()
        brand_row.setSpacing(8)

        accent_dot = QFrame()
        accent_dot.setObjectName("AccentDot")
        accent_dot.setFixedSize(8, 8)
        brand_row.addWidget(accent_dot)

        brand_title = QLabel(APP_DISPLAY_NAME)
        brand_title.setObjectName("BrandTitle")
        brand_row.addWidget(brand_title)
        brand_row.addStretch()
        brand_block.addLayout(brand_row)

        brand_subtitle = QLabel(APP_DESCRIPTION)
        brand_subtitle.setObjectName("BrandSubtitle")
        brand_block.addWidget(brand_subtitle)

        layout.addLayout(brand_block)

        # Section header
        section_label = QLabel("WORKSPACE")
        section_label.setObjectName("SidebarSectionLabel")
        layout.addWidget(section_label)
        layout.addSpacing(4)

        # Navigation buttons
        for index, item in enumerate(NAV_ITEMS):
            button = QPushButton(f"  {item.glyph}   {item.label}")
            button.setObjectName("NavButton")
            button.setCheckable(True)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.setMinimumHeight(40)
            button.setProperty("nav_key", item.key)
            button.clicked.connect(
                lambda _checked=False, key=item.key: self.page_selected.emit(key)
            )
            self._button_group.addButton(button, index)
            self._buttons[item.key] = button
            layout.addWidget(button)

        layout.addStretch()

        # Subtle version footer card
        footer = QFrame()
        footer.setObjectName("SidebarVersionPill")
        footer_layout = QVBoxLayout(footer)
        footer_layout.setContentsMargins(12, 10, 12, 10)
        footer_layout.setSpacing(2)

        phase_label = QLabel("Phase 8 · Verified Build")
        phase_label.setStyleSheet("font-size: 12px; font-weight: 600;")
        footer_layout.addWidget(phase_label)

        version_label = QLabel(f"Version {APP_VERSION}")
        version_label.setObjectName("MutedLabel")
        footer_layout.addWidget(version_label)

        layout.addWidget(footer)

    def set_active_page(self, key: str) -> None:
        """Visually select the sidebar button matching ``key``."""
        button = self._buttons.get(key)
        if button is not None:
            button.setChecked(True)

    @property
    def navigation_keys(self) -> tuple[str, ...]:
        """Return ordered navigation item identifiers."""
        return tuple(self._buttons.keys())
