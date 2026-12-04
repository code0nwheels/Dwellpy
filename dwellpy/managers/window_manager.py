"""Window management for the Dwellpy application."""

import logging

from PyQt6.QtCore import QPoint, Qt

from ..utils.helpers import center_window
from ..utils.screen_geometry import clamp_window_position

logger = logging.getLogger(__name__)

class WindowManager:
    """
    Manages window position, dragging, and positioning.
    Centralizes window-related functionality.
    """
    
    def __init__(self, settings_manager):
        self.settings_manager = settings_manager
        
        # Window dragging state
        self.is_dragging = False
        self.drag_start_position = None
        self.window_start_position = None

        # Set by the UI: the burn-in orbit shifts the toolbar a few pixels, and
        # that shift must never be saved as the user's position.
        self.burn_in = None
    
    def load_position(self, window):
        """Load window position from settings and apply it."""
        position = self.settings_manager.get_setting('window_position', (100, 100))
        try:
            x, y = int(position[0]), int(position[1])
        except (TypeError, ValueError, IndexError):
            x, y = 100, 100

        # The saved position may be on a monitor that is no longer connected;
        # a dwell-only user could not drag an off-screen toolbar back.
        size = window.size()
        x, y = clamp_window_position(x, y, size.width(), size.height())
        window.move(x, y)
    
    def save_position(self, window):
        """Save current window position to settings."""
        if self.burn_in is not None:
            pos = self.burn_in.user_position()
            position = (pos.x(), pos.y())
        else:
            position = (window.x(), window.y())
        self.settings_manager.set_setting('window_position', position)
        self.settings_manager.save_settings()
    
    def start_drag(self, event, window):
        """Start window drag operation."""
        # Mark that we're dragging
        self.is_dragging = True
        
        # Store initial positions
        self.drag_start_position = event.globalPosition().toPoint()
        self.window_start_position = window.pos()
        
        # Set mouse tracking on the window
        window.setMouseTracking(True)
        
        # Remember original event handlers
        if not hasattr(window, 'original_mouseMoveEvent'):
            window.original_mouseMoveEvent = window.mouseMoveEvent
        if not hasattr(window, 'original_mouseReleaseEvent'):
            window.original_mouseReleaseEvent = window.mouseReleaseEvent
        
        # Capture mouse events - using lambda to pass window reference
        window.mouseMoveEvent = lambda e: self.update_drag_position(e, window)
        window.mouseReleaseEvent = lambda e: self.stop_drag(e, window)
    
    def update_drag_position(self, event, window):
        """Update window position during drag."""
        if not self.is_dragging:
            return

        # The toolbar may only move while the mouse button is really held.
        # If the release never reached us (it can be swallowed when another
        # window appears under the cursor mid-click), the drag would stay
        # "on" and the toolbar would follow the cursor on every hover.
        if not (event.buttons() & Qt.MouseButton.LeftButton):
            logger.debug("Drag ended without a release event; stopping it")
            self.stop_drag(event, window)
            return
            
        # Calculate movement delta
        # In PyQt6, need to use globalPosition().toPoint() to get QPoint
        current_pos = event.globalPosition().toPoint()
        delta = current_pos - self.drag_start_position
        
        # Calculate new position (QPoint + QPoint = QPoint)
        new_position = self.window_start_position + delta
        
        # Apply boundary checking to keep window within screen bounds
        bounded_position = self._ensure_position_in_bounds(new_position, window)
        
        # Move the window
        window.move(bounded_position)
    
    def _ensure_position_in_bounds(self, position, window):
        """Keep the window on a real screen (the one its centre is on or nearest to)."""
        try:
            size = window.size()
            x, y = clamp_window_position(position.x(), position.y(), size.width(), size.height())
            return QPoint(x, y)
        except Exception:
            logger.exception("Could not constrain the window position")
            return position
    
    def stop_drag(self, event, window):
        """Stop the drag operation when mouse is released."""
        if not self.is_dragging:
            return
            
        # Reset drag flag
        self.is_dragging = False
        
        # Reset mouse tracking
        window.setMouseTracking(False)
        
        # Reset event handlers to original ones
        if hasattr(window, 'original_mouseMoveEvent'):
            window.mouseMoveEvent = window.original_mouseMoveEvent
        if hasattr(window, 'original_mouseReleaseEvent'):
            window.mouseReleaseEvent = window.original_mouseReleaseEvent
        
        # Save the new position
        self.save_position(window)
    
    def center_window(self, window):
        """Center a window on the screen."""
        center_window(window)