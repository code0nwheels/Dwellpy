"""Dwell detection: fire when the cursor rests in one place long enough."""

import time


class DwellDetector:
    """
    Detects when the mouse cursor stays still for a configured time.

    Timing is measured with a monotonic clock, so the dwell time is the
    same no matter how often (or how irregularly) positions are fed in.

    "Still" is judged sample to sample: the dwell restarts only when the
    cursor moves ``move_limit`` pixels or more (on either axis) between two
    consecutive samples. This is deliberately tolerant of slow drift and
    tremor, which matters for the people this tool is built for.
    """

    def __init__(self, radius=5, dwell_time=1.0, clock=time.monotonic):
        # Configuration (both may be reassigned at any time by settings)
        self.move_limit = radius      # Movement (px) that restarts the dwell
        self.dwell_time = dwell_time  # Seconds the cursor must rest

        self._clock = clock

        # State
        self.last_position = None     # Most recent sample
        self._dwell_started = None    # Clock time the current rest began
        self.waiting_for_exit = False # After a dwell fires: cursor must leave first
        self.last_dwell_point = None  # Where the last dwell fired

    def reset(self):
        """Forget all tracking state (e.g. when the clicker is switched off)."""
        self.last_position = None
        self._dwell_started = None
        self.waiting_for_exit = False
        self.last_dwell_point = None

    def _moved(self, position, reference):
        """True if position is move_limit or more away from reference on either axis."""
        dx = abs(position[0] - reference[0])
        dy = abs(position[1] - reference[1])
        return dx >= self.move_limit or dy >= self.move_limit

    def add_position(self, position):
        """
        Process a new cursor sample.

        Args:
            position: Tuple (x, y) representing cursor position
        """
        now = self._clock()

        # After a dwell has fired, nothing counts until the cursor has left
        # the spot. This prevents repeated clicks in the same place.
        if self.waiting_for_exit and self.last_dwell_point is not None:
            if self._moved(position, self.last_dwell_point):
                self.waiting_for_exit = False
                self.last_dwell_point = None
                # Start timing afresh from where the cursor is now
                self.last_position = position
                self._dwell_started = now
            return

        if self.last_position is None or self._moved(position, self.last_position):
            # First sample, or real movement: (re)start the dwell timer
            self._dwell_started = now

        self.last_position = position

    def check_dwell(self):
        """
        Check if the cursor has rested long enough to trigger an action.

        Returns:
            tuple: (is_dwelling, position)
                - is_dwelling: True if the dwell time was reached
                - position: The position where dwelling occurred, or None
        """
        if self.last_position is None or self.waiting_for_exit or self._dwell_started is None:
            return False, None

        if self._clock() - self._dwell_started >= self.dwell_time:
            # Require the cursor to leave before another dwell can fire
            self.waiting_for_exit = True
            self.last_dwell_point = self.last_position
            self._dwell_started = None
            return True, self.last_position

        return False, None

    @property
    def is_pending(self):
        """True while a dwell is being timed (the cursor is resting, not yet fired)."""
        return self._dwell_started is not None and not self.waiting_for_exit
