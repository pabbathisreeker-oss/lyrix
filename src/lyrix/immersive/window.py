"""Borderless fullscreen QML window hosting ``ImmersiveScene.qml``."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QObject, QUrl, Qt, Signal
from PySide6.QtGui import QColor, QGuiApplication, QScreen
from PySide6.QtQuick import QQuickView

from lyrix.artwork.processor import ArtworkProcessor
from lyrix.bridge.app_bridge import ImmersiveAppBridge
from lyrix.bridge.artwork_provider import ArtworkImageProvider
from lyrix.core.logging_config import get_logger

logger = get_logger(__name__)

_QML_SCENE_PATH: Path = Path(__file__).resolve().parents[1] / "qml" / "ImmersiveScene.qml"


class ImmersiveWindow(QObject):
    """Manages the borderless fullscreen desktop Immersive Mode window.

    Runs strictly as an unlocked desktop application window — never injects
    into or replaces the Windows secure lock screen.
    """

    visibility_changed = Signal(bool)

    def __init__(
        self,
        bridge: ImmersiveAppBridge,
        artwork_processor: ArtworkProcessor,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._bridge = bridge
        self._processor = artwork_processor
        self._image_provider: ArtworkImageProvider | None = None
        self._view: QQuickView | None = None
        self._monitor_index: int = 0
        self._bridge.exitRequested.connect(self.hide)

    @property
    def is_visible(self) -> bool:
        """Return True while the Immersive Mode window is visible."""
        return self._view is not None and self._view.isVisible()

    def _ensure_view(self) -> QQuickView:
        if self._view is not None:
            return self._view

        view = QQuickView()
        view.setTitle("LYRIX Immersive")
        view.setColor(QColor("#090B11"))
        view.setResizeMode(QQuickView.ResizeMode.SizeRootObjectToView)
        view.setFlags(Qt.WindowType.FramelessWindowHint)

        engine = view.engine()
        self._image_provider = ArtworkImageProvider(self._processor)
        engine.addImageProvider("artwork", self._image_provider)

        view.setInitialProperties({"bridge": self._bridge})
        view.setSource(QUrl.fromLocalFile(str(_QML_SCENE_PATH)))

        if view.status() == QQuickView.Status.Error:
            errors = "; ".join(err.toString() for err in view.errors())
            logger.error("Failed to load ImmersiveScene.qml: %s", errors)
        else:
            logger.info("Loaded ImmersiveScene.qml successfully.")

        self._view = view
        return view

    def show_on_monitor(self, monitor_index: int = 0) -> None:
        """Show Immersive Mode fullscreen borderless on the selected monitor."""
        view = self._ensure_view()
        screens: list[QScreen] = QGuiApplication.screens()
        if screens:
            idx = max(0, min(monitor_index, len(screens) - 1))
            self._monitor_index = idx
            screen = screens[idx]
            view.setScreen(screen)
            view.setGeometry(screen.geometry())

        view.showFullScreen()
        view.raise_()
        view.requestActivate()
        self.visibility_changed.emit(True)
        logger.info("Entered Immersive Mode on monitor %d.", self._monitor_index)

    def hide(self) -> None:
        """Exit Immersive Mode and hide the fullscreen window."""
        if self._view is not None and self._view.isVisible():
            self._view.hide()
            self.visibility_changed.emit(False)
            logger.info("Exited Immersive Mode.")

    def close(self) -> None:
        """Destroy the QML view and release GPU resources cleanly."""
        if self._view is not None:
            self._view.close()
            self._view.deleteLater()
            self._view = None
