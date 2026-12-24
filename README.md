ts is bad






# LYRIX

An original Windows desktop music and synchronized lyrics experience built with **Python 3.11.9+**, **PySide6 (Qt Widgets + Qt Quick/QML)**, **Windows GSMTC**, **LRCLIB**, **Pillow**, and **SQLite**.

---

## Implemented Experiences & Capabilities

1. **LYRIX Desktop Workspace & Transparent Overlay**
   - Live Windows GSMTC media session detection (title, artist, album, playback state, extrapolated position, duration, and cover art thumbnail).
   - Cache-first asynchronous **LRCLIB** retrieval supporting **Lyricsfile** (YAML word-level timing), **LRC** (line-level timing), and **Plain** lyrics — never fabricating word timestamps.
   - Monotonic-clock `LyricsSyncEngine` with per-track timing offset (`-5000ms` to `+5000ms`, auto-resetting on track change).
   - Transparent, always-on-top, click-through desktop overlay (`WS_EX_TRANSPARENT | WS_EX_NOACTIVATE`) with temporary **Edit Mode** (drag & resize) and multi-monitor support.
   - **5 Original Visual Styles** (`Karaoke`, `Minimal`, `Floating`, `Typewriter`, `Native Design`) with live style gallery and Dark/Light modes.
   - Full SQLite-backed **Settings** page (font, size, colors, opacity, geometry, monitor, visibility, Start with Windows, Keep Screen Awake, Minimize to System Tray, timing offset, reset).
   - **Windows System Tray** quick menu (`Open LYRIX`, `Enter Immersive Mode`, `Toggle Desktop Overlay`, `Play / Pause`, `Quit`).

2. **LYRIX Immersive Mode (Qt Quick / QML)**
   - Borderless fullscreen unlocked-desktop window (`Esc` or `✕` to exit; never modifies or replaces the Windows secure lock screen).
   - **Three selectable background modes** sharing one playback state and sync engine without resetting timestamps:
     - **Full Artwork:** Sharp aspect-preserved cover art with subtle zoom and readability vignette.
     - **Blurred Artwork:** Downscaled artwork (`<=320px`) rendered through Qt Quick `MultiEffect` blur with adjustable dark scrim.
     - **Dynamic Artwork:** 3–5 dominant colors extracted via **Pillow** quantization with animated complementary gradients and ambient glow.
   - Large digital clock & date, kinetic word-by-word lyrics, floating circular playback controls (`Previous`, `Play/Pause`, `Next`), and quick settings drawer.

---

## Project Structure

```text
LYRIX/
├── main.py                  # Thin application entry point
├── pyproject.toml           # Package metadata & pytest configuration
├── requirements.txt         # Runtime, QML, Pillow, WinRT, and test dependencies
├── src/lyrix/
│   ├── app/                 # Lifecycle controller (LyrixApplication)
│   ├── artwork/             # Pillow processor, LRU cache, dominant palette extractor, worker
│   ├── bridge/              # QObject QML bridge & QQuickImageProvider
│   ├── core/                # Shared domain models, constants, logging setup
│   ├── database/            # SQLite manager, lyrics cache, settings repo, palette cache
│   ├── immersive/           # Borderless fullscreen QQuickView window
│   ├── lyrics/              # Async LRCLIB client (429 Retry-After) & worker service
│   ├── media/               # MediaProvider interface, Windows GSMTC & monitor service
│   ├── overlay/             # Transparent click-through desktop overlay & Win32 helpers
│   ├── parsing/             # Plain, LRC, and YAML Lyricsfile parsers
│   ├── qml/                 # 11 QML components (ImmersiveScene, 3 backgrounds, lyrics, clock)
│   ├── settings/            # Validated AppSettings, Windows Run-key startup, SettingsManager
│   ├── styles/              # 5 original QPainter style renderers & dark UI theme
│   ├── sync/                # Monotonic LyricsSyncEngine & SyncController
│   └── ui/                  # Main window, sidebar, pages, and status/diagnostic/preview cards
└── tests/
    ├── unit/                # Unit tests for all modules
    └── integration/         # End-to-end music-to-lyrics & edge-case tests
```

---

## Setup & Commands (Windows PowerShell)

```powershell
# 1. Create & activate virtual environment
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# 2. Install dependencies
python -m pip install --upgrade pip
pip install -r requirements.txt
pip install -e ".[dev]"

# 3. Run LYRIX
python main.py

# 4. Run automated test suite
pytest

# 5. Package Windows build with PyInstaller
pyinstaller packaging/lyrix.spec
```

---

## Policy & Platform Notes
- **No Spotify Web API / Private Endpoints:** Playback metadata and cover art thumbnails come strictly from OS-level **Windows GSMTC**.
- **No Fabricated Timestamps:** Word-level highlighting activates only when genuine word timings exist in LRCLIB's `lyricsfile` payload.
- **Windows Security Boundary:** Immersive Mode runs as a borderless fullscreen desktop window on the unlocked desktop, never touching the Windows secure login/lock screen.
