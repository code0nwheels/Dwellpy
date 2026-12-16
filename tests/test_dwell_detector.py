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



def _fire_times(detector, clock, samples, tick=0.1):
    """Feed samples one tick apart; return the times dwells fired, from the start."""
    start = clock.now
    fired_at = []
    for position in samples:
        detector.add_position(position)
        fired, _ = detector.check_dwell()
        if fired:
            fired_at.append(clock.now - start)
        clock.advance(tick)
    return fired_at


# Dwell times and gaps below sit between ticks (0.25, 0.65 ...) so float
# rounding of the fake clock cannot move a firing to a neighbouring tick.

def test_leaving_and_returning_cannot_double_click():
    # Regression: with a short dwell, a cursor that jumped out of the radius
    # and settled back fired a second click ~0.4 s after the first. Windows
    # read the pair as a double-click and maximized the window under a
    # title-bar click. Two dwells must stay further apart than the
    # double-click time.
    clock = FakeClock()
    detector = DwellDetector(radius=13, dwell_time=0.25, clock=clock, min_gap=0.65)

    samples = [(500, 20)] * 4            # rest: fires at 0.3 s
    samples += [(514, 20), (507, 20)]    # twitch out of the radius and back
    samples += [(500, 20)] * 12          # rest on the same spot again

    fired_at = _fire_times(detector, clock, samples)

    assert fired_at == [pytest.approx(0.3), pytest.approx(1.0)]


def test_without_a_gap_the_same_movement_fires_early():
    # Documents what the gap protects against
    clock = FakeClock()
    detector = DwellDetector(radius=13, dwell_time=0.25, clock=clock, min_gap=0)

    samples = [(500, 20)] * 4 + [(514, 20), (507, 20)] + [(500, 20)] * 12

    fired_at = _fire_times(detector, clock, samples)

    assert fired_at == [pytest.approx(0.3), pytest.approx(0.7)]


def test_gap_does_not_delay_a_dwell_that_is_already_late_enough():
    clock = FakeClock()
    detector = DwellDetector(radius=5, dwell_time=0.25, clock=clock, min_gap=0.65)

    # rest, travel for 0.5 s, rest again from 0.9 s
    samples = [(0, 0)] * 4 + [(100 * i, 0) for i in range(1, 6)] + [(600, 0)] * 10

    fired_at = _fire_times(detector, clock, samples)

    assert fired_at == [pytest.approx(0.3), pytest.approx(1.2)]
