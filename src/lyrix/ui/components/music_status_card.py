"""Music playback status card component."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from lyrix.core.models import (
    MediaSnapshot,
    PlaybackStatus,
    ProviderState,
    format_duration,
)


class MusicStatusCard(QFrame):
    """Displays the current media playback state and track metadata."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("Card")
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)
        self.setMinimumHeight(184)
        self._build_ui()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 22)
        layout.setSpacing(18)

        # Header row with status badge
        header_row = QHBoxLayout()
        header_row.setSpacing(10)

        section_title = QLabel("Playback Status")
        section_title.setObjectName("CardTitle")
        header_row.addWidget(section_title)
        header_row.addStretch()

        self._status_badge = QLabel("●  Idle · No Media")
        self._status_badge.setObjectName("StatusBadge")
        header_row.addWidget(self._status_badge)
        layout.addLayout(header_row)

        # Main track info row
        info_row = QHBoxLayout()
        info_row.setSpacing(18)

        self._art_placeholder = QLabel("♪")
        self._art_placeholder.setObjectName("AlbumArtPlaceholder")
        self._art_placeholder.setFixedSize(68, 68)
        self._art_placeholder.setAlignment(Qt.AlignmentFlag.AlignCenter)
        info_row.addWidget(self._art_placeholder, alignment=Qt.AlignmentFlag.AlignTop)

        text_col = QVBoxLayout()
        text_col.setSpacing(6)
        text_col.setAlignment(Qt.AlignmentFlag.AlignVCenter)

        self._track_label = QLabel("No track playing")
        self._track_label.setObjectName("TrackPlaceholderTitle")
        self._track_label.setWordWrap(True)
        self._track_label.setMaximumHeight(52)
        text_col.addWidget(self._track_label)

        self._artist_label = QLabel(
            "Waiting for an active Windows media session..."
        )
        self._artist_label.setObjectName("TrackPlaceholderMeta")
        self._artist_label.setWordWrap(True)
        text_col.addWidget(self._artist_label)

        self._album_label = QLabel("")
        self._album_label.setObjectName("MutedLabel")
        self._album_label.hide()
        text_col.addWidget(self._album_label)

        info_row.addLayout(text_col, stretch=1)
        layout.addLayout(info_row)

        # Timeline progress bar
        progress_row = QHBoxLayout()
        progress_row.setSpacing(12)

        self._elapsed_label = QLabel("--:--")
        self._elapsed_label.setObjectName("MutedLabel")
        progress_row.addWidget(self._elapsed_label)

        self._progress_bar = QProgressBar()
        self._progress_bar.setObjectName("PlaybackProgress")
        self._progress_bar.setTextVisible(False)
        self._progress_bar.setRange(0, 1000)
        self._progress_bar.setValue(0)
        self._progress_bar.setFixedHeight(6)
        progress_row.addWidget(self._progress_bar, stretch=1)

        self._duration_label = QLabel("--:--")
        self._duration_label.setObjectName("MutedLabel")
        progress_row.addWidget(self._duration_label)

        layout.addLayout(progress_row)

    def update_snapshot(self, snapshot: MediaSnapshot) -> None:
        """Update the card UI from a normalized ``MediaSnapshot``."""
        if snapshot.provider_state == ProviderState.UNAVAILABLE:
            self._status_badge.setText("●  Unavailable")
            self._status_badge.setStyleSheet("color: #F87171;")
            self._track_label.setText("Media detection unavailable")
            self._artist_label.setText(snapshot.connection_message)
            self._album_label.hide()
            self._reset_timeline()
            return

        if snapshot.provider_state == ProviderState.ERROR:
            self._status_badge.setText("●  Error")
            self._status_badge.setStyleSheet("color: #F87171;")
            self._track_label.setText("Media detection error")
            self._artist_label.setText(snapshot.connection_message)
            self._album_label.hide()
            self._reset_timeline()
            return

        track = snapshot.track
        if snapshot.provider_state != ProviderState.CONNECTED or track is None:
            self._status_badge.setText("●  Idle · No Media")
            self._status_badge.setStyleSheet("")
            self._track_label.setText("No track playing")
            self._artist_label.setText(
                "Play music or media in any GSMTC-compatible Windows application."
            )
            self._album_label.hide()
            self._reset_timeline()
            return

        status = snapshot.playback_status
        app_suffix = f" · {snapshot.active_app_name}" if snapshot.active_app_name else ""
        self._status_badge.setText(f"●  {status.display_label}{app_suffix}")
        if status == PlaybackStatus.PLAYING:
            self._status_badge.setStyleSheet("color: #34D399;")
        elif status == PlaybackStatus.PAUSED:
            self._status_badge.setStyleSheet("color: #FBBF24;")
        else:
            self._status_badge.setStyleSheet("")

        self._track_label.setText(track.title or "Unknown Title")
        self._artist_label.setText(track.artist or "Unknown Artist")

        if track.album:
            self._album_label.setText(track.album)
            self._album_label.show()
        else:
            self._album_label.hide()

        self._elapsed_label.setText(format_duration(snapshot.position_seconds))
        self._duration_label.setText(format_duration(snapshot.duration_seconds))

        if (
            snapshot.position_seconds is not None
            and snapshot.duration_seconds is not None
            and snapshot.duration_seconds > 0
        ):
            ratio = max(0.0, min(1.0, snapshot.position_seconds / snapshot.duration_seconds))
            self._progress_bar.setValue(int(ratio * 1000))
        else:
            self._progress_bar.setValue(0)

    def _reset_timeline(self) -> None:
        self._elapsed_label.setText("--:--")
        self._duration_label.setText("--:--")
        self._progress_bar.setValue(0)

    @property
    def status_text(self) -> str:
        """Return the current status badge label text."""
        return self._status_badge.text()

    @property
    def track_title(self) -> str:
        """Return the currently displayed track title."""
        return self._track_label.text()
