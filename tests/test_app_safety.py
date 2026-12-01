"""Tests for the safety nets around startup, crashes and exit."""

import logging
import sys

from dwellpy.main import acquire_single_instance_lock, install_exception_hook


def test_second_instance_cannot_take_the_lock(tmp_path):
    lock_path = str(tmp_path / "dwellpy.lock")

    first = acquire_single_instance_lock(lock_path)
    second = acquire_single_instance_lock(lock_path)

    assert first is not None
    assert second is None

    first.unlock()
    assert acquire_single_instance_lock(lock_path) is not None


class FakeUI:
    def __init__(self):
        self.released = 0

    def release_held_drag(self):
        self.released += 1


def test_exception_hook_logs_and_releases_a_held_drag(monkeypatch, caplog):
    monkeypatch.setattr(sys, "excepthook", sys.excepthook)   # restored afterwards
    ui = FakeUI()
    hook = install_exception_hook(logging.getLogger("test"), lambda: ui)

    with caplog.at_level(logging.CRITICAL):
        try:
            raise AttributeError("boom")
        except AttributeError:
            hook(*sys.exc_info())

    assert ui.released == 1
    assert "Unhandled exception" in caplog.text


def test_exception_hook_survives_having_no_ui_yet(monkeypatch):
    monkeypatch.setattr(sys, "excepthook", sys.excepthook)
    hook = install_exception_hook(logging.getLogger("test"), lambda: None)

    try:
        raise ValueError("early")
    except ValueError:
        hook(*sys.exc_info())     # must not raise


def test_confirmed_exit_releases_drag_saves_and_quits(qapp, monkeypatch):
    from dwellpy.managers.button_manager import ButtonManager
    from dwellpy.managers.exit_manager import ExitManager

    events = []

    class Settings:
        def save_settings(self):
            events.append("saved")

    class UI:
        def release_held_drag(self):
            events.append("released")

    manager = ExitManager(Settings(), ButtonManager())
    manager.ui_manager = UI()
    monkeypatch.setattr(manager, "_start_exit_watchdog", lambda: events.append("watchdog"))
    monkeypatch.setattr(type(qapp), "quit", staticmethod(lambda: events.append("quit")))

    manager.confirm_exit()

    assert events == ["watchdog", "released", "saved", "quit"]
