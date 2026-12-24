"""Lyrics preview panel displaying retrieved lyrics and live sync highlight."""

from __future__ import annotations

import html

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from lyrix.core.models import MediaTrack, format_duration
from lyrix.parsing.models import LyricsDocument, LyricsSyncType
from lyrix.sync.sync_engine import SyncState


def _render_word_line_html(
    line_text: str,
    words: tuple,
    active_word_index: int | None,
) -> str:
    """Render a word-timed line with the currently active word highlighted."""
    if not words:
        return f'<span style="color:#F2F4F8;font-weight:600;">{html.escape(line_text)}</span>'

    parts: list[str] = []
    for idx, word in enumerate(words):
        escaped = html.escape(word.text)
        if active_word_index is not None and idx == active_word_index:
            parts.append(
                f'<span style="color:#FFFFFF;background-color:rgba(124,106,246,0.45);'
                f'font-weight:700;">{escaped}</span>'
            )
        elif active_word_index is not None and idx < active_word_index:
            parts.append(f'<span style="color:#C4B8FF;font-weight:600;">{escaped}</span>')
        else:
            parts.append(f'<span style="color:#8F99AD;">{escaped}</span>')
    return "".join(parts)


def _format_preview_html(
    doc: LyricsDocument,
    sync_state: SyncState | None = None,
) -> str:
    """Format a parsed ``LyricsDocument`` as styled HTML with active highlights."""
    if doc.sync_type == LyricsSyncType.INSTRUMENTAL:
        return '<div style="color:#9CA6BA;">♪  Instrumental track — no vocal lyrics.</div>'

    if not doc.has_lyrics:
        return ""

    active_line_idx = sync_state.active_line_index if sync_state is not None else None
    active_word_idx = sync_state.active_word_index if sync_state is not None else None

    if doc.sync_type in (LyricsSyncType.WORD_SYNCED, LyricsSyncType.LINE_SYNCED):
        rendered_lines: list[str] = []
        for idx, line in enumerate(doc.lines):
            ts = (
                format_duration(line.start_ms / 1000.0)
                if line.start_ms is not None
                else "--:--"
            )
            word_tag = (
                f" [{len(line.words)}w]"
                if doc.sync_type == LyricsSyncType.WORD_SYNCED and line.has_word_timing
                else ""
            )
            prefix = html.escape(f"[{ts}]{word_tag}  ")
            is_active = active_line_idx is not None and idx == active_line_idx

            if is_active:
                if doc.sync_type == LyricsSyncType.WORD_SYNCED and line.has_word_timing:
                    body = _render_word_line_html(line.text, line.words, active_word_idx)
                else:
                    body = (
                        f'<span style="color:#FFFFFF;font-weight:700;">'
                        f'{html.escape(line.text)}</span>'
                    )
                rendered_lines.append(
                    f'<div style="background-color:rgba(124,106,246,0.16);'
                    f'padding:2px 6px;margin:1px 0;">'
                    f'<span style="color:#9081F8;">{prefix}</span>{body}</div>'
                )
            else:
                color = "#6B7489" if (active_line_idx is not None and idx < active_line_idx) else "#A6B0C3"
                rendered_lines.append(
                    f'<div style="padding:1px 6px;">'
                    f'<span style="color:#5B6376;">{prefix}</span>'
                    f'<span style="color:{color};">{html.escape(line.text)}</span></div>'
                )
        return "".join(rendered_lines)

    escaped_plain = html.escape(doc.plain_text).replace("\n", "<br>")
    return f'<div style="color:#D8DEE9;">{escaped_plain}</div>'


