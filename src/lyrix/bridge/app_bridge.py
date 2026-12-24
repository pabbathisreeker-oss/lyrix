"""Reactive QObject bridge exposing LYRIX state and controls to QML."""

from __future__ import annotations

from PySide6.QtCore import Property, QObject, Signal, Slot

from lyrix.artwork.models import ArtworkResult, make_fallback_palette
from lyrix.core.models import MediaSnapshot, PlaybackStatus
from lyrix.parsing.models import LyricLine, LyricsDocument, LyricsSyncType
from lyrix.settings.models import AppSettings
from lyrix.styles.formations import FormationId
from lyrix.sync.sync_engine import SyncState

VALID_BACKGROUND_MODES: tuple[str, ...] = (
    "full_artwork",
    "blurred_artwork",
    "dynamic_artwork",
)
VALID_FORMATIONS: tuple[str, ...] = tuple(f.value for f in FormationId)


class ImmersiveAppBridge(QObject):
    """Single source-of-truth view-model connecting Python services to QML.

    QML reads properties and invokes slots; it never performs network I/O,
    database transactions, or image processing directly.
    """

    # Data signals
    trackChanged = Signal()
    playbackChanged = Signal()
    lyricsChanged = Signal()
    artworkChanged = Signal()
    settingsChanged = Signal()

    # Command signals wired to Python controllers
    playPauseRequested = Signal()
    skipNextRequested = Signal()
    skipPreviousRequested = Signal()
    exitRequested = Signal()
    backgroundModeSelected = Signal(str)
    settingUpdateRequested = Signal(str, object)

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)

        # Track & playback
        self._track_title = "No track playing"
        self._track_artist = "Start music in any supported Windows player"
        self._track_album = ""
        self._is_playing = False
        self._position_ms = 0
        self._duration_ms = 0

        # Lyrics
        self._lyrics_doc = LyricsDocument(sync_type=LyricsSyncType.NONE)
        self._timed_lines: list[LyricLine] = []
        self._sync_mode = LyricsSyncType.NONE.value
        self._prev_line = ""
        self._curr_line = ""
        self._next_line = ""
        self._current_words: list[dict[str, object]] = []
        self._active_word_index = -1
        self._active_line_index = -1

        # Artwork & palette
        fallback = make_fallback_palette()
        self._has_artwork = False
        self._full_artwork_url = ""
        self._bg_artwork_url = ""
        self._dominant_colors = list(fallback.dominant_hex())
        self._gradient_colors = list(fallback.gradient_hex())
        self._fg_color = fallback.foreground_color.to_hex()
        self._sec_fg_color = fallback.secondary_foreground_color.to_hex()
        self._accent_color = fallback.accent_color.to_hex()
        self._clock_tint_color = "#F4D6CE"

        # Visual settings
        self._background_mode = "dynamic_artwork"
        self._blur_intensity = 0.65
        self._dark_overlay_opacity = 0.45
        self._glow_intensity = 0.6
        self._saturation = 1.0
        self._animation_intensity = 0.7
        self._animations_enabled = True
        self._show_clock = True
        self._show_date = True
        self._edge_glow_enabled = True
        self._edge_glow_intensity = 0.75
        self._edge_glow_speed = 1.0
        self._edge_glow_thickness = 18
        self._edge_glow_opacity = 0.75
        self._lyric_formation = FormationId.CONSTELLATION.value
        self._formation_intensity = 0.75

    # --- Track & Playback Properties ---
    @Property(str, notify=trackChanged)
    def trackTitle(self) -> str:
        return self._track_title

    @Property(str, notify=trackChanged)
    def trackArtist(self) -> str:
        return self._track_artist

    @Property(str, notify=trackChanged)
    def trackAlbum(self) -> str:
        return self._track_album

    @Property(bool, notify=playbackChanged)
    def isPlaying(self) -> bool:
        return self._is_playing

    @Property(int, notify=playbackChanged)
    def positionMs(self) -> int:
        return self._position_ms

    @Property(int, notify=playbackChanged)
    def durationMs(self) -> int:
        return self._duration_ms

    # --- Lyrics Properties ---
    @Property(str, notify=lyricsChanged)
    def syncMode(self) -> str:
        return self._sync_mode

    @Property(str, notify=lyricsChanged)
    def prevLineText(self) -> str:
        return self._prev_line

    @Property(str, notify=lyricsChanged)
    def currentLineText(self) -> str:
        return self._curr_line

    @Property(str, notify=lyricsChanged)
    def nextLineText(self) -> str:
        return self._next_line

    @Property("QVariantList", notify=lyricsChanged)
    def currentWords(self) -> list[dict[str, object]]:
        return self._current_words

    @Property(int, notify=lyricsChanged)
    def activeWordIndex(self) -> int:
        return self._active_word_index

    @Property(int, notify=lyricsChanged)
    def activeLineIndex(self) -> int:
        return self._active_line_index

    # --- Artwork & Palette Properties ---
    @Property(bool, notify=artworkChanged)
    def hasArtwork(self) -> bool:
        return self._has_artwork

    @Property(str, notify=artworkChanged)
    def fullArtworkUrl(self) -> str:
        return self._full_artwork_url

    @Property(str, notify=artworkChanged)
    def bgArtworkUrl(self) -> str:
        return self._bg_artwork_url

    @Property("QStringList", notify=artworkChanged)
    def dominantColors(self) -> list[str]:
        return self._dominant_colors

    @Property("QStringList", notify=artworkChanged)
    def gradientColors(self) -> list[str]:
        return self._gradient_colors

    @Property(str, notify=artworkChanged)
    def foregroundColor(self) -> str:
        return self._fg_color

    @Property(str, notify=artworkChanged)
    def secondaryForegroundColor(self) -> str:
        return self._sec_fg_color

    @Property(str, notify=artworkChanged)
    def accentColor(self) -> str:
        return self._accent_color

    @Property(str, notify=artworkChanged)
    def clockTintColor(self) -> str:
        return self._clock_tint_color

    # --- Immersive Settings Properties ---
    @Property(str, notify=settingsChanged)
    def backgroundMode(self) -> str:
        return self._background_mode

    @Property(float, notify=settingsChanged)
    def blurIntensity(self) -> float:
        return self._blur_intensity

    @Property(float, notify=settingsChanged)
    def darkOverlayOpacity(self) -> float:
        return self._dark_overlay_opacity

    @Property(float, notify=settingsChanged)
    def glowIntensity(self) -> float:
        return self._glow_intensity

    @Property(float, notify=settingsChanged)
    def saturation(self) -> float:
        return self._saturation

    @Property(float, notify=settingsChanged)
    def animationIntensity(self) -> float:
        return self._animation_intensity

    @Property(bool, notify=settingsChanged)
    def animationsEnabled(self) -> bool:
        return self._animations_enabled

    @Property(bool, notify=settingsChanged)
    def showClock(self) -> bool:
        return self._show_clock

    @Property(bool, notify=settingsChanged)
    def showDate(self) -> bool:
        return self._show_date

    @Property(bool, notify=settingsChanged)
    def edgeGlowEnabled(self) -> bool:
        return self._edge_glow_enabled

    @Property(float, notify=settingsChanged)
    def edgeGlowIntensity(self) -> float:
        return self._edge_glow_intensity

    @Property(float, notify=settingsChanged)
    def edgeGlowSpeed(self) -> float:
        return self._edge_glow_speed

    @Property(int, notify=settingsChanged)
    def edgeGlowThickness(self) -> int:
        return self._edge_glow_thickness

    @Property(float, notify=settingsChanged)
    def edgeGlowOpacity(self) -> float:
        return self._edge_glow_opacity

    @Property(str, notify=settingsChanged)
    def lyricFormation(self) -> str:
        return self._lyric_formation

    @Property(float, notify=settingsChanged)
    def formationIntensity(self) -> float:
        return self._formation_intensity

    # --- Python Update Methods ---
    def apply_media_snapshot(self, snapshot: MediaSnapshot) -> None:
        """Update track and playback metadata from a ``MediaSnapshot``."""
        track = snapshot.track
        new_title = (track.title if track and track.title else "No track playing")
        new_artist = (
            track.artist
            if track and track.artist
            else ("Unknown Artist" if track else "Start music in any supported Windows player")
        )
        new_album = track.album if track else ""

        if (
            new_title != self._track_title
            or new_artist != self._track_artist
            or new_album != self._track_album
        ):
            self._track_title = new_title
            self._track_artist = new_artist
            self._track_album = new_album
            self.trackChanged.emit()

        new_playing = snapshot.playback_status == PlaybackStatus.PLAYING
        new_pos = int(round(snapshot.position_seconds * 1000)) if snapshot.position_seconds is not None else 0
        new_dur = int(round(snapshot.duration_seconds * 1000)) if snapshot.duration_seconds is not None else 0
        if (
            new_playing != self._is_playing
            or abs(new_pos - self._position_ms) >= 400
            or new_dur != self._duration_ms
        ):
            self._is_playing = new_playing
            self._position_ms = new_pos
            self._duration_ms = new_dur
            self.playbackChanged.emit()

    def set_lyrics_document(self, doc: LyricsDocument) -> None:
        """Cache parsed lyrics for O(1) context-line lookup."""
        self._lyrics_doc = doc
        timed = [ln for ln in doc.lines if ln.start_ms is not None]
        timed.sort(key=lambda ln: ln.start_ms or 0)
        self._timed_lines = timed
        self._sync_mode = doc.sync_type.value
        if doc.sync_type == LyricsSyncType.PLAIN and doc.lines:
            self._prev_line = ""
            self._curr_line = doc.lines[0].text
            self._next_line = doc.lines[1].text if len(doc.lines) > 1 else ""
            self._current_words = []
            self._active_word_index = -1
        elif doc.sync_type == LyricsSyncType.INSTRUMENTAL:
            self._prev_line = ""
            self._curr_line = "♪  Instrumental"
            self._next_line = ""
            self._current_words = []
            self._active_word_index = -1
        elif doc.sync_type == LyricsSyncType.NONE:
            self._prev_line = ""
            self._curr_line = ""
            self._next_line = ""
            self._current_words = []
            self._active_word_index = -1
        self.lyricsChanged.emit()

    def apply_sync_state(self, state: SyncState) -> None:
        """Push active line and genuine word-level timing state to QML."""
        self._sync_mode = state.sync_mode.value
        prev_text = ""
        if state.active_line_index is not None and 0 < state.active_line_index <= len(self._timed_lines):
            prev_text = self._timed_lines[state.active_line_index - 1].text

        curr_text = state.active_line.text if state.active_line is not None else ""
        next_text = state.next_line.text if state.next_line is not None else ""

        words_payload: list[dict[str, object]] = []
        active_idx = state.active_word_index if state.active_word_index is not None else -1
        if (
            state.sync_mode == LyricsSyncType.WORD_SYNCED
            and state.active_line is not None
            and state.active_line.has_word_timing
        ):
            for idx, word in enumerate(state.active_line.words):
                words_payload.append(
                    {
                        "text": word.text,
                        "isActive": idx == active_idx,
                        "isPast": active_idx >= 0 and idx < active_idx,
                    }
                )

        self._prev_line = prev_text
        self._curr_line = curr_text
        self._next_line = next_text
        self._current_words = words_payload
        self._active_word_index = active_idx
        self._active_line_index = state.active_line_index if state.active_line_index is not None else -1
        self._position_ms = state.position_ms
        self.lyricsChanged.emit()

    def apply_artwork_result(self, result: ArtworkResult) -> None:
        """Expose processed artwork image URLs and extracted dominant colors."""
        if result.artwork is not None:
            art_hash = result.artwork.artwork_hash
            self._has_artwork = True
            self._full_artwork_url = f"image://artwork/full/{art_hash}"
            self._bg_artwork_url = f"image://artwork/bg/{art_hash}"
        else:
            self._has_artwork = False
            self._full_artwork_url = ""
            self._bg_artwork_url = ""

        palette = result.palette
        self._dominant_colors = list(palette.dominant_hex())
        self._gradient_colors = list(palette.gradient_hex())
        self._fg_color = palette.foreground_color.to_hex()
        self._sec_fg_color = palette.secondary_foreground_color.to_hex()
        self._accent_color = palette.accent_color.to_hex()
        # Blend accent with white (58% white, 42% accent) for reference-style pastel clock tint.
        ac = palette.accent_color
        tr = round(255 * 0.58 + ac.r * 0.42)
        tg = round(255 * 0.58 + ac.g * 0.42)
        tb = round(255 * 0.58 + ac.b * 0.42)
        self._clock_tint_color = f"#{tr:02X}{tg:02X}{tb:02X}"
        self.artworkChanged.emit()

    def apply_settings(self, settings: AppSettings) -> None:
        """Apply persisted Studio/Immersive visual preferences from SQLite."""
        self._background_mode = settings.background_mode
        self._blur_intensity = settings.blur_intensity
        self._dark_overlay_opacity = settings.dark_overlay_opacity
        self._glow_intensity = settings.glow_intensity
        self._saturation = settings.saturation
        self._animation_intensity = settings.animation_intensity
        self._animations_enabled = settings.animations_enabled
        self._show_clock = settings.show_clock
        self._show_date = settings.show_date
        self._edge_glow_enabled = settings.edge_glow_enabled
        self._edge_glow_intensity = settings.edge_glow_intensity
        self._edge_glow_speed = settings.edge_glow_speed
        self._edge_glow_thickness = settings.edge_glow_thickness
        self._edge_glow_opacity = settings.edge_glow_opacity
        self._lyric_formation = settings.lyric_formation
        self._formation_intensity = settings.formation_intensity
        self.settingsChanged.emit()

    # --- QML Slots ---
    @Slot(str)
    def setBackgroundMode(self, mode: str) -> None:
        """Switch between ``full_artwork``, ``blurred_artwork``, and ``dynamic_artwork``."""
        if mode not in VALID_BACKGROUND_MODES or mode == self._background_mode:
            return
        self._background_mode = mode
        self.settingsChanged.emit()
        self.backgroundModeSelected.emit(mode)
        self.settingUpdateRequested.emit("background_mode", mode)

    @Slot(float)
    def setBlurIntensity(self, value: float) -> None:
        val = round(max(0.0, min(1.0, float(value))), 2)
        self._blur_intensity = val
        self.settingsChanged.emit()
        self.settingUpdateRequested.emit("blur_intensity", val)

    @Slot(float)
    def setDarkOverlayOpacity(self, value: float) -> None:
        val = round(max(0.0, min(0.9, float(value))), 2)
        self._dark_overlay_opacity = val
        self.settingsChanged.emit()
        self.settingUpdateRequested.emit("dark_overlay_opacity", val)

    @Slot(float)
    def setGlowIntensity(self, value: float) -> None:
        val = round(max(0.0, min(1.0, float(value))), 2)
        self._glow_intensity = val
        self.settingsChanged.emit()
        self.settingUpdateRequested.emit("glow_intensity", val)

    @Slot(bool)
    def setAnimationsEnabled(self, enabled: bool) -> None:
        val = bool(enabled)
        self._animations_enabled = val
        self.settingsChanged.emit()
        self.settingUpdateRequested.emit("animations_enabled", val)

    @Slot(bool)
    def setEdgeGlowEnabled(self, enabled: bool) -> None:
        val = bool(enabled)
        self._edge_glow_enabled = val
        self.settingsChanged.emit()
        self.settingUpdateRequested.emit("edge_glow_enabled", val)

    @Slot(float)
    def setEdgeGlowIntensity(self, value: float) -> None:
        val = round(max(0.0, min(1.0, float(value))), 2)
        self._edge_glow_intensity = val
        self.settingsChanged.emit()
        self.settingUpdateRequested.emit("edge_glow_intensity", val)

    @Slot(float)
    def setEdgeGlowSpeed(self, value: float) -> None:
        val = round(max(0.2, min(3.0, float(value))), 2)
        self._edge_glow_speed = val
        self.settingsChanged.emit()
        self.settingUpdateRequested.emit("edge_glow_speed", val)

    @Slot(int)
    def setEdgeGlowThickness(self, value: int) -> None:
        val = max(4, min(48, int(round(value))))
        self._edge_glow_thickness = val
        self.settingsChanged.emit()
        self.settingUpdateRequested.emit("edge_glow_thickness", val)

    @Slot(float)
    def setEdgeGlowOpacity(self, value: float) -> None:
        val = round(max(0.0, min(1.0, float(value))), 2)
        self._edge_glow_opacity = val
        self.settingsChanged.emit()
        self.settingUpdateRequested.emit("edge_glow_opacity", val)

    @Slot(str)
    def setLyricFormation(self, formation_id: str) -> None:
        """Switch active Immersive lyric formation without resetting playback."""
        if formation_id not in VALID_FORMATIONS or formation_id == self._lyric_formation:
            return
        self._lyric_formation = formation_id
        self.settingsChanged.emit()
        self.settingUpdateRequested.emit("lyric_formation", formation_id)

    @Slot(float)
    def setFormationIntensity(self, value: float) -> None:
        val = round(max(0.2, min(1.5, float(value))), 2)
        self._formation_intensity = val
        self.settingsChanged.emit()
        self.settingUpdateRequested.emit("formation_intensity", val)

    @Slot()
    def togglePlayPause(self) -> None:
        self.playPauseRequested.emit()

    @Slot()
    def skipNext(self) -> None:
        self.skipNextRequested.emit()

    @Slot()
    def skipPrevious(self) -> None:
        self.skipPreviousRequested.emit()

    @Slot()
    def requestExit(self) -> None:
        self.exitRequested.emit()
