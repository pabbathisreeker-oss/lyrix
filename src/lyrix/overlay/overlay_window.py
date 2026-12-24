"""Transparent, always-on-top, click-through desktop lyrics overlay window."""

from __future__ import annotations

from dataclasses import replace

from PySide6.QtCore import QPoint, QRect, Qt, Signal
from PySide6.QtGui import (
    QColor,
    QFont,
    QGuiApplication,
    QMouseEvent,
    QPainter,
    QPainterPath,
    QPen,
    QScreen,
)
from PySide6.QtWidgets import QSizeGrip, QVBoxLayout, QWidget

from lyrix.core.logging_config import get_logger
from lyrix.overlay.models import MonitorInfo, OverlayRenderData
from lyrix.overlay.win32_window import apply_win32_overlay_styles
from lyrix.parsing.models import LyricLine, LyricsDocument, LyricsSyncType
from lyrix.styles.base import AppearanceMode, StyleId
from lyrix.styles.renderers import get_style_renderer
from lyrix.sync.sync_engine import SyncState

logger = get_logger(__name__)

DEFAULT_OVERLAY_WIDTH: int = 760
DEFAULT_OVERLAY_HEIGHT: int = 190
MIN_OVERLAY_WIDTH: int = 360
MIN_OVERLAY_HEIGHT: int = 120


def list_available_monitors() -> list[MonitorInfo]:
    """Return metadata for all connected screens."""
    monitors: list[MonitorInfo] = []
    for index, screen in enumerate(QGuiApplication.screens()):
        geom = screen.availableGeometry()
        monitors.append(
            MonitorInfo(
                index=index,
                name=screen.name(),
                width=geom.width(),
                height=geom.height(),
                x=geom.x(),
                y=geom.y(),
            )
        )
    return monitors


