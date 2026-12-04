"""Tests for the OLED burn-in protection: pixel orbit, idle dim, colour drift."""

import pytest
from PyQt6.QtCore import QPoint
from PyQt6.QtWidgets import QMainWindow

from dwellpy.config.constants import DEFAULT_SETTINGS
from dwellpy.managers.window_manager import WindowManager
from dwellpy.ui import theme
from dwellpy.ui.burn_in import BurnInController, orbit_offset


class FakeSettings:
    def __init__(self, **overrides):
        self.values = dict(DEFAULT_SETTINGS, **overrides)
        self.saved = []

    def get_setting(self, key, default=None):
        return self.values.get(key, default)

    def set_setting(self, key, value):
        self.values[key] = value
        self.saved.append((key, value))

    def save_settings(self):
        pass


class FakeDetector:
    is_pending = False


class FakeUI:
    """The parts of DwellClickerUI the controller uses."""

    def __init__(self, window, settings):
        self.window = window
        self.settings_manager = settings
        self.window_manager = WindowManager(settings)
        self.dwell_detector = FakeDetector()
        self.is_cursor_over_window = False
        self.opacity_refreshes = 0
        self.theme_applies = []

    def refresh_window_opacity(self):
        self.opacity_refreshes += 1

    def apply_theme(self, reload_icons=True):
        self.theme_applies.append(reload_icons)


@pytest.fixture
def make(qtbot, monkeypatch):
    # One large screen, so clamping never interferes with the arithmetic
    monkeypatch.setattr("dwellpy.ui.burn_in.clamp_window_position", lambda x, y, w, h: (x, y))
    monkeypatch.setattr("dwellpy.managers.window_manager.clamp_window_position", lambda x, y, w, h: (x, y))

    def build(**settings):
        window = QMainWindow()
        qtbot.addWidget(window)
        window.resize(300, 60)
        window.move(100, 100)
        ui = FakeUI(window, FakeSettings(**settings))
        controller = BurnInController(ui, clock=lambda: 1000.0)
        ui.window_manager.burn_in = controller
        controller.apply_settings()
        return ui, controller
    return build


# ----- orbit -----

def test_orbit_offsets_stay_within_the_orbit_distance():
    for px in range(1, 9):
        points = {orbit_offset(step, px) for step in range(16)}
        assert all(abs(dx) <= px - 1 and abs(dy) <= px - 1 for dx, dy in points)
        if px > 1:
            assert len(points) > 1


def test_orbit_moves_around_the_anchor_and_never_saves(make):
    ui, burn_in = make(burnin_orbit_enabled=True, burnin_orbit_px=5)
    seen = set()
    for _ in range(16):
        burn_in.orbit_step()
        pos = ui.window.pos()
        seen.add((pos.x(), pos.y()))
        assert abs(pos.x() - 100) <= 4 and abs(pos.y() - 100) <= 4
    assert len(seen) > 4
    assert ui.settings_manager.saved == []


@pytest.mark.parametrize("pause", ["hover", "drag", "dwell"])
def test_orbit_never_moves_a_target_that_is_in_use(make, pause):
    ui, burn_in = make(burnin_orbit_enabled=True, burnin_orbit_px=8)
    if pause == "hover":
        ui.is_cursor_over_window = True
    elif pause == "drag":
        ui.window_manager.is_dragging = True
    else:
        ui.dwell_detector.is_pending = True

    for _ in range(16):
        burn_in.orbit_step()

    assert ui.window.pos() == QPoint(100, 100)


def test_disabled_orbit_does_nothing_and_turning_it_off_goes_home(make):
    ui, burn_in = make(burnin_orbit_enabled=False)
    burn_in.orbit_step()
    assert ui.window.pos() == QPoint(100, 100)

    ui.settings_manager.values['burnin_orbit_enabled'] = True
    burn_in.apply_settings()
    burn_in.orbit_step()
    burn_in.orbit_step()
    ui.settings_manager.values['burnin_orbit_enabled'] = False
    burn_in.apply_settings()

    assert ui.window.pos() == QPoint(100, 100)
    assert not burn_in.orbit_timer.isActive()


def test_saving_the_position_saves_the_anchor_not_the_shifted_position(make):
    ui, burn_in = make(burnin_orbit_enabled=True, burnin_orbit_px=8)
    burn_in.orbit_step()
    assert burn_in.offset != (0, 0)

    ui.window_manager.save_position(ui.window)

    assert ui.settings_manager.saved == [('window_position', (100, 100))]


