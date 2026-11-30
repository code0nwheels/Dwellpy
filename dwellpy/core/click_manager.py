"""Synthetic mouse clicks for dwell actions."""

import logging
import time

from pynput.mouse import Button, Controller

from ..utils.coordinate_manager import get_cursor_position_tuple

logger = logging.getLogger(__name__)

# Guards against two clicks landing back to back. Deliberately short: the
# dwell detector already requires the cursor to leave a spot before it can
# fire again, and a longer gate silently swallowed quick, intended dwells.
DEFAULT_MIN_CLICK_INTERVAL = 0.1


class ClickManager:
    """Click manager that handles mouse clicks using pynput for cross-platform support."""

    def __init__(self, min_click_interval=DEFAULT_MIN_CLICK_INTERVAL, mouse=None, clock=time.monotonic):
        self.min_click_interval = min_click_interval
        self._clock = clock
        self.last_click_time = None

        # pynput mouse controller (injectable for tests)
        self.mouse = mouse if mouse is not None else Controller()

        # Click feedback manager - will be set by main application
        self.feedback_manager = None

        # True while we are holding the left button down for a dwell drag
        self.left_button_held = False

    def _show_feedback(self, click_type):
        """Show the visible-click circle at the cursor.

        Uses Qt logical coordinates (what the feedback widget's move() expects),
        not pynput's, which are physical pixels on scaled Windows/X11 displays.
        Feedback is cosmetic: a failure here must never fail the click itself.
        """
        if not self.feedback_manager:
            return
        try:
            self.feedback_manager.show_feedback(get_cursor_position_tuple(), click_type)
        except Exception:
            logger.exception("Could not show click feedback")

    def can_click(self):
        """
        Check if a click can be performed based on time interval only.
        The dwell algorithm handles position-based click prevention.
        """
        if self.last_click_time is None:
            return True
        return self._clock() - self.last_click_time >= self.min_click_interval

    def _click(self, button, count, feedback_type):
        """Perform a click at the current cursor position. Returns True on success."""
        if not self.can_click():
            logger.debug("Skipped %s click: too soon after the previous one", feedback_type)
            return False
        try:
            self.mouse.click(button, count)
        except Exception:
            logger.exception("Failed to perform %s click", feedback_type)
            return False
        self.last_click_time = self._clock()
        self._show_feedback(feedback_type)
        return True

    def perform_left_click(self, position=None):
        """Perform a left mouse click at the current mouse position."""
        return self._click(Button.left, 1, 'left')

    def perform_right_click(self, position=None):
        """Perform a right mouse click without moving cursor."""
        return self._click(Button.right, 1, 'right')

    def perform_double_click(self, position=None):
        """Perform a double click without moving cursor."""
        return self._click(Button.left, 2, 'double')

    def perform_middle_click(self, position=None):
        """Perform a middle mouse click without moving cursor."""
        return self._click(Button.middle, 1, 'middle')

    def mouse_down(self):
        """Press and hold the left mouse button."""
        try:
            self.mouse.press(Button.left)
        except Exception:
            logger.exception("Failed to press the left mouse button")
            return False
        self.left_button_held = True
        self.last_click_time = self._clock()
        self._show_feedback('drag_down')
        return True

    def mouse_up(self):
        """Release the left mouse button."""
        try:
            self.mouse.release(Button.left)
        except Exception:
            logger.exception("Failed to release the left mouse button")
            return False
        self.left_button_held = False
        self._show_feedback('drag_up')
        return True

    def release_if_held(self):
        """Release the left button if a dwell drag left it pressed.

        Safety net for paths that abandon a drag (mode change, turning the
        clicker off, exiting) so the system is never left with the button stuck down.
        """
        if not self.left_button_held:
            return False
        return self.mouse_up()
