"""Five original LYRIX lyric style renderers."""

from __future__ import annotations

from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import (
    QColor,
    QFont,
    QFontMetrics,
    QPainter,
    QPainterPath,
    QPen,
)

from lyrix.overlay.models import OverlayRenderData
from lyrix.parsing.models import LyricLine, LyricsSyncType, LyricWord
from lyrix.styles.base import (
    AppearanceMode,
    LyricStyleRenderer,
    StyleId,
    StyleMetadata,
    StylePalette,
    get_style_palette,
)


def _clamp01(value: float) -> float:
    return max(0.0, min(1.0, value))


def _word_progress(
    word: LyricWord,
    line: LyricLine,
    word_index: int,
    position_ms: int,
) -> float:
    """Compute timestamp-driven progress [0.0, 1.0] for a genuine word token."""
    start = word.start_ms
    if word.end_ms is not None and word.end_ms > start:
        end = word.end_ms
    elif word_index + 1 < len(line.words):
        end = max(start + 80, line.words[word_index + 1].start_ms)
    elif line.end_ms is not None and line.end_ms > start:
        end = line.end_ms
    else:
        end = start + 350

    if position_ms <= start:
        return 0.0
    if position_ms >= end:
        return 1.0
    return _clamp01((position_ms - start) / float(end - start))


def _line_progress(line: LyricLine, position_ms: int) -> float:
    """Compute timestamp-driven progress [0.0, 1.0] within a lyric line."""
    if line.start_ms is None:
        return 1.0
    start = line.start_ms
    end = line.end_ms if (line.end_ms is not None and line.end_ms > start) else start + 3000
    if position_ms <= start:
        return 0.0
    if position_ms >= end:
        return 1.0
    return _clamp01((position_ms - start) / float(end - start))


def _draw_shadow_text(
    painter: QPainter,
    rect: QRect,
    text: str,
    color: QColor,
    shadow: QColor,
    font: QFont,
    flags: int = Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap,
) -> None:
    painter.setFont(font)
    painter.setPen(shadow)
    painter.drawText(rect.translated(0, 1), flags, text)
    painter.setPen(color)
    painter.drawText(rect, flags, text)


def _scaled_pt(base_pt: int, scale: float) -> int:
    return max(7, int(round(base_pt * scale)))


def _resolve_palette(appearance: AppearanceMode, data: OverlayRenderData) -> StylePalette:
    return get_style_palette(
        appearance,
        text_color=data.text_color,
        highlight_color=data.highlight_color,
        secondary_text_color=data.secondary_text_color,
    )


def _font_scale(data: OverlayRenderData, scale: float) -> float:
    return scale * (max(12, data.font_size_pt) / 21.0)


def _make_font(
    data: OverlayRenderData,
    base_pt: int,
    scale: float,
    weight: QFont.Weight,
    fallback_family: str | None = None,
) -> QFont:
    family = fallback_family or data.font_family or "Segoe UI"
    return QFont(family, _scaled_pt(base_pt, _font_scale(data, scale)), weight)


def _draw_idle_or_special(
    painter: QPainter,
    rect: QRect,
    data: OverlayRenderData,
    palette: StylePalette,
    scale: float,
) -> bool:
    """Render Instrumental or Plain lyrics if active; returns True if handled."""
    if data.sync_mode == LyricsSyncType.INSTRUMENTAL:
        _draw_shadow_text(
            painter,
            rect,
            "♪  Instrumental",
            palette.muted_text,
            palette.shadow,
            QFont("Segoe UI", _scaled_pt(17, scale), QFont.Weight.DemiBold),
        )
        return True

    if data.sync_mode == LyricsSyncType.PLAIN and data.plain_preview_line:
        _draw_shadow_text(
            painter,
            rect,
            data.plain_preview_line,
            palette.primary_text,
            palette.shadow,
            QFont("Segoe UI", _scaled_pt(17, scale), QFont.Weight.DemiBold),
        )
        return True

    return False