def test_moving_the_toolbar_makes_that_the_new_home(make):
    ui, burn_in = make(burnin_orbit_enabled=True, burnin_orbit_px=8)
    burn_in.orbit_step()

    ui.window.move(400, 300)  # e.g. dragged with MOVE
    burn_in.orbit_step()

    pos = ui.window.pos()
    assert abs(pos.x() - 400) <= 7 and abs(pos.y() - 300) <= 7
    assert burn_in.user_position() == QPoint(400, 300)


def test_orbit_offset_does_not_accumulate(make):
    ui, burn_in = make(burnin_orbit_enabled=True, burnin_orbit_px=8)
    for _ in range(100):
        burn_in.orbit_step()
        burn_in.reset_offset()   # what contraction does before resizing
    assert ui.window.pos() == QPoint(100, 100)


def test_orbit_stays_on_screen(make, monkeypatch):
    # The screen ends at x=103: the orbit must be trimmed, not pushed off
    monkeypatch.setattr("dwellpy.ui.burn_in.clamp_window_position",
                        lambda x, y, w, h: (min(x, 103), y))
    ui, burn_in = make(burnin_orbit_enabled=True, burnin_orbit_px=8)
    for _ in range(16):
        burn_in.orbit_step()
        assert ui.window.pos().x() <= 103
    burn_in.reset_offset()
    assert ui.window.pos() == QPoint(100, 100)


# ----- dim -----

def test_dims_after_the_pointer_has_been_away(make):
    ui, burn_in = make(burnin_dim_enabled=True, burnin_dim_after_secs=7, burnin_dim_opacity=25)
    burn_in.pointer_left()

    assert burn_in.dim_timer.isActive()
    assert burn_in.dim_timer.interval() == 7000
    burn_in.dim_timer.timeout.emit()

    assert burn_in.is_dimmed
    assert burn_in.away_opacity_cap() == pytest.approx(0.25)


def test_pointer_entering_undims_at_once(make):
    ui, burn_in = make(burnin_dim_enabled=True)
    burn_in.pointer_left()
    burn_in.dim_timer.timeout.emit()

    ui.is_cursor_over_window = True
    burn_in.pointer_entered()

    assert not burn_in.is_dimmed
    assert not burn_in.dim_timer.isActive()
    assert burn_in.away_opacity_cap() == 1.0


def test_never_dims_while_the_pointer_is_over_the_toolbar(make):
    ui, burn_in = make(burnin_dim_enabled=True)
    ui.is_cursor_over_window = True
    burn_in.dim_timer.timeout.emit()
    assert not burn_in.is_dimmed


def test_dim_never_goes_below_the_floor(make):
    ui, burn_in = make(burnin_dim_enabled=True, burnin_dim_opacity=1)
    burn_in.pointer_left()
    burn_in.dim_timer.timeout.emit()
    assert burn_in.away_opacity_cap() >= 0.05


def test_dim_disabled_leaves_opacity_alone(make):
    ui, burn_in = make(burnin_dim_enabled=False)
    burn_in.pointer_left()
    assert not burn_in.dim_timer.isActive()
    burn_in.dim_timer.timeout.emit()
    assert burn_in.away_opacity_cap() == 1.0


def test_turning_dim_off_while_dimmed_restores_the_toolbar(make):
    ui, burn_in = make(burnin_dim_enabled=True)
    burn_in.pointer_left()
    burn_in.dim_timer.timeout.emit()
    refreshes = ui.opacity_refreshes

    ui.settings_manager.values['burnin_dim_enabled'] = False
    burn_in.apply_settings()

    assert not burn_in.is_dimmed
    assert ui.opacity_refreshes > refreshes


# ----- drift -----

def test_drift_restyles_without_reloading_icons_and_switches_off_cleanly(make):
    ui, burn_in = make(burnin_drift_enabled=True)
    assert burn_in.drift_timer.isActive()
    assert ui.theme_applies == [False]
    assert theme.current() != theme.DARK

    ui.settings_manager.values['burnin_drift_enabled'] = False
    burn_in.apply_settings()

    assert theme.current() is theme.DARK
    assert not burn_in.drift_timer.isActive()
