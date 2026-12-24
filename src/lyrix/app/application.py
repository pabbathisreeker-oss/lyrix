"""Application lifecycle management for LYRIX."""

from __future__ import annotations

import logging
import signal
import sys
from typing import Sequence

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication

from lyrix.artwork.palette import PaletteExtractor
from lyrix.artwork.processor import ArtworkProcessor
from lyrix.artwork.worker import ArtworkWorkerService
from lyrix.bridge.app_bridge import ImmersiveAppBridge
from lyrix.core.constants import APP_DISPLAY_NAME, APP_ORGANIZATION, APP_VERSION
from lyrix.core.logging_config import configure_logging, get_logger
from lyrix.database.db import DatabaseManager
from lyrix.database.lyrics_cache import LyricsCacheRepository
from lyrix.database.palette_cache import ArtworkPaletteRepository
from lyrix.database.settings_repo import SettingsRepository
from lyrix.immersive.window import ImmersiveWindow
from lyrix.lyrics.lrclib_client import LrcLibClient
from lyrix.lyrics.service import LyricsService, LyricsWorkerService
from lyrix.media.monitor import MediaMonitorService
from lyrix.media.provider import MediaProvider
from lyrix.media.windows_gsmtc import WindowsGsmtcProvider
from lyrix.overlay.overlay_window import LyricsOverlayWindow, list_available_monitors
from lyrix.platform.power import set_keep_screen_awake
from lyrix.platform.tray import SystemTrayController
from lyrix.settings.manager import SettingsManager
from lyrix.settings.models import AppSettings
from lyrix.styles.base import AppearanceMode, StyleId
from lyrix.styles.formations import FormationId
from lyrix.styles.theme import DARK_THEME, build_application_stylesheet
from lyrix.sync.controller import SyncController
from lyrix.ui.main_window import MainWindow

logger = get_logger(__name__)


