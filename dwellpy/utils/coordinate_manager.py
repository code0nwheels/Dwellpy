"""
Centralized coordinate management system for DPI-aware cursor positioning.

This module provides a unified way to get cursor positions that work correctly
regardless of DPI scaling, multi-monitor setups, or platform differences.
"""

from PyQt6.QtCore import QPoint, QRect
from PyQt6.QtWidgets import QApplication
from PyQt6.QtGui import QCursor, QScreen
from typing import Optional, Tuple


class CoordinateManager:
    """
    Centralized manager for DPI-aware cursor positioning and coordinate conversion.
    
    This class provides a single source of truth for cursor positions that
    automatically handles DPI scaling, multi-monitor setups, and platform differences.
    """
    
    def __init__(self):
        self._app = None
        self._last_cursor_pos = None
        self._last_screen = None
        
    def _ensure_app(self) -> Optional[QApplication]:
        """Ensure QApplication instance exists and return it."""
        if self._app is None:
            self._app = QApplication.instance()
        return self._app
    
    def get_cursor_position(self) -> QPoint:
        """
        Get the current cursor position in DPI-aware coordinates.
        
        Returns:
            QPoint: Current cursor position that accounts for DPI scaling
        """
        try:
            # Use Qt's native cursor position which is always DPI-aware
            self._last_cursor_pos = QCursor.pos()
            return self._last_cursor_pos
        except Exception:
            # Fallback: return last known position or (0, 0)
            if self._last_cursor_pos is not None:
                return self._last_cursor_pos
            return QPoint(0, 0)
    
    def get_cursor_position_tuple(self) -> Tuple[int, int]:
        """
        Get the current cursor position as a tuple of integers.
        
        Returns:
            Tuple[int, int]: Current cursor position as (x, y) tuple
        """
        pos = self.get_cursor_position()
        return (pos.x(), pos.y())
    
    def get_screen_at_cursor(self) -> Optional['QScreen']:
        """
        Get the screen that contains the current cursor position.
        
        Returns:
            QScreen or None: The screen containing the cursor, or None if not found
        """
        app = self._ensure_app()
        if not app:
            return None
            
        cursor_pos = self.get_cursor_position()
        
        # Find which screen contains the cursor
        for screen in app.screens():
            geometry = screen.geometry()
            if geometry.contains(cursor_pos):
                return screen
        
        # If no screen contains cursor, return primary screen
        return app.primaryScreen()
    
    def get_screen_geometry_at_cursor(self) -> Optional[QRect]:
        """
        Get the geometry of the screen containing the current cursor.
        
        Returns:
            QRect or None: Screen geometry, or None if no screen found
        """
        screen = self.get_screen_at_cursor()
        if screen:
            return screen.geometry()
        return None
    
    def get_dpi_scale_at_cursor(self) -> float:
        """
        Get the DPI scaling factor for the screen containing the cursor.
        
        Returns:
            float: DPI scaling factor (1.0 = 100%, 1.5 = 150%, etc.)
        """
        screen = self.get_screen_at_cursor()
        if screen:
            return screen.devicePixelRatio()
        return 1.0
    
    
    
    
    
    
    
    


# Global instance for easy access
coordinate_manager = CoordinateManager()


def get_cursor_position() -> QPoint:
    """Convenience function to get cursor position."""
    return coordinate_manager.get_cursor_position()


def get_cursor_position_tuple() -> Tuple[int, int]:
    """Convenience function to get cursor position as tuple."""
    return coordinate_manager.get_cursor_position_tuple()


def get_screen_at_cursor():
    """Convenience function to get screen at cursor."""
    return coordinate_manager.get_screen_at_cursor()


def get_dpi_scale_at_cursor() -> float:
    """Convenience function to get DPI scale at cursor."""
    return coordinate_manager.get_dpi_scale_at_cursor()
