"""Unit tests for LYRIX logging configuration."""

from __future__ import annotations

import logging
from pathlib import Path

from lyrix.core.logging_config import _CONFIGURED_FLAG, configure_logging, get_logger


def test_configure_logging_creates_log_file_and_is_idempotent(tmp_path: Path) -> None:
    """Verify rotating file logging writes cleanly and does not duplicate handlers."""
    root_logger = logging.getLogger()
    original_handlers = list(root_logger.handlers)
    original_flag = getattr(root_logger, _CONFIGURED_FLAG, False)
    original_level = root_logger.level

    try:
        root_logger.handlers.clear()
        if hasattr(root_logger, _CONFIGURED_FLAG):
            delattr(root_logger, _CONFIGURED_FLAG)

        log_path = configure_logging(
            level=logging.INFO,
            log_dir=tmp_path,
            enable_file_logging=True,
        )
        assert log_path is not None
        assert log_path == tmp_path / "lyrix.log"

        handler_count = len(root_logger.handlers)
        second_path = configure_logging(
            level=logging.DEBUG,
            log_dir=tmp_path,
            enable_file_logging=True,
        )
        assert second_path == log_path
        assert len(root_logger.handlers) == handler_count

        logger = get_logger("lyrix.tests.logging")
        logger.info("phase1 log check")
        for handler in root_logger.handlers:
            handler.flush()

        content = log_path.read_text(encoding="utf-8")
        assert "phase1 log check" in content
    finally:
        for handler in list(root_logger.handlers):
            handler.close()
        root_logger.handlers[:] = original_handlers
        root_logger.setLevel(original_level)
        if original_flag:
            setattr(root_logger, _CONFIGURED_FLAG, True)
        elif hasattr(root_logger, _CONFIGURED_FLAG):
            delattr(root_logger, _CONFIGURED_FLAG)
