"""Windows display keep-awake helper using ``SetThreadExecutionState``."""

from __future__ import annotations

import sys

from lyrix.core.logging_config import get_logger

logger = get_logger(__name__)

_ES_CONTINUOUS = 0x80000000
_ES_SYSTEM_REQUIRED = 0x00000001
_ES_DISPLAY_REQUIRED = 0x00000002


def set_keep_screen_awake(enabled: bool) -> bool:
    """Prevent Windows display sleep while ``enabled`` is True.

    Returns True when the Windows API call succeeded, False otherwise.
    """
    if sys.platform != "win32":
        return False

    try:
        import ctypes

        flags = _ES_CONTINUOUS
        if enabled:
            flags |= _ES_DISPLAY_REQUIRED | _ES_SYSTEM_REQUIRED
        result = ctypes.windll.kernel32.SetThreadExecutionState(flags)
        ok = result != 0
        logger.debug("Set keep-screen-awake=%s (ok=%s).", enabled, ok)
        return ok
    except Exception as exc:
        logger.warning("Failed to update keep-screen-awake state: %s", exc)
        return False
