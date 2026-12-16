# Dwellpy

Dwell-clicking accessibility tool (Python, PyQt6, pynput). People with motor
disabilities rely on it to use their computer, so regressions in click timing,
stuck mouse buttons, or an unreachable toolbar are serious.

## Commands

```bash
python -m venv .venv && .venv/Scripts/activate   # or: source .venv/bin/activate
pip install -e ".[dev]"

python -m ruff check .      # lint (must pass; CI runs it)
python -m pytest            # tests (must pass; CI runs them on Linux + Windows)
python -m dwellpy           # run the app
python utils/build_executable.py   # PyInstaller build for the current OS
```

Tests run Qt offscreen with a fake mouse: no display needed, nothing is really clicked.
To run the real app without touching your own settings, set `DWELLPY_DATA_DIR` to a
scratch folder (it holds settings and logs; settings otherwise live next to the application).

## Conventions

- **Conventional Commits** (`fix:`, `feat:`, `refactor:` ...). release-please builds the
  changelog and version from them; other formats are dropped from release notes.
- Add a test with every bug fix.
- Settings: every key lives in `DEFAULT_SETTINGS` (`dwellpy/config/constants.py`) with a
  validation rule in `dwellpy/config/settings_schema.py`. A test fails on unknown keys.
- Colours: toolbar and floating widgets read `theme.current()` (`dwellpy/ui/theme.py`) at
  draw time, never `Colors` or hex literals; `Colors` is only the settings dialog's dark look.
- Coordinates: Qt logical pixels everywhere (`utils/coordinate_manager.py`). pynput and
  Win32 use physical pixels - never mix them (see `ScrollWidget._get_win32_cursor_pos`).
- Windows must stay on a real screen: use `utils/screen_geometry.py`, never the bounding
  box of all monitors.
- Time intervals use `time.monotonic()`, injected as a `clock` where logic is tested.
- Log failures (`logging.getLogger(__name__)`); no bare `except:` and no `print`.

## Layout

- `dwellpy/main.py` - startup, crash handler
- `dwellpy/core/` - dwell detection, cursor polling, clicks
- `dwellpy/managers/` - settings, auto-start, window position, exit, lifecycle wiring
- `dwellpy/ui/` - toolbar (`ui_manager.py`), floating widgets, dialogs
- `utils/` (repo root) - build and installer scripts; `.github/workflows/` - CI, release

## Things that need a human check

Widget placement and click feel on a real desktop, and anything macOS/Linux specific,
are not covered by the test suite.
