"""Input manager for the Dwellpy application."""

import logging
import time

from PyQt6.QtCore import QTimer

from ..utils.coordinate_manager import get_cursor_position_tuple

logger = logging.getLogger(__name__)


class InputManager:
    """
    Polls the cursor position on the GUI thread and feeds it to the rest of
    the application.

    The timer always ticks at the normal interval so cursor movement is
    noticed promptly. When the cursor has been still for a while *and* no
    dwell is being timed, the manager goes idle: it keeps sampling, but only
    notifies listeners once per idle interval to save work.
    """

    def __init__(self, position_source=get_cursor_position_tuple, clock=time.monotonic):
        self.on_position_update = None
        self.ui_manager = None
        # Optional callable returning True when it is safe to go idle
        # (i.e. no dwell is currently being timed).
        self.can_idle = None

        self._position_source = position_source
        self._clock = clock

        # Adaptive polling state
        self.idle_count = 0
        self.last_processed_position = None
        self._last_notify_time = None
        self.normal_interval = 100  # ms
        self.idle_interval = 500    # ms
        self.idle_threshold = 10    # unchanged ticks before going idle

        # Timer on the GUI thread; QCursor must only be read from there.
        self.processing_timer = QTimer()
        self.processing_timer.setInterval(self.normal_interval)
        self.processing_timer.timeout.connect(self._tick)

    def _tick(self):
        """Sample the cursor and notify listeners. Runs on the GUI thread."""
        try:
            position = self._position_source()
        except Exception:
            logger.exception("Could not read the cursor position")
            return
        if position is None:
            return

        now = self._clock()

        if position != self.last_processed_position:
            self.idle_count = 0
        else:
            self.idle_count += 1
        self.last_processed_position = position

        if self.is_idle() and self._last_notify_time is not None:
            # Idle: only notify once per idle interval
            if (now - self._last_notify_time) * 1000 < self.idle_interval:
                return
        self._last_notify_time = now

        # Notify the dwell detector
        if self.on_position_update:
            self.on_position_update(position)

        # Notify the UI manager for widget updates
        if self.ui_manager:
            self.ui_manager.update_movement_detection(position)
            self.ui_manager.update_scroll_widget_position(position)
            self.ui_manager.update_menu_widget_position(position)

    def start(self):
        """Start polling."""
        self.processing_timer.start()

    def stop(self):
        """Stop polling."""
        self.processing_timer.stop()

    def configure_adaptive_polling(self, normal_interval=100, idle_interval=500, idle_threshold=10):
        """
        Configure the adaptive polling parameters.

        Args:
            normal_interval (int): Sampling interval in milliseconds
            idle_interval (int): Notification interval in milliseconds while idle
            idle_threshold (int): Unchanged samples before going idle
        """
        self.normal_interval = max(10, int(normal_interval))
        self.idle_interval = max(self.normal_interval, int(idle_interval))
        self.idle_threshold = max(1, int(idle_threshold))
        self.processing_timer.setInterval(self.normal_interval)

    def is_idle(self):
        """
        True when the cursor has been still long enough and nothing is
        waiting on timely updates.
        """
        if self.idle_count < self.idle_threshold:
            return False
        if self.can_idle is not None:
            try:
                return bool(self.can_idle())
            except Exception:
                logger.exception("can_idle callback failed")
                return False
        return True
