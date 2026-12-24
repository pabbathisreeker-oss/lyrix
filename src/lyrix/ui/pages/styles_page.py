"""Interactive Style Preview Gallery page for selecting overlay lyric styles."""

from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRect, Qt, Signal
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QButtonGroup,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from lyrix.overlay.models import OverlayRenderData
from lyrix.parsing.models import LyricLine, LyricsSyncType, LyricWord
from lyrix.styles.base import AppearanceMode, StyleId, StyleMetadata
from lyrix.styles.formations import (
    FormationId,
    FormationMetadata,
    list_formation_metadata,
)
from lyrix.styles.renderers import get_style_renderer, list_style_metadata

_SAMPLE_PREVIEW_DATA = OverlayRenderData(
    sync_mode=LyricsSyncType.WORD_SYNCED,
    previous_line=LyricLine(text="Midnight echoes fade away", start_ms=1000, end_ms=2800),
    current_line=LyricLine(
        text="Every word lights up in time",
        start_ms=3000,
        end_ms=6500,
        words=(
            LyricWord("Every ", 3000, 3600),
            LyricWord("word ", 3600, 4200),
            LyricWord("lights ", 4200, 5000),
            LyricWord("up ", 5000, 5500),
            LyricWord("in ", 5500, 5900),
            LyricWord("time", 5900, 6500),
        ),
    ),
    next_line=LyricLine(text="Across the quiet screen", start_ms=7000, end_ms=9500),
    active_word_index=2,
    position_ms=4650,
    is_playing=True,
)


class StylePreviewCanvas(QWidget):
    """Lightweight live-painted preview canvas for a single lyric style."""

    def __init__(
        self,
        style_id: StyleId,
        appearance: AppearanceMode = AppearanceMode.DARK,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._style_id = style_id
        self._appearance = appearance
        self.setMinimumHeight(96)
        self.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed
        )

    def set_appearance(self, appearance: AppearanceMode) -> None:
        """Update dark/light preview backdrop and re-render."""
        self._appearance = appearance
        self.update()

    def paintEvent(self, _event: object) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)

        rect = self.rect()
        path = QPainterPath()
        path.addRoundedRect(rect.adjusted(0, 0, -1, -1), 10, 10)
        bg = (
            QColor(232, 236, 244)
            if self._appearance == AppearanceMode.LIGHT
            else QColor(12, 14, 20)
        )
        painter.fillPath(path, bg)

        renderer = get_style_renderer(self._style_id)
        renderer.render(
            painter=painter,
            rect=rect.adjusted(10, 8, -10, -8),
            data=_SAMPLE_PREVIEW_DATA,
            appearance=self._appearance,
            scale=0.66,
        )


class StyleCard(QFrame):
    """Selectable gallery card containing a live style preview and metadata."""

    clicked = Signal(object)

    def __init__(
        self,
        metadata: StyleMetadata,
        appearance: AppearanceMode,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._metadata = metadata
        self._selected = False
        self.setObjectName("StyleGalleryCard")
        self.setProperty("selected", False)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed
        )
        self._build_ui(appearance)

    def _build_ui(self, appearance: AppearanceMode) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(10)

        self.preview_canvas = StylePreviewCanvas(
            self._metadata.style_id, appearance=appearance, parent=self
        )
        layout.addWidget(self.preview_canvas)

        header = QHBoxLayout()
        title = QLabel(self._metadata.name)
        title.setObjectName("CardTitle")
        header.addWidget(title)
        header.addStretch()

        self._active_badge = QLabel("Active")
        self._active_badge.setObjectName("StatusBadge")
        self._active_badge.setVisible(False)
        header.addWidget(self._active_badge)
        layout.addLayout(header)

        desc = QLabel(self._metadata.description)
        desc.setObjectName("CardDescription")
        desc.setWordWrap(True)
        layout.addWidget(desc)

    def set_selected(self, selected: bool) -> None:
        """Update visual selection ring and active badge."""
        self._selected = selected
        self._active_badge.setVisible(selected)
        self.setProperty("selected", selected)
        self.style().unpolish(self)
        self.style().polish(self)
        self.update()

    def set_appearance(self, appearance: AppearanceMode) -> None:
        """Update the preview canvas polarity."""
        self.preview_canvas.set_appearance(appearance)

    def mousePressEvent(self, event: object) -> None:
        self.clicked.emit(self._metadata.style_id)
        super().mousePressEvent(event)


