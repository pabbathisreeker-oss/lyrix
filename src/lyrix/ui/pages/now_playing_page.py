"""Now Playing page view."""

from __future__ import annotations

from PySide6.QtWidgets import (
    QFrame,
    QLabel,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from lyrix.core.models import MediaSnapshot, MediaTrack
from lyrix.parsing.models import LyricsDocument
from lyrix.sync.sync_engine import SyncState
from lyrix.ui.components.lyrics_preview_panel import LyricsPreviewPanel
from lyrix.ui.components.media_diagnostic_panel import MediaDiagnosticPanel
from lyrix.ui.components.music_status_card import MusicStatusCard
from lyrix.ui.components.overlay_control_bar import OverlayControlBar


class NowPlayingPage(QWidget):
    """Primary scrollable view displaying playback status, overlay controls, and lyrics."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._build_ui()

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

        # Page header
        header = QVBoxLayout()
        header.setSpacing(4)

        title = QLabel("Now Playing")
        title.setObjectName("PageTitle")
        header.addWidget(title)

        subtitle = QLabel(
            "Real-time Windows GSMTC media status, diagnostics, and LRCLIB lyrics preview."
        )
        subtitle.setObjectName("PageSubtitle")
        header.addWidget(subtitle)
        layout.addLayout(header)

        # Live music status card
        self.music_status_card = MusicStatusCard(body)
        layout.addWidget(self.music_status_card)

        # Desktop overlay quick controls
        self.overlay_control_bar = OverlayControlBar(body)
        layout.addWidget(self.overlay_control_bar)

        # Lyrics preview panel
        self.lyrics_preview_panel = LyricsPreviewPanel(body)
        layout.addWidget(self.lyrics_preview_panel)

        # GSMTC diagnostic panel
        self.diagnostic_panel = MediaDiagnosticPanel(body)
        layout.addWidget(self.diagnostic_panel)

        layout.addStretch()
        scroll.setWidget(body)

    def update_media_snapshot(self, snapshot: MediaSnapshot) -> None:
        """Forward incoming media snapshots to status and diagnostic widgets."""
        self.music_status_card.update_snapshot(snapshot)
        self.diagnostic_panel.update_snapshot(snapshot)

    def show_lyrics_loading(self, track: MediaTrack) -> None:
        """Update lyrics preview panel to loading state."""
        self.lyrics_preview_panel.show_loading(track)

    def show_lyrics_error(self, message: str) -> None:
        """Update lyrics preview panel with an error or rate-limit message."""
        self.lyrics_preview_panel.show_error(message)

    def update_lyrics(self, doc: LyricsDocument) -> None:
        """Display a parsed ``LyricsDocument`` in the preview panel."""
        self.lyrics_preview_panel.update_lyrics(doc)

    def update_sync_state(self, state: SyncState) -> None:
        """Apply live line/word highlighting to the lyrics preview panel."""
        self.lyrics_preview_panel.update_sync_state(state)