class KaraokeStyleRenderer(LyricStyleRenderer):
    """Horizontal lyric line with progressive timestamp-driven word fill."""

    _META = StyleMetadata(
        style_id=StyleId.KARAOKE,
        name="Karaoke",
        description="Horizontal line with progressive left-to-right word highlight as sung.",
    )

    @property
    def metadata(self) -> StyleMetadata:
        return self._META

    def render(
        self,
        painter: QPainter,
        rect: QRect,
        data: OverlayRenderData,
        appearance: AppearanceMode,
        scale: float = 1.0,
    ) -> None:
        palette = _resolve_palette(appearance, data)
        if _draw_idle_or_special(painter, rect, data, palette, scale):
            return

        prev_rect, curr_rect, next_rect = _three_row_rects(rect)
        small_font = _make_font(data, 13, scale, QFont.Weight.Normal)

        if data.previous_line and data.previous_line.text:
            _draw_shadow_text(
                painter, prev_rect, data.previous_line.text, palette.muted_text, palette.shadow, small_font
            )

        if data.current_line and data.current_line.text:
            self._draw_karaoke_line(painter, curr_rect, data, palette, scale)

        if data.next_line and data.next_line.text:
            _draw_shadow_text(
                painter, next_rect, data.next_line.text, palette.muted_text, palette.shadow, small_font
            )

    def _draw_karaoke_line(
        self,
        painter: QPainter,
        rect: QRect,
        data: OverlayRenderData,
        palette: StylePalette,
        scale: float,
    ) -> None:
        line = data.current_line
        assert line is not None
        font = _make_font(data, 21, scale, QFont.Weight.Bold)
        painter.setFont(font)
        metrics = QFontMetrics(font)

        if data.sync_mode != LyricsSyncType.WORD_SYNCED or not line.has_word_timing:
            _draw_shadow_text(
                painter, rect, line.text, palette.accent, palette.shadow, font
            )
            return

        total_w = sum(metrics.horizontalAdvance(w.text) for w in line.words)
        if total_w > rect.width():
            _draw_shadow_text(
                painter, rect, line.text, palette.accent, palette.shadow, font
            )
            return

        x = rect.left() + (rect.width() - total_w) // 2
        baseline_y = rect.top() + (rect.height() + metrics.ascent() - metrics.descent()) // 2
        active_idx = data.active_word_index

        for idx, word in enumerate(line.words):
            word_w = metrics.horizontalAdvance(word.text)
            if active_idx is not None and idx < active_idx:
                color = palette.accent
                self._draw_word(painter, x, baseline_y, word.text, color, palette.shadow)
            elif active_idx is not None and idx == active_idx:
                progress = _word_progress(word, line, idx, data.position_ms)
                # Base unhighlighted word
                self._draw_word(painter, x, baseline_y, word.text, palette.muted_text, palette.shadow)
                # Clipped progressive fill in accent color
                fill_w = max(1, int(round(word_w * progress)))
                painter.save()
                painter.setClipRect(QRect(x, rect.top(), fill_w, rect.height()))
                painter.setPen(palette.accent)
                painter.drawText(x, baseline_y, word.text)
                painter.restore()
            else:
                self._draw_word(painter, x, baseline_y, word.text, palette.muted_text, palette.shadow)
            x += word_w

    @staticmethod
    def _draw_word(
        painter: QPainter, x: int, y: int, text: str, color: QColor, shadow: QColor
    ) -> None:
        painter.setPen(shadow)
        painter.drawText(x, y + 1, text)
        painter.setPen(color)
        painter.drawText(x, y, text)


