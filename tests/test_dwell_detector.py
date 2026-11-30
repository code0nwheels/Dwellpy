"""Tests for the time-based dwell detector."""

import pytest

from dwellpy.core.dwell_algorithm import DwellDetector


class FakeClock:
    def __init__(self):
        self.now = 100.0

    def __call__(self):
        return self.now

    def advance(self, seconds):
        self.now += seconds


def run_still(detector, clock, position, tick, max_time=30.0):
    """Feed a motionless cursor at a fixed tick; return seconds until the dwell fires."""
    start = clock.now
    detector.add_position(position)
    while clock.now - start < max_time:
        fired, where = detector.check_dwell()
        if fired:
            assert where == position
            return clock.now - start
        clock.advance(tick)
        detector.add_position(position)
    return None


@pytest.mark.parametrize("dwell_time", [0.1, 0.3, 0.7, 1.0, 1.9, 2.0])
@pytest.mark.parametrize("tick", [0.02, 0.1, 0.5])
def test_dwell_fires_at_configured_time_regardless_of_tick(dwell_time, tick):
    clock = FakeClock()
    detector = DwellDetector(radius=5, dwell_time=dwell_time, clock=clock)

    elapsed = run_still(detector, clock, (200, 200), tick)

    assert elapsed is not None
    # Never early, and late by less than one tick
    assert dwell_time - 1e-9 <= elapsed < dwell_time + tick + 1e-9


def test_movement_restarts_the_dwell():
    clock = FakeClock()
    detector = DwellDetector(radius=5, dwell_time=1.0, clock=clock)

    detector.add_position((0, 0))
    clock.advance(0.9)
    detector.add_position((50, 0))          # real movement just before firing
    assert detector.check_dwell() == (False, None)
    clock.advance(0.9)
    detector.add_position((50, 0))
    assert detector.check_dwell() == (False, None)
    clock.advance(0.2)
    detector.add_position((50, 0))
    assert detector.check_dwell() == (True, (50, 0))


def test_small_jitter_does_not_restart_the_dwell():
    clock = FakeClock()
    detector = DwellDetector(radius=5, dwell_time=1.0, clock=clock)

    for i in range(11):
        detector.add_position((100 + (i % 2) * 3, 100))   # 3px wobble, under the limit
        clock.advance(0.1)

    fired, _ = detector.check_dwell()
    assert fired


def test_does_not_refire_until_cursor_leaves():
    clock = FakeClock()
    detector = DwellDetector(radius=5, dwell_time=0.5, clock=clock)

    assert run_still(detector, clock, (10, 10), 0.1) is not None
    assert detector.waiting_for_exit

    # Staying put, however long, must not click again
    assert run_still(detector, clock, (10, 10), 0.1, max_time=5.0) is None

    # Leave, then rest elsewhere: fires again after a full dwell time
    detector.add_position((300, 300))
    assert not detector.waiting_for_exit
    elapsed = run_still(detector, clock, (300, 300), 0.1)
    assert elapsed == pytest.approx(0.5, abs=0.11)


def test_dwell_time_change_takes_effect_immediately():
    clock = FakeClock()
    detector = DwellDetector(radius=5, dwell_time=5.0, clock=clock)

    detector.add_position((0, 0))
    clock.advance(1.0)
    detector.dwell_time = 0.5
    assert detector.check_dwell() == (True, (0, 0))


def test_is_pending_tracks_an_in_progress_dwell():
    clock = FakeClock()
    detector = DwellDetector(radius=5, dwell_time=1.0, clock=clock)
    assert not detector.is_pending

    detector.add_position((0, 0))
    assert detector.is_pending

    clock.advance(1.0)
    assert detector.check_dwell()[0]
    assert not detector.is_pending


def test_reset_clears_state():
    clock = FakeClock()
    detector = DwellDetector(radius=5, dwell_time=0.5, clock=clock)
    run_still(detector, clock, (10, 10), 0.1)

    detector.reset()

    assert detector.last_position is None
    assert not detector.waiting_for_exit
    assert detector.check_dwell() == (False, None)
