"""Main application window for LYRIX."""

from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtGui import QCloseEvent
from PySide6.QtWidgets import (
    QHBoxLayout,
    QMainWindow,
    QStackedWidget,
    QWidget,
)

from lyrix.core.constants import (
    APP_DISPLAY_NAME,
    DEFAULT_WINDOW_HEIGHT,
    DEFAULT_WINDOW_WIDTH,
    MIN_WINDOW_HEIGHT,
    MIN_WINDOW_WIDTH,
)
from lyrix.core.logging_config import get_logger
from lyrix.core.models import MediaSnapshot, MediaTrack
from lyrix.parsing.models import LyricsDocument
from lyrix.sync.sync_engine import SyncState
from lyrix.ui.pages.now_playing_page import NowPlayingPage
from lyrix.ui.pages.settings_page import SettingsPage
from lyrix.ui.pages.styles_page import StylesPage
from lyrix.ui.sidebar import Sidebar

logger = get_logger(__name__)


class MainWindow(QMainWindow):
    """Top-level desktop window hosting the sidebar and central content stack."""

    closing = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(APP_DISPLAY_NAME)
        self.resize(DEFAULT_WINDOW_WIDTH, DEFAULT_WINDOW_HEIGHT)
        self.setMinimumSize(MIN_WINDOW_WIDTH, MIN_WINDOW_HEIGHT)

        self._pages: dict[str, QWidget] = {}
        self._current_key: str | None = None
        self._minimize_to_tray: bool = False
        self._force_quit: bool = False

        self._build_ui()
        self.navigate_to("now_playing")

    def _build_ui(self) -> None:
        root = QWidget(self)
        root.setObjectName("MainWindowRoot")
        self.setCentralWidget(root)

        root_layout = QHBoxLayout(root)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        self.sidebar = Sidebar(root)
        self.sidebar.page_selected.connect(self.navigate_to)
        root_layout.addWidget(self.sidebar)

        self.content_stack = QStackedWidget(root)
        self.content_stack.setObjectName("ContentArea")
        self.content_stack.setAutoFillBackground(True)

        self.now_playing_page = NowPlayingPage(self.content_stack)
        self.styles_page = StylesPage(self.content_stack)
        self.settings_page = SettingsPage(self.content_stack)

        self._register_page("now_playing", self.now_playing_page)
        self._register_page("styles", self.styles_page)
        self._register_page("settings", self.settings_page)

        root_layout.addWidget(self.content_stack, stretch=1)

    def _register_page(self, key: str, widget: QWidget) -> None:
        """Register a page widget with the central stack."""
        self._pages[key] = widget
        self.content_stack.addWidget(widget)

    def navigate_to(self, key: str, animate: bool = False) -> None:
        """Switch the central content area to the page identified by ``key``."""
        _ = animate
        target = self._pages.get(key)
        if target is None:
            logger.warning("Attempted to navigate to unknown page key: %s", key)
            return

        if key == self._current_key:
            return

        self._current_key = key
        self.sidebar.set_active_page(key)
        self.content_stack.setCurrentWidget(target)
        target.repaint()
        self.content_stack.repaint()
        logger.debug("Navigated to page: %s", key)

    @property
    def current_page_key(self) -> str | None:
        """Return the active navigation page identifier."""
        return self._current_key

    def update_media_snapshot(self, snapshot: MediaSnapshot) -> None:
        """Update media-aware UI views with a fresh snapshot."""
        self.now_playing_page.update_media_snapshot(snapshot)

    def show_lyrics_loading(self, track: MediaTrack) -> None:
        """Show loading state in the lyrics preview panel."""
        self.now_playing_page.show_lyrics_loading(track)

    def show_lyrics_error(self, message: str) -> None:
        """Show retrieval error in the lyrics preview panel."""
        self.now_playing_page.show_lyrics_error(message)

    def update_lyrics(self, doc: LyricsDocument) -> None:
        """Display parsed lyrics in the lyrics preview panel."""
        self.now_playing_page.update_lyrics(doc)

    def update_sync_state(self, state: SyncState) -> None:
        """Apply live synchronization highlight updates."""
        self.now_playing_page.update_sync_state(state)

    def set_minimize_to_tray(self, enabled: bool) -> None:
        """Control whether clicking close hides the window to the system tray."""
        self._minimize_to_tray = bool(enabled)

    def prepare_for_quit(self) -> None:
        """Allow the next close event to terminate rather than hide to tray."""
        self._force_quit = True

    def closeEvent(self, event: QCloseEvent) -> None:
        """Hide to tray when enabled, otherwise emit closing signal."""
        if self._minimize_to_tray and not self._force_quit:
            event.ignore()
            self.hide()
            logger.info("Main window minimized to system tray.")
            return
        logger.info("Main window closing.")
        self.closing.emit()
        super().closeEvent(event)