class MinimalStyleRenderer(LyricStyleRenderer):
    """Clean centered typography with a subtle active-word highlight."""

    _META = StyleMetadata(
        style_id=StyleId.MINIMAL,
        name="Minimal",
        description="Simple centered typography with a subtle active-word emphasis.",
    )

    @property
    def metadata(self) -> StyleMetadata:
        return self._META

    def render(
        self,
        painter: QPainter,
        rect: QRect,
        data: OverlayRenderData,
        appearance: AppearanceMode,
        scale: float = 1.0,
    ) -> None:
        palette = _resolve_palette(appearance, data)
        if _draw_idle_or_special(painter, rect, data, palette, scale):
            return

        if not data.current_line or not data.current_line.text:
            return

        line = data.current_line
        font = _make_font(data, 22, scale, QFont.Weight.DemiBold)
        painter.setFont(font)
        metrics = QFontMetrics(font)

        if data.sync_mode != LyricsSyncType.WORD_SYNCED or not line.has_word_timing:
            _draw_shadow_text(
                painter, rect, line.text, palette.primary_text, palette.shadow, font
            )
            return

        total_w = sum(metrics.horizontalAdvance(w.text) for w in line.words)
        if total_w > rect.width():
            _draw_shadow_text(
                painter, rect, line.text, palette.primary_text, palette.shadow, font
            )
            return

        x = rect.left() + (rect.width() - total_w) // 2
        baseline_y = rect.top() + (rect.height() + metrics.ascent() - metrics.descent()) // 2
        active_idx = data.active_word_index

        for idx, word in enumerate(line.words):
            word_w = metrics.horizontalAdvance(word.text)
            if active_idx is not None and idx == active_idx:
                color = palette.accent
            elif active_idx is not None and idx < active_idx:
                color = palette.primary_text
            else:
                color = palette.muted_text

            painter.setPen(palette.shadow)
            painter.drawText(x, baseline_y + 1, word.text)
            painter.setPen(color)
            painter.drawText(x, baseline_y, word.text)
            x += word_w


class FloatingStyleRenderer(LyricStyleRenderer):
    """Smooth timestamp-driven entrance and exit animations."""

    _META = StyleMetadata(
        style_id=StyleId.FLOATING,
        name="Floating",
        description="Words and lines glide in and fade smoothly with playback timestamps.",
    )

    @property
    def metadata(self) -> StyleMetadata:
        return self._META

    def render(
        self,
        painter: QPainter,
        rect: QRect,
        data: OverlayRenderData,
        appearance: AppearanceMode,
        scale: float = 1.0,
    ) -> None:
        palette = _resolve_palette(appearance, data)
        if _draw_idle_or_special(painter, rect, data, palette, scale):
            return

        prev_rect, curr_rect, next_rect = _three_row_rects(rect)
        small_font = _make_font(data, 13, scale, QFont.Weight.Normal)

        if data.previous_line and data.previous_line.text:
            prev_color = QColor(palette.muted_text)
            prev_color.setAlpha(int(prev_color.alpha() * 0.65))
            _draw_shadow_text(
                painter, prev_rect.translated(0, -3), data.previous_line.text, prev_color, palette.shadow, small_font
            )

        if data.current_line and data.current_line.text:
            line = data.current_line
            progress = _line_progress(line, data.position_ms)
            # Smooth entrance (first 18%) and gentle exit fade (last 15%)
            fade_in = _clamp01(progress / 0.18) if progress < 0.18 else 1.0
            fade_out = _clamp01((1.0 - progress) / 0.15) if progress > 0.85 else 1.0
            alpha_factor = min(fade_in, fade_out) if line.end_ms is not None else fade_in
            y_offset = int(round((1.0 - fade_in) * 10 * scale))

            animated_rect = curr_rect.translated(0, y_offset)
            font = QFont("Segoe UI", _scaled_pt(21, scale), QFont.Weight.Bold)
            painter.setFont(font)
            metrics = QFontMetrics(font)

            if data.sync_mode == LyricsSyncType.WORD_SYNCED and line.has_word_timing:
                total_w = sum(metrics.horizontalAdvance(w.text) for w in line.words)
                if total_w <= animated_rect.width():
                    x = animated_rect.left() + (animated_rect.width() - total_w) // 2
                    baseline_y = (
                        animated_rect.top()
                        + (animated_rect.height() + metrics.ascent() - metrics.descent()) // 2
                    )
                    for idx, word in enumerate(line.words):
                        word_w = metrics.horizontalAdvance(word.text)
                        is_active = data.active_word_index == idx
                        is_past = (
                            data.active_word_index is not None and idx < data.active_word_index
                        )
                        word_lift = int(-3 * scale) if is_active else 0
                        base_color = (
                            palette.accent
                            if is_active
                            else (palette.primary_text if is_past else palette.muted_text)
                        )
                        c = QColor(base_color)
                        c.setAlpha(int(c.alpha() * alpha_factor))
                        painter.setPen(palette.shadow)
                        painter.drawText(x, baseline_y + word_lift + 1, word.text)
                        painter.setPen(c)
                        painter.drawText(x, baseline_y + word_lift, word.text)
                        x += word_w
                    # Draw next line below
                    if data.next_line and data.next_line.text:
                        _draw_shadow_text(
                            painter, next_rect, data.next_line.text, palette.muted_text, palette.shadow, small_font
                        )
                    return

            c = QColor(palette.primary_text)
            c.setAlpha(int(c.alpha() * alpha_factor))
            _draw_shadow_text(painter, animated_rect, line.text, c, palette.shadow, font)

        if data.next_line and data.next_line.text:
            _draw_shadow_text(
                painter, next_rect, data.next_line.text, palette.muted_text, palette.shadow, small_font
            )


