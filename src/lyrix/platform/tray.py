"""Windows System Tray integration for LYRIX."""

from __future__ import annotations

from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtGui import QAction, QColor, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import QMenu, QSystemTrayIcon

from lyrix.core.constants import APP_DISPLAY_NAME
from lyrix.core.logging_config import get_logger

logger = get_logger(__name__)


def build_default_tray_icon() -> QIcon:
    """Render a crisp 32×32 LYRIX tray icon without external binary assets."""
    pixmap = QPixmap(32, 32)
    pixmap.fill(Qt.GlobalColor.transparent)

    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.setBrush(QColor("#7C6AF6"))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.drawRoundedRect(2, 2, 28, 28, 8, 8)

    painter.setPen(QColor("#FFFFFF"))
    font = painter.font()
    font.setFamily("Segoe UI")
    font.setPixelSize(18)
    font.setBold(True)
    painter.setFont(font)
    painter.drawText(pixmap.rect(), Qt.AlignmentFlag.AlignCenter, "♪")
    painter.end()
    return QIcon(pixmap)


class SystemTrayController(QObject):
    """Manages the Windows ``QSystemTrayIcon`` and quick-action menu."""

    show_window_requested = Signal()
    enter_immersive_requested = Signal()
    toggle_overlay_requested = Signal()
    play_pause_requested = Signal()
    quit_requested = Signal()

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._tray: QSystemTrayIcon | None = None

    @property
    def is_available(self) -> bool:
        """Return True when the OS supports a system tray icon."""
        return QSystemTrayIcon.isSystemTrayAvailable()

    @property
    def is_visible(self) -> bool:
        """Return True while the tray icon is displayed."""
        return self._tray is not None and self._tray.isVisible()

    def start(self) -> bool:
        """Create and show the system tray icon when supported."""
        if not self.is_available:
            logger.debug("System tray not available in current session.")
            return False

        if self._tray is not None:
            self._tray.show()
            return True

        tray = QSystemTrayIcon(build_default_tray_icon(), self)
        tray.setToolTip(APP_DISPLAY_NAME)

        menu = QMenu()
        show_action = QAction("Open LYRIX", menu)
        show_action.triggered.connect(self.show_window_requested.emit)
        menu.addAction(show_action)

        immersive_action = QAction("Enter Immersive Mode", menu)
        immersive_action.triggered.connect(self.enter_immersive_requested.emit)
        menu.addAction(immersive_action)

        overlay_action = QAction("Toggle Desktop Overlay", menu)
        overlay_action.triggered.connect(self.toggle_overlay_requested.emit)
        menu.addAction(overlay_action)

        menu.addSeparator()

        play_action = QAction("Play / Pause", menu)
        play_action.triggered.connect(self.play_pause_requested.emit)
        menu.addAction(play_action)

        menu.addSeparator()

        quit_action = QAction("Quit LYRIX", menu)
        quit_action.triggered.connect(self.quit_requested.emit)
        menu.addAction(quit_action)

        tray.setContextMenu(menu)
        tray.activated.connect(self._on_activated)
        tray.show()
        self._tray = tray
        logger.info("Windows system tray icon initialized.")
        return True

    def stop(self) -> None:
        """Hide and clean up the system tray icon."""
        if self._tray is not None:
            self._tray.hide()
            self._tray.deleteLater()
            self._tray = None

    def _on_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason in (
            QSystemTrayIcon.ActivationReason.DoubleClick,
            QSystemTrayIcon.ActivationReason.Trigger,
        ):
            self.show_window_requested.emit()
