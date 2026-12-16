"""Utility functions for the Dwellpy application."""

import os
import sys
from PyQt6.QtGui import QGuiApplication
from PyQt6.QtWidgets import QWidget


def center_window(window: QWidget) -> None:
    """
    Center a window on the screen.
    
    Args:
        window: QWidget/QMainWindow/QDialog to center
    """
    # In PyQt6, QDesktopWidget is removed, use QScreen instead
    screen = QGuiApplication.primaryScreen().geometry()
    
    # Get window size
    window_size = window.frameGeometry()
    
    # Calculate position (the primary screen is not always at the origin)
    x = screen.x() + (screen.width() - window_size.width()) // 2
    y = screen.y() + (screen.height() - window_size.height()) // 2
    
    # Set window position
    window.move(x, y)


def get_application_directory() -> str:
    """
    Get the directory where the application is running from.
    
    Works in both development and PyInstaller environments.
    
    Returns:
        str: Path to the application directory
    """
    try:
        # Get the base directory (works in both dev and PyInstaller)
        if getattr(sys, 'frozen', False):
            # PyInstaller creates a temp folder and stores path in _MEIPASS
            base_dir = os.path.dirname(sys.executable)
        else:
            base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            
        return base_dir
    except Exception:
        return os.getcwd()  # Fallback to current directory


def get_user_data_directory() -> str:
    """
    Get the per-user directory for Dwellpy's writable files.

    This is the parent of the log directory (e.g. %APPDATA%\\Dwellpy on
    Windows). Unlike the application directory it is always writable and
    survives updates. Set the DWELLPY_DATA_DIR environment variable to use
    a different directory (portable installs, tests).
    """
    override = os.environ.get("DWELLPY_DATA_DIR")
    if override:
        return override
    from .logging_config import get_log_directory
    return str(get_log_directory().parent)


def get_settings_file_path(filename: str = "dwell_settings.json") -> str:
    """
    Where the settings file lives: next to the application, so every
    installed copy keeps its own settings (a test build beside the one in
    daily use does not share or overwrite them).

    DWELLPY_DATA_DIR, if set, relocates it (tests, scratch runs).
    """
    override = os.environ.get("DWELLPY_DATA_DIR")
    if override:
        return os.path.join(override, filename)
    return os.path.join(get_application_directory(), filename)


def get_fallback_settings_file_path(filename: str = "dwell_settings.json") -> str:
    """
    Settings file in the per-user data directory.

    Used only when the application directory cannot be written to, and to
    pick up settings saved there by the versions that used it.
    """
    return os.path.join(get_user_data_directory(), filename)


def calculate_opacity_from_transparency(transparency_percent: int) -> float:
    """
    Convert transparency percentage to opacity value.
    
    Args:
        transparency_percent: Transparency as percentage (0-100)
        
    Returns:
        float: Opacity value (0.0-1.0)
    """
    # 70% transparent = 30% opaque = 0.3 opacity
    return (100 - transparency_percent) / 100.0


def create_button_stylesheet(base_style: dict, color_style: dict = None, 
                           hover_style: dict = None, disabled: bool = False) -> str:
    """
    Create a complete Qt stylesheet for buttons.
    
    Args:
        base_style: Base button styling dict
        color_style: Color-specific styling dict
        hover_style: Hover state styling dict
        disabled: Whether button is disabled
        
    Returns:
        str: Complete Qt stylesheet
    """
    # Start with base style
    style_dict = base_style.copy()
    
    # Apply color style if provided
    if color_style:
        style_dict.update(color_style)
    
    # Convert dict to CSS-like properties
    properties = []
    hover_properties = []
    
    for key, value in style_dict.items():
        if key.startswith('hover-'):
            # Extract hover properties
            css_key = key.replace('hover-', '').replace('_', '-')
            hover_properties.append(f"{css_key}: {value};")
        else:
            css_key = key.replace('_', '-')
            properties.append(f"{css_key}: {value};")
    
    # Build the complete stylesheet
    stylesheet_parts = [
        "QPushButton {",
        "    " + "\n    ".join(properties),
        "}"
    ]
    
    # Add hover state if there are hover properties
    if hover_properties or hover_style:
        if hover_style:
            for key, value in hover_style.items():
                css_key = key.replace('_', '-')
                hover_properties.append(f"{css_key}: {value};")
                
        stylesheet_parts.extend([
            "QPushButton:hover {",
            "    " + "\n    ".join(hover_properties),
            "}"
        ])
    
    return "\n".join(stylesheet_parts)


def format_time_display(seconds: float) -> str:
    """
    Format time in seconds for display.
    
    Args:
        seconds: Time in seconds
        
    Returns:
        str: Formatted time string
    """
    return f"{seconds:.1f}"


def format_distance_display(pixels: int) -> str:
    """
    Format distance in pixels for display.
    
    Args:
        pixels: Distance in pixels
        
    Returns:
        str: Formatted distance string
    """
    return str(pixels)


def format_percentage_display(percent: int) -> str:
    """
    Format percentage for display.
    
    Args:
        percent: Percentage value
        
    Returns:
        str: Formatted percentage string
    """
    return f"{percent}%"


def clamp_value(value: float, min_val: float, max_val: float) -> float:
    """
    Clamp a value between minimum and maximum bounds.
    
    Args:
        value: Value to clamp
        min_val: Minimum allowed value
        max_val: Maximum allowed value
        
    Returns:
        float: Clamped value
    """
    return max(min_val, min(value, max_val))


def get_screen_center() -> tuple[int, int]:
    """
    Get the center point of the primary screen.
    
    Returns:
        tuple: (x, y) coordinates of screen center
    """
    primary_screen = QGuiApplication.primaryScreen()
    if primary_screen:
        screen_geometry = primary_screen.geometry()
        center_x = screen_geometry.x() + screen_geometry.width() // 2
        center_y = screen_geometry.y() + screen_geometry.height() // 2
        return (center_x, center_y)
    return (800, 600)  # Fallback

def get_asset_path(asset_name):
    """Get path to asset file, works in dev and PyInstaller"""
    if getattr(sys, 'frozen', False):
        # Running as PyInstaller bundle
        base_path = sys._MEIPASS
    else:
        # Running in development
        base_path = os.path.dirname(os.path.dirname(__file__))
    
    return os.path.join(base_path, 'assets', 'icons', asset_name)


_icon_cache = {}


def load_icon_pixmap(asset_name, opacity=1.0):
    """
    Load an icon as a QPixmap, drawn at ``opacity`` (cached).

    The OLED theme draws the white PNG icons dimmed so they don't stay at full
    brightness on one spot of the screen all day.
    """
    from PyQt6.QtGui import QPainter, QPixmap
    from PyQt6.QtCore import Qt

    key = (asset_name, round(opacity, 3))
    cached = _icon_cache.get(key)
    if cached is not None:
        return cached

    source = QPixmap(get_asset_path(asset_name))
    if source.isNull() or opacity >= 1.0:
        pixmap = source
    else:
        pixmap = QPixmap(source.size())
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        painter.setOpacity(max(0.0, opacity))
        painter.drawPixmap(0, 0, source)
        painter.end()
    _icon_cache[key] = pixmap
    return pixmap
