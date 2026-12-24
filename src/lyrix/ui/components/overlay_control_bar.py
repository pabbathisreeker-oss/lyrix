"""Compact control bar for toggling and positioning the desktop lyrics overlay."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QWidget,
)

from lyrix.overlay.models import MonitorInfo


class OverlayControlBar(QFrame):
    """Provides Show/Hide, Edit Mode, and Monitor selection controls."""

    overlay_toggled = Signal(bool)
    edit_mode_toggled = Signal(bool)
    monitor_selected = Signal(int)
    immersive_requested = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("Card")
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self._build_ui()

    def _build_ui(self) -> None:
        layout = QHBoxLayout(self)
        layout.setContentsMargins(24, 14, 24, 14)
        layout.setSpacing(12)

        title = QLabel("Desktop Overlay")
        title.setObjectName("CardTitle")
        layout.addWidget(title)
        layout.addStretch()

        monitor_label = QLabel("Monitor")
        monitor_label.setObjectName("MutedLabel")
        layout.addWidget(monitor_label)

        self._monitor_combo = QComboBox()
        self._monitor_combo.setObjectName("OverlayCombo")
        self._monitor_combo.setMinimumWidth(200)
        self._monitor_combo.currentIndexChanged.connect(self._on_monitor_changed)
        layout.addWidget(self._monitor_combo)

        self._edit_button = QPushButton("Edit Position")
        self._edit_button.setObjectName("ControlButton")
        self._edit_button.setCheckable(True)
        self._edit_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self._edit_button.toggled.connect(self.edit_mode_toggled.emit)
        layout.addWidget(self._edit_button)

        self._toggle_button = QPushButton("Show Overlay")
        self._toggle_button.setObjectName("ControlButton")
        self._toggle_button.setCheckable(True)
        self._toggle_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self._toggle_button.toggled.connect(self._on_visibility_toggled)
        layout.addWidget(self._toggle_button)

        self._immersive_button = QPushButton("Immersive")
        self._immersive_button.setObjectName("PrimaryControlButton")
        self._immersive_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self._immersive_button.clicked.connect(self.immersive_requested.emit)
        layout.addWidget(self._immersive_button)

    def set_monitors(self, monitors: list[MonitorInfo], current_index: int = 0) -> None:
        """Populate the monitor dropdown from detected displays."""
        self._monitor_combo.blockSignals(True)
        self._monitor_combo.clear()
        for info in monitors:
            self._monitor_combo.addItem(info.display_label, info.index)
        if 0 <= current_index < self._monitor_combo.count():
            self._monitor_combo.setCurrentIndex(current_index)
        self._monitor_combo.blockSignals(False)

    def set_overlay_visible(self, visible: bool) -> None:
        """Sync button label/checked state with overlay visibility."""
        self._toggle_button.blockSignals(True)
        self._toggle_button.setChecked(visible)
        self._toggle_button.setText("Hide Overlay" if visible else "Show Overlay")
        self._toggle_button.blockSignals(False)

    def set_edit_mode(self, enabled: bool) -> None:
        """Sync edit-mode toggle button state."""
        self._edit_button.blockSignals(True)
        self._edit_button.setChecked(enabled)
        self._edit_button.setText("Done Editing" if enabled else "Edit Position")
        self._edit_button.blockSignals(False)

    def _on_visibility_toggled(self, checked: bool) -> None:
        self._toggle_button.setText("Hide Overlay" if checked else "Show Overlay")
        self.overlay_toggled.emit(checked)

    def _on_monitor_changed(self, index: int) -> None:
        if index >= 0:
            data = self._monitor_combo.itemData(index)
            if isinstance(data, int):
                self.monitor_selected.emit(data)
