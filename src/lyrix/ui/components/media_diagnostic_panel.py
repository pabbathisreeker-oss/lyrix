"""Diagnostic panel displaying live media detection telemetry."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from lyrix.core.models import (
    MediaSnapshot,
    ProviderState,
    format_duration,
)


class MediaDiagnosticPanel(QFrame):
    """Compact panel surfacing live GSMTC connection and metadata diagnostics."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("Card")
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)
        self.setMinimumHeight(210)
        self._build_ui()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 18, 24, 20)
        layout.setSpacing(14)

        header = QHBoxLayout()
        title = QLabel("Media Diagnostics")
        title.setObjectName("CardTitle")
        header.addWidget(title)
        header.addStretch()

        self._sessions_badge = QLabel("0 sessions")
        self._sessions_badge.setObjectName("StatusBadge")
        header.addWidget(self._sessions_badge)
        layout.addLayout(header)

        divider = QFrame()
        divider.setObjectName("Divider")
        layout.addWidget(divider)

        grid = QGridLayout()
        grid.setHorizontalSpacing(24)
        grid.setVerticalSpacing(10)
        grid.setColumnStretch(1, 1)

        self._connection_value = self._add_row(grid, 0, "Connection Status", "Initializing...")
        self._app_value = self._add_row(grid, 1, "Media Application", "—")
        self._song_value = self._add_row(grid, 2, "Current Song", "—")
        self._artist_value = self._add_row(grid, 3, "Current Artist", "—")
        self._position_value = self._add_row(grid, 4, "Playback Position", "--:--")

        layout.addLayout(grid)

    def _add_row(self, grid: QGridLayout, row: int, label_text: str, initial: str) -> QLabel:
        key_label = QLabel(label_text)
        key_label.setObjectName("DiagnosticKey")
        key_label.setMinimumHeight(20)
        grid.addWidget(key_label, row, 0, alignment=Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)

        value_label = QLabel(initial)
        value_label.setObjectName("DiagnosticValue")
        value_label.setMinimumHeight(20)
        value_label.setWordWrap(True)
        value_label.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
        )
        grid.addWidget(value_label, row, 1, alignment=Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        return value_label

    def update_snapshot(self, snapshot: MediaSnapshot) -> None:
        """Refresh diagnostic fields from a ``MediaSnapshot``."""
        self._connection_value.setText(snapshot.connection_message)

        if snapshot.provider_state == ProviderState.CONNECTED:
            self._connection_value.setStyleSheet("color: #34D399; font-weight: 600;")
        elif snapshot.provider_state in (ProviderState.UNAVAILABLE, ProviderState.ERROR):
            self._connection_value.setStyleSheet("color: #F87171; font-weight: 600;")
        else:
            self._connection_value.setStyleSheet("")

        session_count = len(snapshot.available_sessions)
        session_word = "session" if session_count == 1 else "sessions"
        self._sessions_badge.setText(f"{session_count} {session_word}")

        self._app_value.setText(snapshot.active_app_name or "—")

        track = snapshot.track
        if track is not None:
            self._song_value.setText(track.title or "Unknown Title")
            self._artist_value.setText(track.artist or "Unknown Artist")
        else:
            self._song_value.setText("—")
            self._artist_value.setText("—")

        pos_str = format_duration(snapshot.position_seconds)
        if snapshot.duration_seconds is not None:
            dur_str = format_duration(snapshot.duration_seconds)
            self._position_value.setText(f"{pos_str} / {dur_str}")
        else:
            self._position_value.setText(pos_str)

    @property
    def connection_status_text(self) -> str:
        """Return the displayed connection status text."""
        return self._connection_value.text()

    @property
    def media_app_text(self) -> str:
        """Return the displayed media application text."""
        return self._app_value.text()

    @property
    def song_text(self) -> str:
        """Return the displayed song title text."""
        return self._song_value.text()

    @property
    def artist_text(self) -> str:
        """Return the displayed artist text."""
        return self._artist_value.text()

    @property
    def position_text(self) -> str:
        """Return the displayed playback position text."""
        return self._position_value.text()
