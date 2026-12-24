"""Windows Run-key startup registration helper for LYRIX."""

from __future__ import annotations

import sys
from pathlib import Path

from lyrix.core.constants import APP_NAME
from lyrix.core.logging_config import get_logger

logger = get_logger(__name__)

_RUN_KEY_PATH = r"Software\Microsoft\Windows\CurrentVersion\Run"


def _build_launch_command() -> str:
    """Build the command string used to launch LYRIX on Windows login."""
    if getattr(sys, "frozen", False):
        return f'"{Path(sys.executable).resolve()}"'
    entry = Path(__file__).resolve().parents[3] / "main.py"
    return f'"{Path(sys.executable).resolve()}" "{entry}"'


def set_start_with_windows(enabled: bool) -> bool:
    """Enable or disable per-user Windows auto-start registration.

    Returns True when the registry update succeeded (no-op False off Windows).
    """
    if sys.platform != "win32":
        return False

    try:
        import winreg

        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            _RUN_KEY_PATH,
            0,
            winreg.KEY_SET_VALUE,
        ) as key:
            if enabled:
                winreg.SetValueEx(
                    key, APP_NAME, 0, winreg.REG_SZ, _build_launch_command()
                )
            else:
                try:
                    winreg.DeleteValue(key, APP_NAME)
                except FileNotFoundError:
                    pass
        logger.info("Windows startup registration %s.", "enabled" if enabled else "disabled")
        return True
    except OSError as exc:
        logger.warning("Could not update Windows startup setting: %s", exc)
        return False
