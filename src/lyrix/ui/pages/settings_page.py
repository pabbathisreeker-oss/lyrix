"""Professional Settings page for customizing LYRIX and persisting preferences."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QFont
from PySide6.QtWidgets import (
    QCheckBox,
    QColorDialog,
    QComboBox,
    QFontComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSlider,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from lyrix.overlay.models import MonitorInfo
from lyrix.settings.models import (
    AppSettings,
    MAX_FONT_SIZE_PT,
    MAX_OVERLAY_HEIGHT,
    MAX_OVERLAY_WIDTH,
    MAX_TIMING_OFFSET_MS,
    MIN_FONT_SIZE_PT,
    MIN_OVERLAY_HEIGHT,
    MIN_OVERLAY_WIDTH,
    MIN_TIMING_OFFSET_MS,
)


class _ColorPickerButton(QPushButton):
    """Button displaying a live color swatch and opening ``QColorDialog``."""

    color_changed = Signal(str)

    def __init__(self, initial_hex: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._hex = initial_hex.upper()
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMinimumWidth(116)
        self.setFixedHeight(32)
        self.clicked.connect(self._open_dialog)
        self.set_color(self._hex)

    @property
    def color_hex(self) -> str:
        """Return the selected hex color string."""
        return self._hex

    def set_color(self, hex_color: str) -> None:
        """Update displayed swatch color without emitting a change signal."""
        color = QColor(hex_color)
        if not color.isValid():
            return
        self._hex = color.name().upper()
        # Pick contrasting label ink for readability.
        lum = 0.299 * color.red() + 0.587 * color.green() + 0.114 * color.blue()
        text_ink = "#0C0E13" if lum > 150 else "#FFFFFF"
        self.setText(self._hex)
        self.setStyleSheet(
            f"background-color: {self._hex}; color: {text_ink}; "
            f"border: 1px solid #31384C; border-radius: 8px; "
            f"font-weight: 600; font-size: 12px; padding: 4px 10px;"
        )

    def _open_dialog(self) -> None:
        chosen = QColorDialog.getColor(QColor(self._hex), self, "Select Color")
        if chosen.isValid():
            self.set_color(chosen.name())
            self.color_changed.emit(self._hex)


class SettingsPage(QWidget):
    """Scrollable settings interface with automatic persistence signals."""

    setting_changed = Signal(str, object)
    reset_requested = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._syncing = False
        self._build_ui()

    def _build_ui(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setObjectName("ContentArea")
        scroll.viewport().setObjectName("ContentArea")
        scroll.viewport().setAutoFillBackground(True)
        outer.addWidget(scroll)

        body = QWidget()
        body.setObjectName("ContentArea")
        body.setAutoFillBackground(True)
        layout = QVBoxLayout(body)
        layout.setContentsMargins(36, 28, 36, 28)
        layout.setSpacing(18)

        # Header + Reset button
        header_row = QHBoxLayout()
        title_col = QVBoxLayout()
        title_col.setSpacing(4)

        title = QLabel("Settings")
        title.setObjectName("PageTitle")
        title_col.addWidget(title)

        subtitle = QLabel(
            "Customize typography, colors, overlay geometry, and behavior. Changes save automatically."
        )
        subtitle.setObjectName("PageSubtitle")
        title_col.addWidget(subtitle)
        header_row.addLayout(title_col, stretch=1)

        self.reset_button = QPushButton("Reset Settings")
        self.reset_button.setObjectName("ControlButton")
        self.reset_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.reset_button.clicked.connect(self.reset_requested.emit)
        header_row.addWidget(self.reset_button)
        layout.addLayout(header_row)

        # --- Card 1: Typography & Colors ---
        typo_card, typo_layout = self._make_card("Typography & Colors")

        self.font_combo = QFontComboBox()
        self.font_combo.setObjectName("OverlayCombo")
        self.font_combo.setMinimumWidth(210)
        self.font_combo.currentFontChanged.connect(
            lambda f: self._emit("font_family", f.family())
        )
        self._add_row(typo_layout, "Font Family", "Typeface used across overlay styles.", self.font_combo)

        size_wrap, self.font_size_slider, self._font_size_label = self._make_slider(
            MIN_FONT_SIZE_PT, MAX_FONT_SIZE_PT, 21, lambda v: f"{v} pt"
        )
        self.font_size_slider.valueChanged.connect(
            lambda v: self._on_slider("font_size_pt", v, self._font_size_label, f"{v} pt")
        )
        self._add_row(typo_layout, "Font Size", "Base lyric text size on the overlay.", size_wrap)

        self.text_color_btn = _ColorPickerButton("#F6F8FC")
        self.text_color_btn.color_changed.connect(
            lambda c: self._emit("text_color", c)
        )
        self._add_row(typo_layout, "Text Color", "Primary color for sung/current lyrics.", self.text_color_btn)

        self.highlight_color_btn = _ColorPickerButton("#9C8CFF")
        self.highlight_color_btn.color_changed.connect(
            lambda c: self._emit("highlight_color", c)
        )
        self._add_row(
            typo_layout,
            "Highlight Color",
            "Accent color for active word highlighting.",
            self.highlight_color_btn,
        )

        self.secondary_color_btn = _ColorPickerButton("#BAC2D4")
        self.secondary_color_btn.color_changed.connect(
            lambda c: self._emit("secondary_text_color", c)
        )
        self._add_row(
            typo_layout,
            "Secondary Text Color",
            "Color used for previous, next, and upcoming words.",
            self.secondary_color_btn,
        )
        layout.addWidget(typo_card)

        # --- Card 2: Overlay Geometry & Display ---
        geo_card, geo_layout = self._make_card("Overlay Geometry & Display")

        opacity_wrap, self.opacity_slider, self._opacity_label = self._make_slider(
            20, 100, 100, lambda v: f"{v}%"
        )
        self.opacity_slider.valueChanged.connect(
            lambda v: self._on_slider(
                "overlay_opacity", round(v / 100.0, 2), self._opacity_label, f"{v}%"
            )
        )
        self._add_row(geo_layout, "Overlay Opacity", "Overall translucency of the lyrics overlay.", opacity_wrap)

        self.monitor_combo = QComboBox()
        self.monitor_combo.setObjectName("OverlayCombo")
        self.monitor_combo.setMinimumWidth(220)
        self.monitor_combo.currentIndexChanged.connect(self._on_monitor_changed)
        self._add_row(geo_layout, "Monitor", "Display where the overlay is placed.", self.monitor_combo)

        pos_widget = QWidget()
        pos_layout = QHBoxLayout(pos_widget)
        pos_layout.setContentsMargins(0, 0, 0, 0)
        pos_layout.setSpacing(8)
        self.pos_x_spin = self._make_spinbox(-10000, 10000, 0, "X: ")
        self.pos_y_spin = self._make_spinbox(-10000, 10000, 0, "Y: ")
        self.pos_x_spin.valueChanged.connect(lambda v: self._emit("overlay_x", v))
        self.pos_y_spin.valueChanged.connect(lambda v: self._emit("overlay_y", v))
        pos_layout.addWidget(self.pos_x_spin)
        pos_layout.addWidget(self.pos_y_spin)
        self._add_row(geo_layout, "Overlay Position", "Screen coordinates in pixels.", pos_widget)

        size_box_widget = QWidget()
        size_box_layout = QHBoxLayout(size_box_widget)
        size_box_layout.setContentsMargins(0, 0, 0, 0)
        size_box_layout.setSpacing(8)
        self.width_spin = self._make_spinbox(MIN_OVERLAY_WIDTH, MAX_OVERLAY_WIDTH, 760, "W: ")
        self.height_spin = self._make_spinbox(MIN_OVERLAY_HEIGHT, MAX_OVERLAY_HEIGHT, 190, "H: ")
        self.width_spin.valueChanged.connect(lambda v: self._emit("overlay_width", v))
        self.height_spin.valueChanged.connect(lambda v: self._emit("overlay_height", v))
        size_box_layout.addWidget(self.width_spin)
        size_box_layout.addWidget(self.height_spin)
        self._add_row(geo_layout, "Overlay Size", "Width and height of the lyrics area.", size_box_widget)
        layout.addWidget(geo_card)

        # --- Card 3: Behavior & Timing ---
        beh_card, beh_layout = self._make_card("Behavior & Sync")

        self.show_lyrics_toggle = QCheckBox("Visible")
        self.show_lyrics_toggle.setCursor(Qt.CursorShape.PointingHandCursor)
        self.show_lyrics_toggle.toggled.connect(
            lambda checked: self._emit("overlay_visible", checked)
        )
        self._add_row(
            beh_layout,
            "Show / Hide Lyrics",
            "Control whether the desktop overlay is shown.",
            self.show_lyrics_toggle,
        )

        self.startup_toggle = QCheckBox("Launch on login")
        self.startup_toggle.setCursor(Qt.CursorShape.PointingHandCursor)
        self.startup_toggle.toggled.connect(
            lambda checked: self._emit("start_with_windows", checked)
        )
        self._add_row(
            beh_layout,
            "Start with Windows",
            "Register LYRIX to launch automatically when you sign in.",
            self.startup_toggle,
        )

        self.keep_awake_toggle = QCheckBox("Keep awake")
        self.keep_awake_toggle.setCursor(Qt.CursorShape.PointingHandCursor)
        self.keep_awake_toggle.toggled.connect(
            lambda checked: self._emit("keep_screen_awake", checked)
        )
        self._add_row(
            beh_layout,
            "Keep Screen Awake",
            "Prevent Windows display sleep while LYRIX is open.",
            self.keep_awake_toggle,
        )

        self.tray_toggle = QCheckBox("Minimize to tray")
        self.tray_toggle.setCursor(Qt.CursorShape.PointingHandCursor)
        self.tray_toggle.toggled.connect(
            lambda checked: self._emit("minimize_to_tray", checked)
        )
        self._add_row(
            beh_layout,
            "System Tray Behavior",
            "Hide window to the Windows System Tray when closing.",
            self.tray_toggle,
        )

        offset_wrap, self.offset_slider, self._offset_label = self._make_slider(
            MIN_TIMING_OFFSET_MS, MAX_TIMING_OFFSET_MS, 0, lambda v: f"{'+' if v > 0 else ''}{v} ms"
        )
        self.offset_slider.setSingleStep(50)
        self.offset_slider.valueChanged.connect(
            lambda v: self._on_slider(
                "timing_offset_ms",
                v,
                self._offset_label,
                f"{'+' if v > 0 else ''}{v} ms",
            )
        )
        self._add_row(
            beh_layout,
            "Timing Offset",
            "Shift lyric synchronization earlier (+) or later (−).",
            offset_wrap,
        )
        layout.addWidget(beh_card)
        layout.addStretch()

        scroll.setWidget(body)

    def set_monitors(self, monitors: list[MonitorInfo], current_index: int = 0) -> None:
        """Populate the monitor dropdown without emitting change signals."""
        self._syncing = True
        try:
            self.monitor_combo.clear()
            for info in monitors:
                self.monitor_combo.addItem(info.display_label, info.index)
            if 0 <= current_index < self.monitor_combo.count():
                self.monitor_combo.setCurrentIndex(current_index)
        finally:
            self._syncing = False

    def load_settings(self, settings: AppSettings) -> None:
        """Populate every control from an ``AppSettings`` snapshot."""
        self._syncing = True
        try:
            self.font_combo.setCurrentFont(QFont(settings.font_family))
            self.font_size_slider.setValue(settings.font_size_pt)
            self._font_size_label.setText(f"{settings.font_size_pt} pt")

            self.text_color_btn.set_color(settings.text_color)
            self.highlight_color_btn.set_color(settings.highlight_color)
            self.secondary_color_btn.set_color(settings.secondary_text_color)

            opacity_pct = int(round(settings.overlay_opacity * 100))
            self.opacity_slider.setValue(opacity_pct)
            self._opacity_label.setText(f"{opacity_pct}%")

            if 0 <= settings.monitor_index < self.monitor_combo.count():
                self.monitor_combo.setCurrentIndex(settings.monitor_index)

            if settings.overlay_x is not None:
                self.pos_x_spin.setValue(settings.overlay_x)
            if settings.overlay_y is not None:
                self.pos_y_spin.setValue(settings.overlay_y)

            self.width_spin.setValue(settings.overlay_width)
            self.height_spin.setValue(settings.overlay_height)
            self.show_lyrics_toggle.setChecked(settings.overlay_visible)
            self.startup_toggle.setChecked(settings.start_with_windows)
            self.keep_awake_toggle.setChecked(settings.keep_screen_awake)
            self.tray_toggle.setChecked(settings.minimize_to_tray)

            self.offset_slider.setValue(settings.timing_offset_ms)
            sign = "+" if settings.timing_offset_ms > 0 else ""
            self._offset_label.setText(f"{sign}{settings.timing_offset_ms} ms")
        finally:
            self._syncing = False

    def _emit(self, key: str, value: object) -> None:
        if not self._syncing:
            self.setting_changed.emit(key, value)

    def _on_slider(self, key: str, value: object, label: QLabel, text: str) -> None:
        label.setText(text)
        self._emit(key, value)

    def _on_monitor_changed(self, index: int) -> None:
        if not self._syncing and index >= 0:
            data = self.monitor_combo.itemData(index)
            if isinstance(data, int):
                self._emit("monitor_index", data)

    @staticmethod
    def _make_card(title_text: str) -> tuple[QFrame, QVBoxLayout]:
        card = QFrame()
        card.setObjectName("Card")
        card.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        layout = QVBoxLayout(card)
        layout.setContentsMargins(22, 18, 22, 14)
        layout.setSpacing(6)

        heading = QLabel(title_text)
        heading.setObjectName("CardTitle")
        layout.addWidget(heading)
        layout.addSpacing(4)
        return card, layout

    @staticmethod
    def _add_row(
        layout: QVBoxLayout,
        title: str,
        description: str,
        control: QWidget,
    ) -> None:
        row = QHBoxLayout()
        row.setContentsMargins(0, 6, 0, 6)
        row.setSpacing(16)

        text_col = QVBoxLayout()
        text_col.setSpacing(2)
        name_lbl = QLabel(title)
        name_lbl.setStyleSheet("font-size: 13px; font-weight: 600;")
        text_col.addWidget(name_lbl)
        desc_lbl = QLabel(description)
        desc_lbl.setObjectName("MutedLabel")
        desc_lbl.setWordWrap(True)
        text_col.addWidget(desc_lbl)

        row.addLayout(text_col, stretch=1)
        row.addWidget(control, alignment=Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        layout.addLayout(row)

    @staticmethod
    def _make_slider(
        minimum: int,
        maximum: int,
        value: int,
        formatter: object,
    ) -> tuple[QWidget, QSlider, QLabel]:
        wrap = QWidget()
        h = QHBoxLayout(wrap)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(10)

        slider = QSlider(Qt.Orientation.Horizontal)
        slider.setRange(minimum, maximum)
        slider.setValue(value)
        slider.setFixedWidth(180)
        h.addWidget(slider)

        label = QLabel(formatter(value))
        label.setObjectName("MutedLabel")
        label.setFixedWidth(64)
        label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        h.addWidget(label)
        return wrap, slider, label

    @staticmethod
    def _make_spinbox(minimum: int, maximum: int, value: int, prefix: str) -> QSpinBox:
        spin = QSpinBox()
        spin.setObjectName("OverlayCombo")
        spin.setRange(minimum, maximum)
        spin.setValue(value)
        spin.setPrefix(prefix)
        spin.setFixedWidth(104)
        return spin
