"""Windows extended window style helpers for click-through and focus safety."""

from __future__ import annotations

import sys

from lyrix.core.logging_config import get_logger

logger = get_logger(__name__)

_GWL_EXSTYLE = -20
_WS_EX_TRANSPARENT = 0x00000020
_WS_EX_LAYERED = 0x00080000
_WS_EX_NOACTIVATE = 0x08000000

_SWP_NOMOVE = 0x0002
_SWP_NOSIZE = 0x0001
_SWP_NOZORDER = 0x0004
_SWP_NOACTIVATE = 0x0010
_SWP_FRAMECHANGED = 0x0020


def apply_win32_overlay_styles(hwnd: int, click_through: bool) -> bool:
    """Configure Windows ``WS_EX_TRANSPARENT`` and ``WS_EX_NOACTIVATE`` on ``hwnd``.

    Returns True if the styles were updated on Windows, False otherwise.
    """
    if sys.platform != "win32" or not hwnd:
        return False

    try:
        import ctypes

        user32 = ctypes.windll.user32
        ex_style = user32.GetWindowLongW(hwnd, _GWL_EXSTYLE)
        new_style = ex_style | _WS_EX_LAYERED | _WS_EX_NOACTIVATE
        if click_through:
            new_style |= _WS_EX_TRANSPARENT
        else:
            new_style &= ~_WS_EX_TRANSPARENT

        if new_style != ex_style:
            user32.SetWindowLongW(hwnd, _GWL_EXSTYLE, new_style)
            user32.SetWindowPos(
                hwnd,
                0,
                0,
                0,
                0,
                0,
                _SWP_NOMOVE
                | _SWP_NOSIZE
                | _SWP_NOZORDER
                | _SWP_NOACTIVATE
                | _SWP_FRAMECHANGED,
            )
        return True
    except Exception as exc:
        logger.debug("Could not apply Win32 overlay styles: %s", exc)
        return False