class FormationPreviewCanvas(QWidget):
    """Lightweight QPainter preview rendering the geometry of a lyric formation."""

    def __init__(
        self,
        formation_id: FormationId,
        appearance: AppearanceMode = AppearanceMode.DARK,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._formation_id = formation_id
        self._appearance = appearance
        self.setMinimumHeight(88)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    def set_appearance(self, appearance: AppearanceMode) -> None:
        self._appearance = appearance
        self.update()

    def paintEvent(self, _event: object) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = self.rect()

        path = QPainterPath()
        path.addRoundedRect(rect.adjusted(0, 0, -1, -1), 10, 10)
        is_light = self._appearance == AppearanceMode.LIGHT
        bg = QColor(232, 236, 244) if is_light else QColor(12, 14, 20)
        painter.fillPath(path, bg)

        ink = QColor(24, 28, 38) if is_light else QColor(245, 247, 252)
        muted = QColor(90, 100, 120, 170) if is_light else QColor(190, 198, 220, 150)
        accent = QColor(124, 106, 246)
        line_pen = QPen(QColor(124, 106, 246, 130), 1.2)

        w, h = float(rect.width()), float(rect.height())
        cx, cy = w * 0.5, h * 0.5
        sample_words = ["every", "word", "lights", "up"]
        fid = self._formation_id

        if fid == FormationId.CONSTELLATION:
            pts = [(w * 0.16, h * 0.68), (w * 0.38, h * 0.28), (w * 0.62, h * 0.72), (w * 0.84, h * 0.34)]
            self._draw_polyline(painter, line_pen, pts)
            self._draw_words(painter, pts, sample_words, 3, ink, muted, accent)
        elif fid == FormationId.ORBIT:
            painter.setPen(QPen(muted, 1.0))
            painter.drawEllipse(QPointF(cx, cy), w * 0.34, h * 0.32)
            painter.setBrush(accent)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawEllipse(QPointF(cx, cy), 4, 4)
            pts = [
                (cx + math.cos(a) * w * 0.34, cy + math.sin(a) * h * 0.32)
                for a in (-2.4, -0.7, 0.8, 2.3)
            ]
            self._draw_words(painter, pts, sample_words, 2, ink, muted, accent)
        elif fid == FormationId.GALAXY_SPIRAL:
            pts = []
            for i in range(4):
                u = (i + 1) / 4.0
                a = i * 1.45
                pts.append((cx + math.cos(a) * w * 0.34 * math.sqrt(u), cy + math.sin(a) * h * 0.32 * math.sqrt(u)))
            self._draw_polyline(painter, line_pen, pts)
            self._draw_words(painter, pts, sample_words, 3, ink, muted, accent)
        elif fid == FormationId.WAVEFORM:
            wave_pts = [
                QPointF(w * (0.08 + (i / 30.0) * 0.84), cy + math.sin((i / 30.0) * math.pi * 2.2) * h * 0.24)
                for i in range(31)
            ]
            painter.setPen(line_pen)
            for i in range(len(wave_pts) - 1):
                painter.drawLine(wave_pts[i], wave_pts[i + 1])
            pts = [
                (w * (0.16 + (i / 3.0) * 0.68), cy + math.sin((i / 3.0) * math.pi * 2.2) * h * 0.24)
                for i in range(4)
            ]
            self._draw_words(painter, pts, sample_words, 2, ink, muted, accent)
        elif fid == FormationId.AURORA:
            grad = QLinearGradient(w * 0.1, cy, w * 0.9, cy)
            grad.setColorAt(0.0, QColor(0, 0, 0, 0))
            grad.setColorAt(0.3, QColor(91, 184, 212, 95))
            grad.setColorAt(0.6, QColor(124, 106, 246, 115))
            grad.setColorAt(1.0, QColor(0, 0, 0, 0))
            painter.setBrush(grad)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawRoundedRect(QRect(int(w * 0.08), int(h * 0.28), int(w * 0.84), int(h * 0.44)), 16, 16)
            pts = [(w * (0.18 + (i / 3.0) * 0.64), h * 0.62 - math.sin((i / 3.0) * math.pi) * h * 0.22) for i in range(4)]
            self._draw_words(painter, pts, sample_words, 2, ink, muted, accent)
        elif fid == FormationId.BLOOM:
            pts = [
                (cx + math.cos(a) * w * 0.30, cy + math.sin(a) * h * 0.30)
                for a in (-math.pi / 2, 0.1, math.pi / 2, math.pi - 0.1)
            ]
            painter.setPen(line_pen)
            for px, py in pts:
                painter.drawLine(QPointF(cx, cy), QPointF(px, py))
            self._draw_words(painter, pts, sample_words, 1, ink, muted, accent)
        elif fid == FormationId.ECHO_TRAIL:
            pts = [(w * 0.22, h * 0.30), (w * 0.34, h * 0.42), (w * 0.46, h * 0.54), (w * 0.62, h * 0.62)]
            self._draw_words(painter, pts, sample_words, 3, ink, muted, accent)
        elif fid == FormationId.METEOR:
            pts = [(w * (0.18 + (i / 3.0) * 0.64), h * (0.24 + (i / 3.0) * 0.52)) for i in range(4)]
            painter.setPen(QPen(QColor(156, 140, 255, 160), 1.6))
            for px, py in pts:
                painter.drawLine(QPointF(px - 18, py - 12), QPointF(px, py))
            self._draw_words(painter, pts, sample_words, 3, ink, muted, accent)

    @staticmethod
    def _draw_polyline(painter: QPainter, pen: QPen, pts: list[tuple[float, float]]) -> None:
        painter.setPen(pen)
        for i in range(len(pts) - 1):
            painter.drawLine(QPointF(*pts[i]), QPointF(*pts[i + 1]))

    @staticmethod
    def _draw_words(
        painter: QPainter,
        pts: list[tuple[float, float]],
        words: list[str],
        active_idx: int,
        ink: QColor,
        muted: QColor,
        accent: QColor,
    ) -> None:
        for i, (px, py) in enumerate(pts):
            font = painter.font()
            font.setFamily("Segoe UI")
            is_act = i == active_idx
            font.setPixelSize(13 if is_act else 10)
            font.setBold(is_act)
            painter.setFont(font)
            painter.setPen(ink if is_act else muted)
            text = words[i % len(words)]
            tw = painter.fontMetrics().horizontalAdvance(text)
            painter.drawText(int(px - tw / 2), int(py + 4), text)
            if is_act:
                painter.setBrush(accent)
                painter.setPen(Qt.PenStyle.NoPen)
                painter.drawEllipse(QPointF(px, py - 10), 2.5, 2.5)


class FormationCard(QFrame):
    """Selectable gallery card for an Immersive lyric formation."""

    clicked = Signal(object)

    def __init__(
        self,
        metadata: FormationMetadata,
        appearance: AppearanceMode,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._metadata = metadata
        self.setObjectName("StyleGalleryCard")
        self.setProperty("selected", False)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self._build_ui(appearance)

    def _build_ui(self, appearance: AppearanceMode) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(10)

        self.preview_canvas = FormationPreviewCanvas(
            self._metadata.formation_id, appearance=appearance, parent=self
        )
        layout.addWidget(self.preview_canvas)

        header = QHBoxLayout()
        title = QLabel(self._metadata.name)
        title.setObjectName("CardTitle")
        header.addWidget(title)
        header.addStretch()

        self._active_badge = QLabel("Active")
        self._active_badge.setObjectName("StatusBadge")
        self._active_badge.setVisible(False)
        header.addWidget(self._active_badge)
        layout.addLayout(header)

        desc = QLabel(self._metadata.description)
        desc.setObjectName("CardDescription")
        desc.setWordWrap(True)
        layout.addWidget(desc)

    def set_selected(self, selected: bool) -> None:
        self._active_badge.setVisible(selected)
        self.setProperty("selected", selected)
        self.style().unpolish(self)
        self.style().polish(self)
        self.update()

    def set_appearance(self, appearance: AppearanceMode) -> None:
        self.preview_canvas.set_appearance(appearance)

    def mousePressEvent(self, event: object) -> None:
        self.clicked.emit(self._metadata.formation_id)
        super().mousePressEvent(event)


class StylesPage(QWidget):
    """Style preview gallery for overlay styles and Immersive lyric formations."""

    style_selected = Signal(object)
    formation_selected = Signal(object)
    appearance_selected = Signal(object)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._active_style: StyleId = StyleId.KARAOKE
        self._active_formation: FormationId = FormationId.CONSTELLATION
        self._appearance: AppearanceMode = AppearanceMode.DARK
        self._cards: dict[StyleId, StyleCard] = {}
        self._formation_cards: dict[FormationId, FormationCard] = {}
        self._build_ui()
        self.set_active_style(StyleId.KARAOKE)
        self.set_active_formation(FormationId.CONSTELLATION)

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

        # Header + Dark/Light polarity toggle
        header_row = QHBoxLayout()
        title_col = QVBoxLayout()
        title_col.setSpacing(4)

        title = QLabel("Styles")
        title.setObjectName("PageTitle")
        title_col.addWidget(title)

        subtitle = QLabel(
            "Choose an original LYRIX visual style. Switching styles preserves playback sync."
        )
        subtitle.setObjectName("PageSubtitle")
        title_col.addWidget(subtitle)
        header_row.addLayout(title_col, stretch=1)

        polarity_group = QButtonGroup(self)
        polarity_group.setExclusive(True)

        self._dark_btn = QPushButton("Dark")
        self._dark_btn.setObjectName("ControlButton")
        self._dark_btn.setCheckable(True)
        self._dark_btn.setChecked(True)
        self._dark_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._dark_btn.clicked.connect(
            lambda: self._on_appearance_clicked(AppearanceMode.DARK)
        )
        polarity_group.addButton(self._dark_btn)
        header_row.addWidget(self._dark_btn)

        self._light_btn = QPushButton("Light")
        self._light_btn.setObjectName("ControlButton")
        self._light_btn.setCheckable(True)
        self._light_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._light_btn.clicked.connect(
            lambda: self._on_appearance_clicked(AppearanceMode.LIGHT)
        )
        polarity_group.addButton(self._light_btn)
        header_row.addWidget(self._light_btn)

        layout.addLayout(header_row)

        grid = QGridLayout()
        grid.setSpacing(14)

        for idx, meta in enumerate(list_style_metadata()):
            card = StyleCard(meta, appearance=self._appearance, parent=self)
            card.clicked.connect(self._on_card_clicked)
            self._cards[meta.style_id] = card
            grid.addWidget(card, idx // 2, idx % 2)

        layout.addLayout(grid)
        layout.addSpacing(12)

        # Immersive Lyric Formations Gallery
        form_heading = QLabel("Immersive Lyric Formations")
        form_heading.setObjectName("PageTitle")
        form_heading.setStyleSheet("font-size: 20px;")
        layout.addWidget(form_heading)

        form_sub = QLabel(
            "Spatial word arrangements for Immersive Mode. Switching preserves playback and timestamps."
        )
        form_sub.setObjectName("PageSubtitle")
        layout.addWidget(form_sub)

        form_grid = QGridLayout()
        form_grid.setSpacing(14)

        for idx, meta in enumerate(list_formation_metadata()):
            fcard = FormationCard(meta, appearance=self._appearance, parent=self)
            fcard.clicked.connect(self._on_formation_clicked)
            self._formation_cards[meta.formation_id] = fcard
            form_grid.addWidget(fcard, idx // 2, idx % 2)

        layout.addLayout(form_grid)
        layout.addStretch()
        scroll.setWidget(body)

    @property
    def active_style_id(self) -> StyleId:
        """Return the currently selected style identifier."""
        return self._active_style

    @property
    def active_formation_id(self) -> FormationId:
        """Return the currently selected Immersive lyric formation."""
        return self._active_formation

    @property
    def appearance_mode(self) -> AppearanceMode:
        """Return the active dark/light appearance mode."""
        return self._appearance

    def set_active_style(self, style_id: StyleId) -> None:
        """Update the selected card in the overlay style gallery."""
        self._active_style = style_id
        for sid, card in self._cards.items():
            card.set_selected(sid == style_id)

    def set_active_formation(self, formation_id: FormationId) -> None:
        """Update the selected card in the Immersive formation gallery."""
        self._active_formation = formation_id
        for fid, card in self._formation_cards.items():
            card.set_selected(fid == formation_id)

    def _on_card_clicked(self, style_id: StyleId) -> None:
        self.set_active_style(style_id)
        self.style_selected.emit(style_id)

    def _on_formation_clicked(self, formation_id: FormationId) -> None:
        self.set_active_formation(formation_id)
        self.formation_selected.emit(formation_id)

    def _on_appearance_clicked(self, mode: AppearanceMode) -> None:
        self._appearance = mode
        for card in self._cards.values():
            card.set_appearance(mode)
        for fcard in self._formation_cards.values():
            fcard.set_appearance(mode)
        self.appearance_selected.emit(mode)