class LyricsPreviewPanel(QFrame):
    """Displays parsed lyrics, honest sync classification, and live highlights."""

    offset_adjusted = Signal(int)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("Card")
        self.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding
        )
        self.setMinimumHeight(250)
        self._current_doc = LyricsDocument(sync_type=LyricsSyncType.NONE)
        self._build_ui()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 18, 24, 18)
        layout.setSpacing(12)

        header = QHBoxLayout()
        header.setSpacing(8)

        title = QLabel("Lyrics Preview")
        title.setObjectName("CardTitle")
        header.addWidget(title)
        header.addStretch()

        # Compact per-track timing offset controls
        self._offset_minus_btn = QPushButton("−100ms")
        self._offset_minus_btn.setObjectName("StatusBadge")
        self._offset_minus_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._offset_minus_btn.clicked.connect(lambda: self.offset_adjusted.emit(-100))
        header.addWidget(self._offset_minus_btn)

        self._offset_label = QLabel("Offset 0ms")
        self._offset_label.setObjectName("MutedLabel")
        header.addWidget(self._offset_label)

        self._offset_plus_btn = QPushButton("+100ms")
        self._offset_plus_btn.setObjectName("StatusBadge")
        self._offset_plus_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._offset_plus_btn.clicked.connect(lambda: self.offset_adjusted.emit(100))
        header.addWidget(self._offset_plus_btn)

        self._source_badge = QLabel("LRCLIB")
        self._source_badge.setObjectName("StatusBadge")
        header.addWidget(self._source_badge)

        self._sync_badge = QLabel(LyricsSyncType.NONE.display_label)
        self._sync_badge.setObjectName("StatusBadge")
        header.addWidget(self._sync_badge)

        layout.addLayout(header)

        divider = QFrame()
        divider.setObjectName("Divider")
        layout.addWidget(divider)

        self._status_label = QLabel(
            "Start a track to retrieve lyrics from LRCLIB or the local SQLite cache."
        )
        self._status_label.setObjectName("MutedLabel")
        self._status_label.setWordWrap(True)
        layout.addWidget(self._status_label)

        self._text_view = QTextEdit()
        self._text_view.setObjectName("LyricsPreviewText")
        self._text_view.setReadOnly(True)
        self._text_view.setLineWrapMode(QTextEdit.LineWrapMode.WidgetWidth)
        self._text_view.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )
        self._text_view.setPlaceholderText("No lyrics loaded yet.")
        layout.addWidget(self._text_view, stretch=1)

    def show_loading(self, track: MediaTrack) -> None:
        """Display loading feedback while querying cache/LRCLIB."""
        self._current_doc = LyricsDocument(sync_type=LyricsSyncType.NONE)
        self._sync_badge.setText("Searching...")
        self._sync_badge.setStyleSheet("")
        self._source_badge.setText("LRCLIB")
        self._status_label.setText(
            f"Looking up lyrics for “{track.title}” — {track.artist or 'Unknown Artist'}..."
        )
        self._text_view.clear()

    def show_error(self, message: str) -> None:
        """Display a non-fatal retrieval error or rate-limit notice."""
        self._current_doc = LyricsDocument(sync_type=LyricsSyncType.NONE)
        self._sync_badge.setText("Unavailable")
        self._sync_badge.setStyleSheet("color: #F87171;")
        self._source_badge.setText("LRCLIB")
        self._status_label.setText(message)
        self._text_view.clear()

    def update_lyrics(self, doc: LyricsDocument) -> None:
        """Render a parsed ``LyricsDocument`` and its genuine sync badge."""
        self._current_doc = doc
        self._sync_badge.setText(doc.sync_type.display_label)
        if doc.sync_type == LyricsSyncType.WORD_SYNCED:
            self._sync_badge.setStyleSheet("color: #34D399; font-weight: 600;")
        elif doc.sync_type == LyricsSyncType.LINE_SYNCED:
            self._sync_badge.setStyleSheet("color: #9081F8; font-weight: 600;")
        elif doc.sync_type == LyricsSyncType.PLAIN:
            self._sync_badge.setStyleSheet("color: #FBBF24; font-weight: 600;")
        else:
            self._sync_badge.setStyleSheet("")

        self._source_badge.setText("Cached" if doc.from_cache else "LRCLIB")

        if doc.sync_type == LyricsSyncType.NONE:
            self._status_label.setText("No matching lyrics were found on LRCLIB.")
            self._text_view.clear()
            return

        if doc.sync_type == LyricsSyncType.WORD_SYNCED:
            self._status_label.setText(
                f"{len(doc.lines)} lines · {doc.word_count_timed} word-timed tokens (Lyricsfile)"
            )
        elif doc.sync_type == LyricsSyncType.LINE_SYNCED:
            self._status_label.setText(
                f"{len(doc.lines)} line-synchronized entries (no word-level timing provided)"
            )
        elif doc.sync_type == LyricsSyncType.PLAIN:
            self._status_label.setText(f"{len(doc.lines)} unsynchronized lines")
        elif doc.sync_type == LyricsSyncType.INSTRUMENTAL:
            self._status_label.setText("Marked as instrumental by LRCLIB.")

        self._text_view.setHtml(_format_preview_html(doc))

    def update_sync_state(self, state: SyncState) -> None:
        """Highlight the active lyric line and word from ``SyncState``."""
        sign = "+" if state.timing_offset_ms > 0 else ""
        self._offset_label.setText(f"Offset {sign}{state.timing_offset_ms}ms")
        if not self._current_doc.has_lyrics:
            return
        scrollbar = self._text_view.verticalScrollBar()
        scroll_pos = scrollbar.value()
        self._text_view.setHtml(_format_preview_html(self._current_doc, state))
        scrollbar.setValue(scroll_pos)

    @property
    def sync_badge_text(self) -> str:
        """Return the displayed sync classification label."""
        return self._sync_badge.text()

    @property
    def source_badge_text(self) -> str:
        """Return the displayed source label."""
        return self._source_badge.text()

    @property
    def preview_text(self) -> str:
        """Return the currently rendered preview text."""
        return self._text_view.toPlainText()

    @property
    def offset_text(self) -> str:
        """Return the displayed per-track timing offset text."""
        return self._offset_label.text()