class LyrixApplication:
    """Coordinates Qt initialization, window lifecycle, and graceful shutdown."""

    def __init__(
        self,
        argv: Sequence[str] | None = None,
        media_provider: MediaProvider | None = None,
        lyrics_service: LyricsService | None = None,
        db_manager: DatabaseManager | None = None,
    ) -> None:
        self._argv = list(argv) if argv is not None else sys.argv
        self._qt_app: QApplication | None = None
        self._main_window: MainWindow | None = None
        self._signal_timer: QTimer | None = None
        self._media_provider: MediaProvider = media_provider or WindowsGsmtcProvider()
        self._media_monitor: MediaMonitorService | None = None
        self._db_manager = db_manager or DatabaseManager()
        self._settings_manager = SettingsManager(
            repository=SettingsRepository(self._db_manager)
        )
        self._lyrics_service: LyricsService = lyrics_service or LyricsService(
            client=LrcLibClient(),
            cache=LyricsCacheRepository(self._db_manager),
        )
        self._lyrics_worker: LyricsWorkerService | None = None
        self._sync_controller: SyncController | None = None
        self._overlay_window: LyricsOverlayWindow | None = None
        self._artwork_processor = ArtworkProcessor()
        self._palette_extractor = PaletteExtractor(
            cache_store=ArtworkPaletteRepository(self._db_manager)
        )
        self._artwork_worker: ArtworkWorkerService | None = None
        self._immersive_bridge: ImmersiveAppBridge | None = None
        self._immersive_window: ImmersiveWindow | None = None
        self._tray_controller: SystemTrayController | None = None
        self._overlay_restore_after_immersive: bool = False
        self._last_applied_offset_ms: int | None = None
        self._shutting_down: bool = False

    def initialize(self) -> MainWindow:
        """Initialize logging, the Qt application, theme, and main window."""
        log_file = configure_logging(level=logging.INFO)
        logger.info(
            "Starting %s v%s (log file: %s)",
            APP_DISPLAY_NAME,
            APP_VERSION,
            log_file or "console-only",
        )

        existing_app = QApplication.instance()
        if isinstance(existing_app, QApplication):
            qt_app = existing_app
        else:
            qt_app = QApplication(self._argv)

        qt_app.setApplicationName(APP_DISPLAY_NAME)
        qt_app.setApplicationDisplayName(APP_DISPLAY_NAME)
        qt_app.setOrganizationName(APP_ORGANIZATION)
        qt_app.setApplicationVersion(APP_VERSION)
        qt_app.setStyleSheet(build_application_stylesheet(DARK_THEME))
        qt_app.aboutToQuit.connect(self.shutdown)

        self._qt_app = qt_app
        self._install_signal_handlers()

        window = MainWindow()
        window.closing.connect(self._on_window_closing)
        self._main_window = window

        overlay = LyricsOverlayWindow()
        self._overlay_window = overlay

        settings = self._settings_manager.load()
        monitors = list_available_monitors()

        control_bar = window.now_playing_page.overlay_control_bar
        control_bar.set_monitors(monitors, settings.monitor_index)

        settings_page = window.settings_page
        settings_page.set_monitors(monitors, settings.monitor_index)
        settings_page.load_settings(settings)

        sync_controller = SyncController(parent=qt_app)
        self._sync_controller = sync_controller

        self._apply_settings_to_components(settings)

        # Shared Immersive QML bridge & artwork worker
        bridge = ImmersiveAppBridge(parent=qt_app)
        bridge.apply_settings(settings)
        bridge.settingUpdateRequested.connect(
            lambda key, val: self._settings_manager.update(**{key: val})
        )
        self._immersive_bridge = bridge

        tray = SystemTrayController(parent=qt_app)
        tray.show_window_requested.connect(self._restore_main_window)
        tray.enter_immersive_requested.connect(self.enter_immersive)
        tray.toggle_overlay_requested.connect(
            lambda: self._settings_manager.update(
                overlay_visible=not self._settings_manager.settings.overlay_visible
            )
        )
        tray.quit_requested.connect(lambda: self.request_shutdown("tray quit"))
        self._tray_controller = tray

        artwork_worker = ArtworkWorkerService(
            processor=self._artwork_processor,
            palette_extractor=self._palette_extractor,
            parent=qt_app,
        )
        artwork_worker.artwork_ready.connect(bridge.apply_artwork_result)
        self._artwork_worker = artwork_worker

        immersive_window = ImmersiveWindow(
            bridge=bridge,
            artwork_processor=self._artwork_processor,
            parent=qt_app,
        )
        immersive_window.visibility_changed.connect(self._on_immersive_visibility_changed)
        self._immersive_window = immersive_window

        # Overlay controls <-> SettingsManager & Immersive launch
        control_bar.overlay_toggled.connect(
            lambda visible: self._settings_manager.update(overlay_visible=visible)
        )
        control_bar.edit_mode_toggled.connect(overlay.set_edit_mode)
        control_bar.monitor_selected.connect(
            lambda idx: self._settings_manager.update(monitor_index=idx)
        )
        control_bar.immersive_requested.connect(self.enter_immersive)
        overlay.visibility_changed.connect(control_bar.set_overlay_visible)
        overlay.edit_mode_changed.connect(control_bar.set_edit_mode)
        overlay.geometry_changed.connect(
            lambda x, y, w, h: self._settings_manager.update(
                overlay_x=x, overlay_y=y, overlay_width=w, overlay_height=h
            )
        )

        # SettingsPage <-> SettingsManager
        settings_page.setting_changed.connect(
            lambda key, val: self._settings_manager.update(**{key: val})
        )
        settings_page.reset_requested.connect(self._settings_manager.reset_to_defaults)
        self._settings_manager.settings_changed.connect(self._apply_settings_to_components)
        self._settings_manager.settings_changed.connect(settings_page.load_settings)

        # Styles gallery <-> SettingsManager
        window.styles_page.style_selected.connect(
            lambda sid: self._settings_manager.update(style_id=sid.value)
        )
        window.styles_page.formation_selected.connect(
            lambda fid: self._settings_manager.update(lyric_formation=fid.value)
        )
        window.styles_page.appearance_selected.connect(
            lambda mode: self._settings_manager.update(appearance_mode=mode.value)
        )

        # Sync engine <-> UI, overlay & Immersive bridge
        sync_controller.sync_state_changed.connect(window.update_sync_state)
        sync_controller.sync_state_changed.connect(overlay.apply_sync_state)
        sync_controller.sync_state_changed.connect(bridge.apply_sync_state)
        sync_controller.frame_position_changed.connect(overlay.update_position_ms)
        window.now_playing_page.lyrics_preview_panel.offset_adjusted.connect(
            sync_controller.adjust_timing_offset_ms
        )

        lyrics_worker = LyricsWorkerService(service=self._lyrics_service, parent=qt_app)
        lyrics_worker.lyrics_loading.connect(window.show_lyrics_loading)
        lyrics_worker.lyrics_loaded.connect(window.update_lyrics)
        lyrics_worker.lyrics_loaded.connect(overlay.set_lyrics_document)
        lyrics_worker.lyrics_loaded.connect(bridge.set_lyrics_document)
        lyrics_worker.lyrics_loaded.connect(sync_controller.set_lyrics)
        lyrics_worker.lyrics_error.connect(window.show_lyrics_error)
        self._lyrics_worker = lyrics_worker

        monitor = MediaMonitorService(provider=self._media_provider, parent=qt_app)
        monitor.snapshot_changed.connect(window.update_media_snapshot)
        monitor.snapshot_changed.connect(sync_controller.apply_snapshot)
        monitor.snapshot_changed.connect(bridge.apply_media_snapshot)
        monitor.artwork_changed.connect(artwork_worker.submit_artwork)
        monitor.track_changed.connect(lyrics_worker.request_lyrics)
        bridge.playPauseRequested.connect(monitor.toggle_play_pause)
        bridge.skipNextRequested.connect(monitor.skip_next)
        bridge.skipPreviousRequested.connect(monitor.skip_previous)
        tray.play_pause_requested.connect(monitor.toggle_play_pause)
        self._media_monitor = monitor
        return window

    def run(self) -> int:
        """Initialize, show the main window, and enter the Qt event loop."""
        window = self.initialize()
        window.show()
        if self._tray_controller is not None:
            self._tray_controller.start()
        if self._sync_controller is not None:
            self._sync_controller.start()
        if self._lyrics_worker is not None:
            self._lyrics_worker.start()
        if self._media_monitor is not None:
            self._media_monitor.start()
        logger.info("Main window displayed; entering Qt event loop.")

        assert self._qt_app is not None
        exit_code = self._qt_app.exec()
        logger.info("Event loop exited with code %d.", exit_code)
        return exit_code

    def request_shutdown(self, reason: str = "requested") -> None:
        """Trigger a clean, idempotent shutdown of the application."""
        if self._shutting_down:
            return
        logger.info("Shutdown %s.", reason)
        if self._main_window is not None:
            self._main_window.prepare_for_quit()
            self._main_window.close()
        if self._qt_app is not None:
            self._qt_app.quit()

    def shutdown(self) -> None:
        """Perform idempotent resource cleanup before process exit."""
        if self._shutting_down:
            return
        self._shutting_down = True

        if self._tray_controller is not None:
            self._tray_controller.stop()
            self._tray_controller = None

        set_keep_screen_awake(False)

        if self._immersive_window is not None:
            self._immersive_window.close()
            self._immersive_window = None

        if self._artwork_worker is not None:
            self._artwork_worker.stop()
            self._artwork_worker = None

        if self._overlay_window is not None:
            self._overlay_window.close()
            self._overlay_window = None

        if self._sync_controller is not None:
            self._sync_controller.stop()
            self._sync_controller = None

        if self._media_monitor is not None:
            self._media_monitor.stop()
            self._media_monitor = None

        if self._lyrics_worker is not None:
            self._lyrics_worker.stop()
            self._lyrics_worker = None

        if self._signal_timer is not None:
            self._signal_timer.stop()
            self._signal_timer = None

        logger.info("%s shut down gracefully.", APP_DISPLAY_NAME)

    def _apply_settings_to_components(self, settings: AppSettings) -> None:
        """Synchronize overlay, styles gallery, control bar, and sync engine."""
        if self._overlay_window is not None:
            overlay = self._overlay_window
            overlay.set_style(StyleId(settings.style_id))
            overlay.set_appearance_mode(AppearanceMode(settings.appearance_mode))
            overlay.apply_customization(
                font_family=settings.font_family,
                font_size_pt=settings.font_size_pt,
                text_color=settings.text_color,
                highlight_color=settings.highlight_color,
                secondary_text_color=settings.secondary_text_color,
                opacity=settings.overlay_opacity,
            )
            overlay.resize(settings.overlay_width, settings.overlay_height)
            if settings.overlay_x is not None and settings.overlay_y is not None:
                overlay.move(settings.overlay_x, settings.overlay_y)
            else:
                overlay.move_to_monitor(settings.monitor_index)
            overlay.set_overlay_visible(settings.overlay_visible)

        if self._main_window is not None:
            self._main_window.styles_page.set_active_style(StyleId(settings.style_id))
            self._main_window.styles_page.set_active_formation(
                FormationId(settings.lyric_formation)
            )
            self._main_window.now_playing_page.overlay_control_bar.set_overlay_visible(
                settings.overlay_visible
            )
            tray_available = (
                self._tray_controller is not None and self._tray_controller.is_available
            )
            self._main_window.set_minimize_to_tray(
                settings.minimize_to_tray and tray_available
            )

        if (
            self._sync_controller is not None
            and settings.timing_offset_ms != self._last_applied_offset_ms
        ):
            self._last_applied_offset_ms = settings.timing_offset_ms
            self._sync_controller.set_timing_offset_ms(settings.timing_offset_ms)

        if self._immersive_bridge is not None:
            self._immersive_bridge.apply_settings(settings)

        set_keep_screen_awake(settings.keep_screen_awake)

    def _restore_main_window(self) -> None:
        """Show and raise the main window when restored from the system tray."""
        if self._main_window is not None:
            self._main_window.showNormal()
            self._main_window.raise_()
            self._main_window.activateWindow()

    def enter_immersive(self) -> None:
        """Enter Immersive Mode, hiding the desktop overlay cleanly while active."""
        if self._immersive_window is None:
            return
        try:
            if self._overlay_window is not None and self._overlay_window.isVisible():
                self._overlay_restore_after_immersive = True
                self._overlay_window.set_overlay_visible(False)
            else:
                self._overlay_restore_after_immersive = self._settings_manager.settings.overlay_visible
            self._immersive_window.show_on_monitor(self._settings_manager.settings.monitor_index)
        except Exception:
            logger.exception("Failed to enter Immersive Mode.")

    def exit_immersive(self) -> None:
        """Exit Immersive Mode and restore the desktop overlay if it was enabled."""
        if self._immersive_window is not None:
            self._immersive_window.hide()

    def _on_immersive_visibility_changed(self, visible: bool) -> None:
        """Restore the click-through overlay when Immersive Mode closes."""
        if not visible and self._overlay_window is not None:
            should_restore = (
                self._overlay_restore_after_immersive
                or self._settings_manager.settings.overlay_visible
            )
            self._overlay_restore_after_immersive = False
            if should_restore:
                self._overlay_window.set_overlay_visible(True)

    def _on_window_closing(self) -> None:
        """Handle main window close signal."""
        logger.debug("Received window closing signal.")

    def _install_signal_handlers(self) -> None:
        """Allow POSIX/Windows termination signals to close Qt gracefully."""

        def _handle_signal(signum: int, _frame: object) -> None:
            logger.info("Received OS signal %s.", signum)
            self.request_shutdown(reason=f"signal {signum}")

        for sig_name in ("SIGINT", "SIGTERM"):
            sig = getattr(signal, sig_name, None)
            if sig is not None:
                try:
                    signal.signal(sig, _handle_signal)
                except ValueError:
                    # signal.signal can only be called from the main thread.
                    logger.debug("Skipping signal handler registration for %s.", sig_name)

        # Keep Python's interpreter responsive to Ctrl+C while Qt loops.
        timer = QTimer(self._qt_app)
        timer.setInterval(250)
        timer.timeout.connect(lambda: None)
        timer.start()
        self._signal_timer = timer

    @property
    def main_window(self) -> MainWindow | None:
        """Return the active main window instance, if initialized."""
        return self._main_window

    @property
    def overlay_window(self) -> LyricsOverlayWindow | None:
        """Return the active desktop overlay window, if initialized."""
        return self._overlay_window


def run(argv: Sequence[str] | None = None) -> int:
    """Convenience entry point used by ``main.py``."""
    return LyrixApplication(argv=argv).run()
