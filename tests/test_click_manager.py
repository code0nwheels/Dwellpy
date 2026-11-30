"""Tests for synthetic clicks (using a fake mouse - nothing is really clicked)."""

from pynput.mouse import Button

from dwellpy.core.click_manager import ClickManager


class FakeMouse:
    def __init__(self, fail=False):
        self.events = []
        self.fail = fail

    def click(self, button, count=1):
        if self.fail:
            raise RuntimeError("no display")
        self.events.append(("click", button, count))

    def press(self, button):
        self.events.append(("press", button))

    def release(self, button):
        self.events.append(("release", button))


class FakeClock:
    def __init__(self):
        self.now = 50.0

    def __call__(self):
        return self.now


def make(fail=False):
    mouse, clock = FakeMouse(fail), FakeClock()
    return ClickManager(mouse=mouse, clock=clock), mouse, clock


def test_click_types_use_the_right_button_and_count():
    manager, mouse, clock = make()

    assert manager.perform_left_click()
    clock.now += 1
    assert manager.perform_right_click()
    clock.now += 1
    assert manager.perform_double_click()

    assert mouse.events == [
        ("click", Button.left, 1), ("click", Button.right, 1), ("click", Button.left, 2),
    ]


def test_first_click_is_never_blocked_and_rapid_repeats_are():
    manager, mouse, clock = make()

    assert manager.perform_left_click()
    assert not manager.perform_left_click()       # same instant
    clock.now += 0.3                              # a quick, deliberate second dwell
    assert manager.perform_left_click()

    assert len(mouse.events) == 2


def test_failed_click_reports_failure_and_is_logged(caplog):
    manager, _, _ = make(fail=True)

    assert manager.perform_left_click() is False
    assert "Failed to perform left click" in caplog.text


def test_feedback_failure_does_not_fail_the_click(qapp):
    manager, mouse, _ = make()

    class BrokenFeedback:
        def show_feedback(self, *args):
            raise RuntimeError("paint failed")

    manager.feedback_manager = BrokenFeedback()

    assert manager.perform_left_click() is True
    assert len(mouse.events) == 1


def test_drag_hold_and_release():
    manager, mouse, _ = make()

    assert manager.release_if_held() is False     # nothing held: nothing sent
    manager.mouse_down()
    assert manager.left_button_held
    assert manager.release_if_held() is True
    assert not manager.left_button_held
    assert manager.release_if_held() is False

    assert mouse.events == [("press", Button.left), ("release", Button.left)]
