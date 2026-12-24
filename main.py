"""Application entry point for LYRIX."""

from __future__ import annotations

import sys
from pathlib import Path


def _ensure_src_on_path() -> None:
    """Allow running ``python main.py`` directly without an editable install."""
    src_dir = Path(__file__).resolve().parent / "src"
    src_str = str(src_dir)
    if src_dir.is_dir() and src_str not in sys.path:
        sys.path.insert(0, src_str)


def main() -> int:
    """Launch the LYRIX desktop application."""
    _ensure_src_on_path()
    from lyrix.app.application import run

    return run(sys.argv)


if __name__ == "__main__":
    raise SystemExit(main())
