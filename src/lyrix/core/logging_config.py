"""Centralized logging configuration for LYRIX."""

from __future__ import annotations

import logging
import os
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path

from lyrix.core.constants import APP_NAME

LOG_FORMAT: str = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"
LOG_DATE_FORMAT: str = "%Y-%m-%d %H:%M:%S"
MAX_LOG_BYTES: int = 2 * 1024 * 1024  # 2 MB
BACKUP_COUNT: int = 3

_CONFIGURED_FLAG: str = "_lyrix_configured"


def get_log_directory() -> Path:
    """Return the platform-appropriate directory for LYRIX log files.

    Uses ``%LOCALAPPDATA%\\LYRIX\\logs`` on Windows when available, falling back
    to ``~/.lyrix/logs``.
    """
    local_app_data = os.environ.get("LOCALAPPDATA")
    if local_app_data:
        base_dir = Path(local_app_data)
    else:
        base_dir = Path.home() / ".lyrix"
    return base_dir / APP_NAME / "logs" if local_app_data else base_dir / "logs"


def configure_logging(
    level: int = logging.INFO,
    log_dir: Path | None = None,
    enable_file_logging: bool = True,
) -> Path | None:
    """Configure root logging with console and optional rotating file handlers.

    Calling this function multiple times is safe and idempotent.

    Args:
        level: Logging threshold level (e.g., ``logging.INFO``).
        log_dir: Optional override directory for log files.
        enable_file_logging: Whether to attach a rotating file handler.

    Returns:
        The path to the active log file if file logging is enabled and
        initialized successfully, otherwise ``None``.
    """
    root_logger = logging.getLogger()
    root_logger.setLevel(level)

    if getattr(root_logger, _CONFIGURED_FLAG, False):
        return _find_existing_log_file(root_logger)

    formatter = logging.Formatter(fmt=LOG_FORMAT, datefmt=LOG_DATE_FORMAT)

    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(level)
    console_handler.setFormatter(formatter)
    root_logger.addHandler(console_handler)

    log_file_path: Path | None = None
    if enable_file_logging:
        target_dir = log_dir or get_log_directory()
        try:
            target_dir.mkdir(parents=True, exist_ok=True)
            log_file_path = target_dir / "lyrix.log"
            file_handler = RotatingFileHandler(
                filename=log_file_path,
                maxBytes=MAX_LOG_BYTES,
                backupCount=BACKUP_COUNT,
                encoding="utf-8",
            )
            file_handler.setLevel(level)
            file_handler.setFormatter(formatter)
            root_logger.addHandler(file_handler)
        except OSError as exc:
            root_logger.warning(
                "Could not initialize file logging in %s: %s", target_dir, exc
            )
            log_file_path = None

    setattr(root_logger, _CONFIGURED_FLAG, True)
    return log_file_path


def get_logger(name: str) -> logging.Logger:
    """Return a module-scoped logger."""
    return logging.getLogger(name)


def _find_existing_log_file(root_logger: logging.Logger) -> Path | None:
    """Locate the currently attached rotating file handler path, if any."""
    for handler in root_logger.handlers:
        if isinstance(handler, RotatingFileHandler):
            return Path(handler.baseFilename)
    return None
