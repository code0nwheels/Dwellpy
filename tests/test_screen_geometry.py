"""Tests for multi-monitor window placement."""

from dwellpy.utils.screen_geometry import clamp_to_screens, pick_screen

PRIMARY = (0, 0, 1920, 1080)
# A smaller monitor to the right, top-aligned: the area below it is a dead zone
SECOND = (1920, 0, 1280, 720)
# A monitor to the left has negative coordinates
LEFT = (-1600, 0, 1600, 900)


def test_position_already_on_screen_is_unchanged():
    assert clamp_to_screens(100, 100, 300, 60, [PRIMARY, SECOND]) == (100, 100)


def test_saved_position_on_a_disconnected_monitor_comes_back():
    # Saved while on SECOND, which has since been unplugged
    assert clamp_to_screens(2500, 300, 300, 60, [PRIMARY]) == (1620, 300)


def test_far_off_screen_position_is_recovered():
    x, y = clamp_to_screens(-5000, 9000, 300, 60, [PRIMARY])
    assert (x, y) == (0, 1020)


def test_dead_zone_below_smaller_monitor_is_not_allowed():
    # Inside the bounding box of both screens, but covered by neither
    x, y = clamp_to_screens(2400, 900, 300, 60, [PRIMARY, SECOND])

    assert 1920 <= x <= 1920 + 1280 - 300
    assert 0 <= y <= 720 - 60


def test_negative_coordinates_are_valid_positions():
    assert clamp_to_screens(-800, 400, 300, 60, [PRIMARY, LEFT]) == (-800, 400)


def test_window_straddling_two_screens_goes_to_the_one_holding_its_centre():
    x, _ = clamp_to_screens(1900, 100, 300, 60, [PRIMARY, SECOND])
    assert x == 1920                       # centre (2050) is on SECOND


def test_window_larger_than_screen_keeps_top_left_visible():
    assert clamp_to_screens(500, 500, 5000, 3000, [PRIMARY]) == (0, 0)


def test_no_screens_leaves_position_alone():
    assert clamp_to_screens(10, 20, 300, 60, []) == (10, 20)
    assert pick_screen(0, 0, []) is None
