"""OLED burn-in protection for the toolbar, modelled on RustyKeys.

- Pixel orbit: now and then the toolbar shifts a few pixels around a small
  circle, so its edges don't sit on the same pixels all day.
- Dim when idle: after the cursor has been away for a while the toolbar fades
  to a set opacity, and comes back the moment the cursor enters it.
- Colour drift: outline and accent colours slowly wander (see theme.drifted).

Dwell users aim at the toolbar with the pointer, so the orbit never moves it
while the cursor is over it, while it is being dragged, or while a dwell is
in progress, and the dim never goes below BURNIN_DIM_OPACITY_MIN.

The orbit offset is never saved: the controller keeps an anchor (the user's
position) and the window manager saves that instead of the shifted position.
"""

import logging
import math
import random
import time

from PyQt6.QtCore import QPoint, QTimer

from . import theme
from ..config.constants import BURNIN_DIM_OPACITY_MIN
from ..utils.screen_geometry import clamp_window_position

logger = logging.getLogger(__name__)

ORBIT_POINTS = 16          # points round the circle, so both axes see every offset
DRIFT_INTERVAL_MS = 20_000


def orbit_offset(step: int, orbit_px: int):
    """(dx, dy) for a step of the orbit: a circle of radius orbit_px - 1."""
    angle = (step % ORBIT_POINTS) * (2 * math.pi / ORBIT_POINTS)
    radius = max(0, orbit_px - 1)
    return round(math.cos(angle) * radius), round(math.sin(angle) * radius)


class BurnInController:
    """Runs the orbit, dim and drift for a DwellClickerUI."""

    def __init__(self, ui, clock=time.monotonic):
        self.ui = ui
        self._clock = clock
        self._drift_epoch = clock() - random.uniform(0, theme.DRIFT_HUE_PERIOD)

        self._anchor = None          # QPoint: where the user put the toolbar
        self._offset = (0, 0)        # orbit offset currently applied
        self._step = random.randrange(ORBIT_POINTS)
        self._dimmed = False

        self.orbit_enabled = False
        self.orbit_px = 3
        self.dim_enabled = False
        self.dim_opacity = 0.3
        self.drift_enabled = False

        self.orbit_timer = QTimer()
        self.orbit_timer.timeout.connect(self.orbit_step)
        self.dim_timer = QTimer()
        self.dim_timer.setSingleShot(True)
        self.dim_timer.timeout.connect(self._dim)
        self.drift_timer = QTimer()
        self.drift_timer.timeout.connect(self.drift_step)

    # ----- settings -----

    def apply_settings(self):
        settings = self.ui.settings_manager
        if settings is None:
            return
        get = settings.get_setting

        self.orbit_enabled = bool(get('burnin_orbit_enabled', False))
        self.orbit_px = int(get('burnin_orbit_px', 3))
        if self.orbit_enabled:
            self.orbit_timer.start(int(get('burnin_orbit_secs', 60)) * 1000)
        else:
            self.orbit_timer.stop()
            self.reset_offset()

        self.dim_enabled = bool(get('burnin_dim_enabled', False))
        self.dim_opacity = max(BURNIN_DIM_OPACITY_MIN, int(get('burnin_dim_opacity', 15))) / 100.0
        self.dim_timer.setInterval(int(get('burnin_dim_after_secs', 30)) * 1000)
        if not self.dim_enabled:
            self.dim_timer.stop()
            self._undim()
        elif self._dimmed:
            self.ui.refresh_window_opacity()   # new dim level
        elif not self.ui.is_cursor_over_window:
            self.dim_timer.start()

        drift = bool(get('burnin_drift_enabled', False))
        if drift != self.drift_enabled:
            self.drift_enabled = drift
            if drift:
                self.drift_timer.start(DRIFT_INTERVAL_MS)
                self.drift_step()
            else:
                self.drift_timer.stop()
                theme.set_drift(None)
                self.ui.apply_theme(reload_icons=False)

    def stop(self):
        """Stop all timers and put the toolbar back where the user left it."""
        self.orbit_timer.stop()
        self.dim_timer.stop()
        self.drift_timer.stop()
        self.reset_offset()

    # ----- orbit -----

    def _sync_anchor(self):
        """Adopt the window's position as the anchor if something else moved it."""
        pos = self.ui.window.pos()
        if self._anchor is None:
            self._anchor = QPoint(pos.x() - self._offset[0], pos.y() - self._offset[1])
            return
        expected = QPoint(self._anchor.x() + self._offset[0], self._anchor.y() + self._offset[1])
        if pos != expected:
            # Dragged, contracted or otherwise moved: that is the new home
            self._anchor = QPoint(pos)
            self._offset = (0, 0)

    def _orbit_paused(self):
        ui = self.ui
        if ui.is_cursor_over_window:
            return True        # never move a target under the pointer
        if ui.window_manager.is_dragging:
            return True
        detector = getattr(ui, 'dwell_detector', None)
        if detector is not None and getattr(detector, 'is_pending', False):
            return True
        return False

    def orbit_step(self):
        """Advance the orbit by one point (called by the orbit timer)."""
        if not self.orbit_enabled or self._orbit_paused():
            return
        self._sync_anchor()
        self._step += 1
        self._move_to(orbit_offset(self._step, self.orbit_px))

    def _move_to(self, offset):
        window = self.ui.window
        size = window.size()
        x, y = clamp_window_position(self._anchor.x() + offset[0], self._anchor.y() + offset[1],
                                     size.width(), size.height())
        window.move(x, y)
        # Record what was really applied (clamping near a screen edge may trim it)
        self._offset = (x - self._anchor.x(), y - self._anchor.y())

    def reset_offset(self):
        """Move the toolbar back onto its anchor (before contracting, on exit...)."""
        if self._anchor is None or self._offset == (0, 0):
            return
        self._sync_anchor()
        if self._offset != (0, 0):
            self.ui.window.move(self._anchor)
            self._offset = (0, 0)

    def user_position(self):
        """The position the user chose, without any orbit offset."""
        self._sync_anchor()
        return QPoint(self._anchor)

    @property
    def offset(self):
        return self._offset

    # ----- dim -----

    def pointer_entered(self):
        self.dim_timer.stop()
        self._dimmed = False

    def pointer_left(self):
        if self.dim_enabled:
            self.dim_timer.start()

    def _dim(self):
        if not self.dim_enabled or self.ui.is_cursor_over_window:
            return
        self._dimmed = True
        self.ui.refresh_window_opacity()

    def _undim(self):
        if self._dimmed:
            self._dimmed = False
            self.ui.refresh_window_opacity()

    @property
    def is_dimmed(self):
        return self._dimmed

    def away_opacity_cap(self):
        """Highest opacity allowed while the cursor is away (1.0 when not dimmed)."""
        return self.dim_opacity if self._dimmed else 1.0

    # ----- drift -----

    def drift_step(self):
        if not self.drift_enabled:
            return
        theme.set_drift(self._clock() - self._drift_epoch)
        self.ui.apply_theme(reload_icons=False)
