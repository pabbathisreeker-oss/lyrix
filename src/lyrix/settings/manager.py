"""Application settings manager with validation and immediate SQLite persistence."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from typing import Any

from PySide6.QtCore import QObject, Signal

from lyrix.core.logging_config import get_logger
from lyrix.database.settings_repo import SettingsRepository
from lyrix.settings.models import AppSettings
from lyrix.settings.startup import set_start_with_windows

logger = get_logger(__name__)


class SettingsManager(QObject):
    """Loads, validates, updates, and auto-saves ``AppSettings`` to SQLite."""

    settings_changed = Signal(object)

    def __init__(
        self,
        repository: SettingsRepository,
        startup_handler: Callable[[bool], bool] | None = set_start_with_windows,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._repo = repository
        self._startup_handler = startup_handler
        self._settings: AppSettings = AppSettings()

    @property
    def settings(self) -> AppSettings:
        """Return the current validated settings snapshot."""
        return self._settings

    def load(self) -> AppSettings:
        """Load persisted settings from SQLite, falling back to safe defaults."""
        raw = self._repo.load_all()
        self._settings = AppSettings.from_dict(raw) if raw else AppSettings()
        logger.info("Loaded application settings (%d persisted keys).", len(raw))
        return self._settings

    def update(self, **changes: Any) -> AppSettings:
        """Validate and immediately persist one or more setting updates."""
        if not changes:
            return self._settings

        candidate = replace(self._settings, **changes).validated()
        old_dict = self._settings.to_dict()
        new_dict = candidate.to_dict()

        diff = {k: v for k, v in new_dict.items() if old_dict.get(k) != v}
        if not diff:
            return self._settings

        self._settings = candidate
        self._repo.save_many(diff)

        if "start_with_windows" in diff and self._startup_handler is not None:
            self._startup_handler(candidate.start_with_windows)

        self.settings_changed.emit(candidate)
        logger.debug("Saved settings update: %s", ", ".join(sorted(diff.keys())))
        return candidate

    def reset_to_defaults(self) -> AppSettings:
        """Restore sensible defaults and persist them immediately."""
        defaults = AppSettings()
        self._settings = defaults
        self._repo.save_many(defaults.to_dict())
        if self._startup_handler is not None:
            self._startup_handler(defaults.start_with_windows)
        self.settings_changed.emit(defaults)
        logger.info("Reset all settings to defaults.")
        return defaults
