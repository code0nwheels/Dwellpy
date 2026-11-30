"""Tests for cursor polling and its idle behaviour."""

from dwellpy.core.dwell_algorithm import DwellDetector
from dwellpy.core.input_manager import InputManager


class FakeClock:
    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now


def make_manager(qapp, clock, position):
    manager = InputManager(position_source=lambda: position[0], clock=clock)
    seen = []
    manager.on_position_update = seen.append
    return manager, seen


def tick(manager, clock, times=1, step=0.1):
    for _ in range(times):
        manager._tick()
        clock.now += step


def test_notifies_every_tick_while_cursor_moves(qapp):
    clock, position = FakeClock(), [(0, 0)]
    manager, seen = make_manager(qapp, clock, position)

    for i in range(5):
        position[0] = (i * 20, 0)
        tick(manager, clock)

    assert len(seen) == 5


def test_goes_idle_when_still_and_nothing_pending(qapp):
    clock, position = FakeClock(), [(5, 5)]
    manager, seen = make_manager(qapp, clock, position)
    manager.can_idle = lambda: True

    tick(manager, clock, times=60)           # 6 seconds of stillness

    assert manager.is_idle()
    # ~1 s at full rate, then one notification per 500 ms
    assert 15 <= len(seen) <= 25


def test_never_idles_while_a_dwell_is_pending(qapp):
    clock, position = FakeClock(), [(5, 5)]
    manager, seen = make_manager(qapp, clock, position)
    manager.can_idle = lambda: False

    tick(manager, clock, times=60)

    assert not manager.is_idle()
    assert len(seen) == 60


def test_movement_is_noticed_on_the_next_tick_when_idle(qapp):
    clock, position = FakeClock(), [(5, 5)]
    manager, seen = make_manager(qapp, clock, position)
    manager.can_idle = lambda: True
    tick(manager, clock, times=40)
    assert manager.is_idle()

    position[0] = (400, 400)
    before = len(seen)
    tick(manager, clock)

    assert len(seen) == before + 1 and seen[-1] == (400, 400)


def test_long_dwell_fires_on_time_with_real_wiring(qapp):
    """Regression: idle polling used to stretch a 2.0 s dwell to ~6.5 s."""
    clock, position = FakeClock(), [(50, 50)]
    detector = DwellDetector(radius=5, dwell_time=2.0, clock=clock)
    manager = InputManager(position_source=lambda: position[0], clock=clock)
    manager.can_idle = lambda: not detector.is_pending
    fired_at = []

    def on_position(pos):
        detector.add_position(pos)
        if detector.check_dwell()[0]:
            fired_at.append(clock.now)

    manager.on_position_update = on_position
    tick(manager, clock, times=100)

    assert len(fired_at) == 1
    assert 2.0 <= fired_at[0] <= 2.2
