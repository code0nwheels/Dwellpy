# Dwellpy

[![GitHub release](https://img.shields.io/github/v/release/code0nwheels/dwellpy)](https://github.com/code0nwheels/dwellpy/releases)
[![Python Version](https://img.shields.io/badge/python-3.9+-blue.svg)](https://python.org)
[![License: GPL v3](https://img.shields.io/badge/License-GPLv3-blue.svg)](https://www.gnu.org/licenses/gpl-3.0)

Click by hovering instead of pressing mouse buttons. Dwellpy automatically performs clicks when you position your cursor over a target and wait briefly.

Built for users with motor disabilities who use head trackers, eye-tracking systems, or have difficulty with traditional mouse clicking due to conditions like cerebral palsy, hand tremors, or muscular dystrophy.

**Made by a disabled person for the disabled community.**

## Quick Start

### For End Users

**Option 1: Installers and Executables (Easiest)**

Download the installer or executable for your platform:

- **Windows**: Download the installer from [latest releases](https://github.com/code0nwheels/dwellpy/releases/latest) - look for `dwellpy-installer-*-windows-x64.exe`
- **macOS**: Download from [latest releases](https://github.com/code0nwheels/dwellpy/releases/latest) - look for `dwellpy-*-macos.dmg` or `dwellpy-*-macos-x64`
- **Linux**: For Debian-based systems (Ubuntu, Mint, etc.), download the `.deb` package from [latest releases](https://github.com/code0nwheels/dwellpy/releases/latest) (e.g., `dwellpy-*-linux-debian-x64.deb`). For other distributions, or for a scripted setup, see the [Linux Setup Guide](https://github.com/code0nwheels/dwellpy/wiki/Linux-Setup).

The Windows installer provides a professional installation experience with Start Menu integration and automatic shortcuts. For macOS, the DMG offers a standard installation. For Linux, the .deb package integrates with your system's package manager. See [setup guides](https://github.com/code0nwheels/dwellpy/wiki) for detailed platform-specific instructions.

**Option 2: Package Managers**

**Linux (Automated Install):**
```bash
curl -sSL https://raw.githubusercontent.com/code0nwheels/dwellpy/main/utils/linux-install.sh | bash
```

*To uninstall:*
```bash
curl -sSL https://raw.githubusercontent.com/code0nwheels/dwellpy/main/utils/linux-uninstall.sh | bash
```

**All Platforms (pip):**
```bash
pip install dwellpy
dwellpy
```

**Need help?** Check the [setup guides](https://github.com/code0nwheels/dwellpy/wiki) for your operating system.

### For Developers

```bash
git clone https://github.com/code0nwheels/dwellpy.git
cd dwellpy
pip install -e ".[dev]"
python -m dwellpy
```

## What it does

- **Multiple click types**: Left, right, double-click, and drag operations
- **Floating widgets**: Menu and scroll widgets that appear when you dwell (pause cursor)
- **Visual feedback**: Customizable click animations with distinctive colors for each action type
- **Organized settings**: Tabbed interface with logical grouping (Behavior, Visual, Widgets, OLED)
- **OLED burn-in protection**: True-black theme, pixel orbit, dimming when the pointer is elsewhere, and slow colour drift
- **Dwell-friendly controls**: Large buttons with hover functionality for easy adjustment
- **Auto-collapse UI**: Minimize screen clutter with intelligent toolbar behavior
- **Configurable**: Adjust sensitivity for different motor abilities and use cases
- **Cross-platform**: Windows, macOS, and Linux support
- **Accessibility focused**: Keyboard navigation, tooltips, and consistent sizing for all users

## Documentation

Detailed guides are available in the [project wiki](https://github.com/code0nwheels/dwellpy/wiki):

- [Windows Setup Guide](https://github.com/code0nwheels/dwellpy/wiki/Windows-Setup)
- [macOS Setup Guide](https://github.com/code0nwheels/dwellpy/wiki/macOS-Setup)  
- [Linux Setup Guide](https://github.com/code0nwheels/dwellpy/wiki/Linux-Setup)
- [Configuration Guide](https://github.com/code0nwheels/dwellpy/wiki/Configuration)
- [Troubleshooting](https://github.com/code0nwheels/dwellpy/wiki/Troubleshooting)

For developers interested in the codebase architecture, see [Architecture Documentation](architecture.md).

## Contributing

This project was created by and for the disability community. We welcome:

- **Bug reports**: Use [GitHub Issues](https://github.com/code0nwheels/dwellpy/issues)
- **Feature requests**: Especially accessibility improvements
- **Documentation**: Help improve setup guides
- **Code contributions**: See [CONTRIBUTING.md](CONTRIBUTING.md)

### Development Setup

1. Fork the repository
2. Create a virtual environment: `python -m venv .venv`
3. Activate it: `source .venv/bin/activate` (Linux/Mac) or `.venv\Scripts\activate` (Windows)
4. Install the package with its development tools: `pip install -e ".[dev]"`
5. Run the checks: `python -m ruff check .` and `python -m pytest`
6. Make your changes and submit a pull request

The test suite runs Qt offscreen, so it needs no display and never clicks anything for real.

### Project Structure

```
dwellpy/
├── dwellpy/              # Main application package
│   ├── __main__.py       # `python -m dwellpy`
│   ├── main.py           # Startup: logging, single-instance lock, crash handler
│   ├── bootstrap/        # Platform setup (Linux desktop file, signal handling)
│   ├── config/
│   │   ├── constants.py         # Constants, colours, default settings
│   │   └── settings_schema.py   # Validation rules for saved settings
│   ├── core/
│   │   ├── dwell_algorithm.py   # Dwell detection (clock based)
│   │   ├── input_manager.py     # Cursor polling and idle handling
│   │   └── click_manager.py     # Synthetic clicks and drag
│   ├── managers/
│   │   ├── settings_manager.py  # Loading, validating and saving settings
│   │   ├── autostart.py         # Start-at-login for Windows, macOS, Linux
│   │   ├── window_manager.py    # Toolbar position and dragging
│   │   ├── button_manager.py    # Button commands and hover state
│   │   ├── exit_manager.py      # Exit confirmation and shutdown
│   │   └── lifecycle/           # Building, wiring and running the app
│   ├── ui/
│   │   ├── ui_manager.py        # Toolbar, modes and dwell dispatch
│   │   ├── scroll_widget.py     # Floating scroll widget
│   │   ├── menu_widget.py       # Floating menu widget
│   │   ├── click_feedback.py    # Visible-click animation
│   │   ├── components/          # Shared widget base, widget positioning,
│   │   │                        # toolbar contraction, drawing helpers
│   │   └── dialogs/             # Settings dialog (tabs + handlers), exit dialog
│   ├── utils/            # Paths, logging, cursor and screen geometry helpers
│   └── assets/icons/     # Icons
├── tests/                # pytest suite
├── utils/                # Build and installer scripts
└── docs/                 # Documentation (published to the wiki)
```

## License

GNU General Public License v3.0. See [LICENSE](https://github.com/code0nwheels/dwellpy/blob/main/LICENSE) for details.

---

**Questions?** Check the [wiki](https://github.com/code0nwheels/dwellpy/wiki) or open an [issue](https://github.com/code0nwheels/dwellpy/issues).