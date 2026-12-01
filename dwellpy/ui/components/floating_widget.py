"""Behaviour shared by the floating widgets that follow the cursor."""

import logging
import sys

from PyQt6.QtCore import QPoint
from PyQt6.QtWidgets import QApplication, QWidget

from ...utils.coordinate_manager import get_cursor_position, get_screen_at_cursor

logger = logging.getLogger(__name__)


class FloatingWidgetBase(QWidget):
    """
    Base class for the scroll and menu widgets.

    Holds what both need: reading the cursor in Qt coordinates, finding the
    screen under it, keeping the widget on that screen, and the position
    lock / unlock threshold.

    Subclasses are expected to set these attributes in ``__init__``:
    ``mouse`` (pynput controller), ``offset_distance``, ``offset_angle``,
    ``is_locked``, ``last_lock_time`` and ``unlock_threshold``.
    """

    def _get_qt_cursor_position(self):
        """Get cursor position using the coordinate manager for DPI-aware positioning."""
        try:
            return get_cursor_position()
        except Exception:
            # Fallback to pynput if coordinate manager fails
            pos = self.mouse.position
            return QPoint(int(pos[0]), int(pos[1]))

    def _get_screen_geometry(self):
        """Get the screen geometry that contains the current cursor position."""
        try:
            screen = get_screen_at_cursor()
            if screen:
                return screen.geometry()
            
            # Fallback to QApplication if coordinate manager fails
            app = QApplication.instance()
            if app:
                return app.primaryScreen().geometry()
            return None
            
        except Exception:
            return None

    def _detect_off_screen_position(self, proposed_pos, widget_size):
        """
        Detect if a proposed widget position would place it off-screen.
        
        Args:
            proposed_pos: QPoint representing the proposed widget position
            widget_size: QSize representing the widget dimensions
            
        Returns:
            dict: Information about off-screen positioning
        """
        screen_geometry = self._get_screen_geometry()
        if not screen_geometry:
            return {'off_screen': False}
        
        # Calculate widget bounds at proposed position
        widget_right = proposed_pos.x() + widget_size.width()
        widget_bottom = proposed_pos.y() + widget_size.height()
        widget_left = proposed_pos.x()
        widget_top = proposed_pos.y()
        
        # Check each edge
        off_screen_info = {
            'off_screen': False,
            'off_left': widget_left < screen_geometry.left(),
            'off_right': widget_right > screen_geometry.right(),
            'off_top': widget_top < screen_geometry.top(),
            'off_bottom': widget_bottom > screen_geometry.bottom()
        }
        
        # Set overall off_screen flag
        off_screen_info['off_screen'] = any([
            off_screen_info['off_left'],
            off_screen_info['off_right'], 
            off_screen_info['off_top'],
            off_screen_info['off_bottom']
        ])
        
        return off_screen_info

    def _adjust_position_for_screen_bounds(self, proposed_pos, widget_size):
        """
        Adjust a proposed position to keep the widget within screen bounds.
        
        Args:
            proposed_pos: QPoint representing the proposed widget position
            widget_size: QSize representing the widget dimensions
            
        Returns:
            QPoint: Adjusted position that stays within screen bounds
        """
        screen_geometry = self._get_screen_geometry()
        if not screen_geometry:
            return proposed_pos
        
        adjusted_x = proposed_pos.x()
        adjusted_y = proposed_pos.y()
        
        # Adjust horizontal position
        if adjusted_x < screen_geometry.left():
            adjusted_x = screen_geometry.left()
        elif adjusted_x + widget_size.width() > screen_geometry.right():
            adjusted_x = screen_geometry.right() - widget_size.width()
        
        # Adjust vertical position  
        if adjusted_y < screen_geometry.top():
            adjusted_y = screen_geometry.top()
        elif adjusted_y + widget_size.height() > screen_geometry.bottom():
            adjusted_y = screen_geometry.bottom() - widget_size.height()
        
        return QPoint(adjusted_x, adjusted_y)

    def set_offset(self, distance=None, angle=None):
        """Set the offset distance and angle for positioning relative to cursor."""
        if distance is not None:
            self.offset_distance = distance
        if angle is not None:
            self.offset_angle = angle

    def set_unlock_threshold(self, threshold: int):
        """Update the unlock threshold for the widget."""
        self.unlock_threshold = threshold

    def force_unlock(self):
        """Force unlock the widget if it gets stuck."""
        if self.is_locked:
            self.is_locked = False
            self.last_lock_time = 0
            # Force a position update
            if self.last_cursor_pos is not None:
                self.update_position(self.last_cursor_pos)

    def showEvent(self, event):
        """Override show event to ensure widget appears on top."""
        super().showEvent(event)
        # Only raise on non-macOS platforms to prevent focus stealing
        if sys.platform != "darwin":
            self.raise_()
