"""Qt controller driving UI evaluation from ``LyricsSyncEngine``."""

from __future__ import annotations

from PySide6.QtCore import QObject, QTimer, Signal

from lyrix.core.models import MediaSnapshot
from lyrix.parsing.models import LyricsDocument
from lyrix.sync.sync_engine import LyricsSyncEngine, SyncState

DEFAULT_EVAL_INTERVAL_MS: int = 40


class SyncController(QObject):
    """Bridges ``LyricsSyncEngine`` to Qt signals without owning media time.

    The internal ``QTimer`` only triggers evaluation of the engine's
    monotonic-interpolated anchor; it never accumulates elapsed playback time.
    """

    sync_state_changed = Signal(object)
    frame_position_changed = Signal(int)

    def __init__(
        self,
        engine: LyricsSyncEngine | None = None,
        eval_interval_ms: int = DEFAULT_EVAL_INTERVAL_MS,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._engine = engine or LyricsSyncEngine()
        self._timer = QTimer(self)
        self._timer.setInterval(max(16, eval_interval_ms))
        self._timer.timeout.connect(self._on_tick)

    @property
    def engine(self) -> LyricsSyncEngine:
        """Return the underlying synchronization engine."""
        return self._engine

    def start(self) -> None:
        """Enable timer-driven evaluation whenever playback is active."""
        self._sync_timer_state()

    def stop(self) -> None:
        """Stop periodic evaluation checks."""
        if self._timer.isActive():
            self._timer.stop()

    def apply_snapshot(self, snapshot: MediaSnapshot) -> None:
        """Feed a fresh media snapshot into the sync engine."""
        state = self._engine.apply_snapshot(snapshot)
        self._sync_timer_state()
        if state is not None:
            self.sync_state_changed.emit(state)

    def set_lyrics(self, document: LyricsDocument) -> None:
        """Feed newly retrieved lyrics into the sync engine."""
        state = self._engine.set_lyrics(document)
        self._sync_timer_state()
        if state is not None:
            self.sync_state_changed.emit(state)

    def _sync_timer_state(self) -> None:
        """Run the evaluation timer only while media is actively playing."""
        if self._engine.is_playing:
            if not self._timer.isActive():
                self._timer.start()
        elif self._timer.isActive():
            self._timer.stop()

    def set_timing_offset_ms(self, offset_ms: int) -> None:
        """Apply a per-track timing offset in milliseconds."""
        state = self._engine.set_timing_offset_ms(offset_ms)
        if state is not None:
            self.sync_state_changed.emit(state)

    def adjust_timing_offset_ms(self, delta_ms: int) -> None:
        """Nudge the per-track timing offset by ``delta_ms``."""
        state = self._engine.adjust_timing_offset_ms(delta_ms)
        if state is not None:
            self.sync_state_changed.emit(state)

    def _on_tick(self) -> None:
        if not self._engine.is_playing:
            return
        state = self._engine.evaluate()
        if state is not None:
            self.sync_state_changed.emit(state)
        else:
            self.frame_position_changed.emit(self._engine.effective_position_ms())