class TypewriterStyleRenderer(LyricStyleRenderer):
    """Progressive word reveal with a live cursor effect."""

    _META = StyleMetadata(
        style_id=StyleId.TYPEWRITER,
        name="Typewriter",
        description="Words appear progressively in time with a subtle typing cursor.",
    )

    @property
    def metadata(self) -> StyleMetadata:
        return self._META

    def render(
        self,
        painter: QPainter,
        rect: QRect,
        data: OverlayRenderData,
        appearance: AppearanceMode,
        scale: float = 1.0,
    ) -> None:
        palette = _resolve_palette(appearance, data)
        if _draw_idle_or_special(painter, rect, data, palette, scale):
            return

        if not data.current_line or not data.current_line.text:
            return

        line = data.current_line
        font = _make_font(data, 19, scale, QFont.Weight.DemiBold, fallback_family="Cascadia Mono")
        painter.setFont(font)
        metrics = QFontMetrics(font)

        if data.sync_mode == LyricsSyncType.WORD_SYNCED and line.has_word_timing:
            active_idx = data.active_word_index
            if active_idx is None:
                visible_text = ""
            else:
                completed_parts = [w.text for w in line.words[:active_idx]]
                active_word = line.words[active_idx]
                prog = _word_progress(active_word, line, active_idx, data.position_ms)
                char_count = max(1, int(round(len(active_word.text) * prog)))
                visible_text = "".join(completed_parts) + active_word.text[:char_count]
        else:
            prog = _line_progress(line, data.position_ms)
            char_count = max(1, int(round(len(line.text) * prog)))
            visible_text = line.text[:char_count]

        cursor_visible = (data.position_ms // 450) % 2 == 0 or data.is_playing
        display_text = visible_text + ("▌" if cursor_visible else " ")

        text_w = metrics.horizontalAdvance(display_text)
        if text_w <= rect.width():
            x = rect.left() + (rect.width() - text_w) // 2
            baseline_y = rect.top() + (rect.height() + metrics.ascent() - metrics.descent()) // 2
            painter.setPen(palette.shadow)
            painter.drawText(x, baseline_y + 1, visible_text)
            painter.setPen(palette.primary_text)
            painter.drawText(x, baseline_y, visible_text)
            if cursor_visible:
                cursor_x = x + metrics.horizontalAdvance(visible_text)
                painter.setPen(palette.accent)
                painter.drawText(cursor_x, baseline_y, "▌")
        else:
            _draw_shadow_text(
                painter, rect, display_text, palette.primary_text, palette.shadow, font
            )


class NativeBubbleStyleRenderer(LyricStyleRenderer):
    """Modern conversation-bubble layout with original LYRIX aesthetics."""

    _META = StyleMetadata(
        style_id=StyleId.NATIVE_DESIGN,
        name="Native Design",
        description="Lyric lines rendered as crisp message bubbles in a conversation flow.",
    )

    @property
    def metadata(self) -> StyleMetadata:
        return self._META

    def render(
        self,
        painter: QPainter,
        rect: QRect,
        data: OverlayRenderData,
        appearance: AppearanceMode,
        scale: float = 1.0,
    ) -> None:
        palette = _resolve_palette(appearance, data)
        if _draw_idle_or_special(painter, rect, data, palette, scale):
            return

        rows: list[tuple[LyricLine, bool]] = []
        if data.previous_line and data.previous_line.text:
            rows.append((data.previous_line, False))
        if data.current_line and data.current_line.text:
            rows.append((data.current_line, True))
        if data.next_line and data.next_line.text:
            rows.append((data.next_line, False))

        if not rows:
            return

        gap = int(round(8 * scale))
        row_h = max(24, (rect.height() - gap * (len(rows) - 1)) // len(rows))
        y = rect.top()

        for line, is_active in rows:
            font = QFont(
                "Segoe UI",
                _scaled_pt(15 if is_active else 12, scale),
                QFont.Weight.DemiBold if is_active else QFont.Weight.Normal,
            )
            painter.setFont(font)
            metrics = QFontMetrics(font)

            pad_x = int(round(16 * scale))
            text_w = min(rect.width() - pad_x * 2, metrics.horizontalAdvance(line.text))
            bubble_w = min(rect.width(), text_w + pad_x * 2)
            bubble_x = rect.left() + (rect.width() - bubble_w) // 2
            bubble_rect = QRect(bubble_x, y, bubble_w, row_h)

            path = QPainterPath()
            radius = min(14.0 * scale, row_h / 2.0)
            path.addRoundedRect(bubble_rect, radius, radius)

            painter.fillPath(path, palette.bubble_active_bg if is_active else palette.bubble_bg)
            painter.setPen(
                QPen(palette.accent if is_active else palette.bubble_border, 1.2 if is_active else 1.0)
            )
            painter.drawPath(path)

            text_rect = bubble_rect.adjusted(pad_x // 2, 0, -(pad_x // 2), 0)
            if (
                is_active
                and data.sync_mode == LyricsSyncType.WORD_SYNCED
                and line.has_word_timing
                and metrics.horizontalAdvance(line.text) <= text_rect.width()
            ):
                self._draw_bubble_words(painter, text_rect, line, data.active_word_index, palette)
            else:
                painter.setPen(palette.primary_text if is_active else palette.muted_text)
                painter.drawText(
                    text_rect,
                    Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextSingleLine,
                    metrics.elidedText(line.text, Qt.TextElideMode.ElideRight, text_rect.width()),
                )

            y += row_h + gap

    @staticmethod
    def _draw_bubble_words(
        painter: QPainter,
        rect: QRect,
        line: LyricLine,
        active_word_index: int | None,
        palette: StylePalette,
    ) -> None:
        metrics = painter.fontMetrics()
        total_w = sum(metrics.horizontalAdvance(w.text) for w in line.words)
        x = rect.left() + (rect.width() - total_w) // 2
        baseline_y = rect.top() + (rect.height() + metrics.ascent() - metrics.descent()) // 2
        for idx, word in enumerate(line.words):
            if active_word_index is not None and idx == active_word_index:
                painter.setPen(palette.accent)
            elif active_word_index is not None and idx < active_word_index:
                painter.setPen(palette.primary_text)
            else:
                painter.setPen(palette.muted_text)
            painter.drawText(x, baseline_y, word.text)
            x += metrics.horizontalAdvance(word.text)


def _three_row_rects(rect: QRect) -> tuple[QRect, QRect, QRect]:
    prev_h = int(rect.height() * 0.25)
    curr_h = int(rect.height() * 0.50)
    next_h = rect.height() - prev_h - curr_h
    prev_rect = QRect(rect.left(), rect.top(), rect.width(), prev_h)
    curr_rect = QRect(rect.left(), prev_rect.bottom() + 1, rect.width(), curr_h)
    next_rect = QRect(rect.left(), curr_rect.bottom() + 1, rect.width(), next_h)
    return prev_rect, curr_rect, next_rect


STYLE_RENDERERS: dict[StyleId, LyricStyleRenderer] = {
    StyleId.KARAOKE: KaraokeStyleRenderer(),
    StyleId.MINIMAL: MinimalStyleRenderer(),
    StyleId.FLOATING: FloatingStyleRenderer(),
    StyleId.TYPEWRITER: TypewriterStyleRenderer(),
    StyleId.NATIVE_DESIGN: NativeBubbleStyleRenderer(),
}


def get_style_renderer(style_id: StyleId) -> LyricStyleRenderer:
    """Return the renderer instance for ``style_id``."""
    return STYLE_RENDERERS[style_id]


def list_style_metadata() -> list[StyleMetadata]:
    """Return ordered metadata for all registered lyric visual styles."""
    return [renderer.metadata for renderer in STYLE_RENDERERS.values()]