class LyricsOverlayWindow(QWidget):
    """Lightweight transparent desktop overlay displaying synchronized lyrics.

    - Stays on top of other windows without stealing focus.
    - Passes mouse input through to underlying apps in normal playback mode.
    - Supports a temporary edit mode for dragging and resizing.
    - Supports multi-monitor placement.
    """

    visibility_changed = Signal(bool)
    edit_mode_changed = Signal(bool)
    style_changed = Signal(object)
    geometry_changed = Signal(int, int, int, int)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("LYRIX Overlay")
        self.setMinimumSize(MIN_OVERLAY_WIDTH, MIN_OVERLAY_HEIGHT)
        self.resize(DEFAULT_OVERLAY_WIDTH, DEFAULT_OVERLAY_HEIGHT)

        self._edit_mode: bool = False
        self._drag_offset: QPoint | None = None
        self._current_monitor_index: int = 0
        self._style_id: StyleId = StyleId.KARAOKE
        self._appearance_mode: AppearanceMode = AppearanceMode.DARK
        self._font_family: str = "Segoe UI"
        self._font_size_pt: int = 21
        self._text_color: str | None = None
        self._highlight_color: str | None = None
        self._secondary_text_color: str | None = None
        self._lyrics_doc: LyricsDocument = LyricsDocument(sync_type=LyricsSyncType.NONE)
        self._timed_lines: list[LyricLine] = []
        self._render_data = OverlayRenderData()

        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
            | Qt.WindowType.WindowDoesNotAcceptFocus
            | Qt.WindowType.WindowTransparentForInput
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)

        # Bottom-right resize grip visible only in edit mode
        layout = QVBoxLayout(self)
        layout.setContentsMargins(6, 6, 6, 6)
        layout.addStretch()
        self._size_grip = QSizeGrip(self)
        self._size_grip.setFixedSize(16, 16)
        self._size_grip.hide()
        layout.addWidget(
            self._size_grip,
            alignment=Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignBottom,
        )

        self.move_to_monitor(0)

    @property
    def is_edit_mode(self) -> bool:
        """Return True when temporary repositioning/resizing mode is active."""
        return self._edit_mode

    @property
    def is_click_through(self) -> bool:
        """Return True when mouse events pass through to underlying windows."""
        return not self._edit_mode

    @property
    def current_monitor_index(self) -> int:
        """Return the zero-based index of the selected monitor."""
        return self._current_monitor_index

    @property
    def render_data(self) -> OverlayRenderData:
        """Return the current overlay render view-model."""
        return self._render_data

    @property
    def active_style_id(self) -> StyleId:
        """Return the currently selected lyric visual style."""
        return self._style_id

    @property
    def appearance_mode(self) -> AppearanceMode:
        """Return the active light/dark appearance polarity."""
        return self._appearance_mode

    def set_style(self, style_id: StyleId) -> None:
        """Switch the visual style without resetting playback or sync state."""
        if self._style_id == style_id:
            return
        self._style_id = style_id
        self.update()
        self.style_changed.emit(style_id)
        logger.info("Switched overlay style to %s.", style_id.value)

    def set_appearance_mode(self, mode: AppearanceMode) -> None:
        """Switch between dark and light overlay aesthetics."""
        if self._appearance_mode == mode:
            return
        self._appearance_mode = mode
        self.update()
        logger.info("Switched overlay appearance mode to %s.", mode.value)

    def update_position_ms(self, position_ms: int) -> None:
        """Refresh timestamp-driven style animations between discrete word changes."""
        if not self.isVisible() or not self._render_data.is_playing:
            return
        self._render_data = replace(self._render_data, position_ms=position_ms)
        self.update()

    def apply_customization(
        self,
        *,
        font_family: str,
        font_size_pt: int,
        text_color: str | None,
        highlight_color: str | None,
        secondary_text_color: str | None,
        opacity: float,
    ) -> None:
        """Apply custom typography, colors, and opacity live."""
        self._font_family = font_family
        self._font_size_pt = font_size_pt
        self._text_color = text_color
        self._highlight_color = highlight_color
        self._secondary_text_color = secondary_text_color
        self.setWindowOpacity(max(0.2, min(1.0, opacity)))
        self._render_data = replace(
            self._render_data,
            font_family=font_family,
            font_size_pt=font_size_pt,
            text_color=text_color,
            highlight_color=highlight_color,
            secondary_text_color=secondary_text_color,
        )
        self.update()

    def set_lyrics_document(self, doc: LyricsDocument) -> None:
        """Store the active lyrics document and cache sorted timed lines."""
        self._lyrics_doc = doc
        timed = [ln for ln in doc.lines if ln.start_ms is not None]
        timed.sort(key=lambda ln: ln.start_ms or 0)
        self._timed_lines = timed

        if doc.sync_type == LyricsSyncType.PLAIN and doc.lines:
            self._render_data = OverlayRenderData(
                sync_mode=LyricsSyncType.PLAIN,
                plain_preview_line=doc.lines[0].text,
                font_family=self._font_family,
                font_size_pt=self._font_size_pt,
                text_color=self._text_color,
                highlight_color=self._highlight_color,
                secondary_text_color=self._secondary_text_color,
            )
            self.update()
        elif doc.sync_type == LyricsSyncType.INSTRUMENTAL:
            self._render_data = OverlayRenderData(
                sync_mode=LyricsSyncType.INSTRUMENTAL,
                font_family=self._font_family,
                font_size_pt=self._font_size_pt,
                text_color=self._text_color,
                highlight_color=self._highlight_color,
                secondary_text_color=self._secondary_text_color,
            )
            self.update()
        elif doc.sync_type == LyricsSyncType.NONE:
            self._render_data = OverlayRenderData(
                sync_mode=LyricsSyncType.NONE,
                font_family=self._font_family,
                font_size_pt=self._font_size_pt,
                text_color=self._text_color,
                highlight_color=self._highlight_color,
                secondary_text_color=self._secondary_text_color,
            )
            self.update()

    def apply_sync_state(self, state: SyncState) -> None:
        """Update displayed previous/current/next lines and active word."""
        prev_line: LyricLine | None = None
        curr_line: LyricLine | None = state.active_line
        next_line: LyricLine | None = state.next_line

        if (
            state.active_line_index is not None
            and 0 < state.active_line_index <= len(self._timed_lines)
        ):
            prev_line = self._timed_lines[state.active_line_index - 1]

        plain_line = ""
        if state.sync_mode == LyricsSyncType.PLAIN and self._lyrics_doc.lines:
            plain_line = self._lyrics_doc.lines[0].text

        self._render_data = OverlayRenderData(
            sync_mode=state.sync_mode,
            previous_line=prev_line,
            current_line=curr_line,
            next_line=next_line,
            active_word_index=state.active_word_index,
            position_ms=state.position_ms,
            plain_preview_line=plain_line,
            is_playing=state.is_playing,
            font_family=self._font_family,
            font_size_pt=self._font_size_pt,
            text_color=self._text_color,
            highlight_color=self._highlight_color,
            secondary_text_color=self._secondary_text_color,
        )
        self.update()

    def set_overlay_visible(self, visible: bool) -> None:
        """Show or hide the overlay without stealing focus."""
        if visible:
            self.show()
            apply_win32_overlay_styles(int(self.winId()), click_through=not self._edit_mode)
        else:
            self.hide()
        self.visibility_changed.emit(visible)

    def set_edit_mode(self, enabled: bool) -> None:
        """Toggle temporary edit mode for dragging and resizing the overlay."""
        if self._edit_mode == enabled:
            return
        self._edit_mode = enabled
        click_through = not enabled

        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, click_through)
        self._size_grip.setVisible(enabled)

        was_visible = self.isVisible()
        self.setWindowFlag(Qt.WindowType.WindowTransparentForInput, click_through)
        if was_visible:
            self.show()
            apply_win32_overlay_styles(int(self.winId()), click_through=click_through)

        self.update()
        self.edit_mode_changed.emit(enabled)
        if not enabled:
            self.geometry_changed.emit(
                self.x(), self.y(), self.width(), self.height()
            )
        logger.info("Overlay edit mode %s.", "enabled" if enabled else "disabled")

    def move_to_monitor(self, screen_index: int) -> bool:
        """Center the overlay near the lower third of the chosen monitor."""
        screens: list[QScreen] = QGuiApplication.screens()
        if not screens:
            return False

        clamped_index = max(0, min(screen_index, len(screens) - 1))
        screen = screens[clamped_index]
        geom = screen.availableGeometry()

        target_w = min(self.width(), max(MIN_OVERLAY_WIDTH, geom.width() - 48))
        target_h = min(self.height(), max(MIN_OVERLAY_HEIGHT, geom.height() - 48))
        if target_w != self.width() or target_h != self.height():
            self.resize(target_w, target_h)

        x = geom.x() + (geom.width() - self.width()) // 2
        y = geom.y() + geom.height() - self.height() - 64
        y = max(geom.y() + 16, y)

        self.move(x, y)
        self._current_monitor_index = clamped_index
        logger.debug("Moved overlay to monitor %d (%s).", clamped_index, screen.name())
        return True

    def mousePressEvent(self, event: QMouseEvent) -> None:
        """Begin window drag when in edit mode."""
        if self._edit_mode and event.button() == Qt.MouseButton.LeftButton:
            self._drag_offset = (
                event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            )
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        """Move the overlay smoothly while dragging in edit mode."""
        if (
            self._edit_mode
            and self._drag_offset is not None
            and event.buttons() & Qt.MouseButton.LeftButton
        ):
            self.move(event.globalPosition().toPoint() - self._drag_offset)
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        """Finish window drag and notify persistence listeners."""
        if self._edit_mode and self._drag_offset is not None:
            self._drag_offset = None
            self.geometry_changed.emit(
                self.x(), self.y(), self.width(), self.height()
            )
        else:
            self._drag_offset = None
        super().mouseReleaseEvent(event)

    def paintEvent(self, _event: object) -> None:
        """Render transparent background, edit frame (when active), and lyric lines."""
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)

        rect = self.rect().adjusted(4, 4, -4, -4)
        if self._edit_mode:
            path = QPainterPath()
            path.addRoundedRect(rect, 16, 16)
            painter.fillPath(path, QColor(14, 17, 24, 190))
            painter.setPen(QPen(QColor(124, 106, 246, 210), 1.5, Qt.PenStyle.DashLine))
            painter.drawPath(path)

            hint_font = QFont("Segoe UI", 9, QFont.Weight.DemiBold)
            painter.setFont(hint_font)
            painter.setPen(QColor(196, 184, 255, 220))
            painter.drawText(
                QRect(rect.left() + 14, rect.top() + 8, rect.width() - 28, 20),
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                "EDIT MODE · Drag to move, corner to resize",
            )

        data = self._render_data
        content_rect = rect.adjusted(20, 26 if self._edit_mode else 12, -20, -12)

        if (
            data.sync_mode == LyricsSyncType.NONE
            and data.previous_line is None
            and data.current_line is None
            and data.next_line is None
        ):
            if self._edit_mode:
                painter.setFont(QFont("Segoe UI", 18, QFont.Weight.DemiBold))
                painter.setPen(QColor(210, 215, 228, 200))
                painter.drawText(
                    content_rect,
                    Qt.AlignmentFlag.AlignCenter,
                    "LYRIX Overlay Area",
                )
            return

        renderer = get_style_renderer(self._style_id)
        renderer.render(
            painter=painter,
            rect=content_rect,
            data=data,
            appearance=self._appearance_mode,
            scale=1.0,
        )
