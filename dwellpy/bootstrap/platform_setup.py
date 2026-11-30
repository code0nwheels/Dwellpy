#!/usr/bin/env python3
"""Platform-specific setup and initialization for Dwellpy."""

import logging
import sys
import os
import signal
from pathlib import Path

from ..utils.helpers import get_asset_path

logger = logging.getLogger(__name__)


def create_linux_desktop_file() -> None:
    """Create a .desktop file for Linux desktop integration."""
    # Only create on Linux
    if sys.platform != "linux":
        return
    
    try:
        import shutil
        
        # Get paths
        desktop_dir = Path.home() / ".local" / "share" / "applications"
        desktop_file = desktop_dir / "dwellpy.desktop"
        
        # Icon directory and file
        icon_dir = Path.home() / ".local" / "share" / "icons"
        permanent_icon_path = icon_dir / "dwellpy.png"
        
        # Create directories if they don't exist
        desktop_dir.mkdir(parents=True, exist_ok=True)
        icon_dir.mkdir(parents=True, exist_ok=True)
        
        # Get executable path and copy icon to permanent location
        if getattr(sys, 'frozen', False):
            # PyInstaller executable - icon is bundled, extract it
            exec_path = os.path.abspath(sys.executable)
            
            # Get icon from bundled assets
            bundled_icon_path = get_asset_path("Dwellpy.png")
            if os.path.exists(bundled_icon_path):
                # Copy icon to permanent location
                shutil.copy2(bundled_icon_path, permanent_icon_path)
            
            icon_path = str(permanent_icon_path)
        else:
            # Development mode
            exec_path = f"{sys.executable} -m dwellpy"
            icon_path = os.path.abspath(get_asset_path("Dwellpy.png"))
        
        # Desktop file content
        desktop_content = f"""[Desktop Entry]
Version=1.0
Type=Application
Name=Dwellpy
Comment=Mouse dwell clicking application for accessibility
Exec={exec_path}
Icon={icon_path}
Terminal=false
Categories=Utility;Accessibility;
Keywords=mouse;dwell;accessibility;click;assistive;
StartupNotify=true
"""
        
        # Write the desktop file
        with open(desktop_file, 'w') as f:
            f.write(desktop_content)
        
        # Make it executable
        os.chmod(desktop_file, 0o755)
        
        logger.debug(f"Created desktop file: {desktop_file}")
        
    except Exception as e:
        # Don't let desktop file creation errors prevent app startup
        logger.warning(f"Could not create desktop file: {e}")


def setup_signal_handlers(app) -> None:
    """
    Quit cleanly on Ctrl+C / termination signals.

    The handler only asks Qt to quit; the normal shutdown path then does the
    cleanup. Python runs signal handlers between bytecodes, which never
    happens while Qt's C++ event loop is idle, so a small timer wakes the
    interpreter regularly.
    """
    from PyQt6.QtCore import QTimer

    def signal_handler(signum, frame):
        logger.info(f"Received signal {signum}; quitting")
        app.quit()

    signal.signal(signal.SIGINT, signal_handler)   # Ctrl+C
    signal.signal(signal.SIGTERM, signal_handler)  # Termination request

    # Windows-specific signal handling
    if sys.platform == "win32":
        try:
            signal.signal(signal.SIGBREAK, signal_handler)  # Ctrl+Break on Windows
        except AttributeError:
            pass  # SIGBREAK not available on all Windows versions

    wakeup_timer = QTimer(app)
    wakeup_timer.timeout.connect(lambda: None)
    wakeup_timer.start(250)
    app._signal_wakeup_timer = wakeup_timer  # keep a reference
