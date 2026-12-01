"""Tests for dragging the toolbar with the MOVE button."""

import pytest
from PyQt6.QtCore import QPoint, QPointF, Qt
from PyQt6.QtWidgets import QMainWindow

from dwellpy.managers.window_manager import WindowManager


class FakeSettings:
    def __init__(self):
        self.saved = []

    def set_setting(self, key, value):
        self.saved.append((key, value))

    def save_settings(self):
        pass

    def get_setting(self, key, default=None):
        return default


class FakeMouseEvent:
    def __init__(self, x, y, left_held):
        self._pos = QPointF(x, y)
        self._buttons = Qt.MouseButton.LeftButton if left_held else Qt.MouseButton.NoButton

    def globalPosition(self):
        return self._pos

    def buttons(self):
        return self._buttons


@pytest.fixture
def setup(qtbot, monkeypatch):
    # One large screen, so clamping never interferes with the arithmetic
    monkeypatch.setattr("dwellpy.managers.window_manager.clamp_window_position",
                        lambda x, y, w, h: (x, y))
    window = QMainWindow()
    qtbot.addWidget(window)
    window.resize(300, 60)
    window.move(100, 100)
    return WindowManager(FakeSettings()), window


def test_window_follows_the_cursor_while_the_button_is_held(setup):
    manager, window = setup
    manager.start_drag(FakeMouseEvent(500, 500, True), window)

    manager.update_drag_position(FakeMouseEvent(540, 520, True), window)

    assert window.pos() == QPoint(140, 120)


def test_release_ends_the_drag_and_saves_the_position(setup):
    manager, window = setup
    manager.start_drag(FakeMouseEvent(500, 500, True), window)
    manager.update_drag_position(FakeMouseEvent(540, 520, True), window)

    manager.stop_drag(FakeMouseEvent(540, 520, False), window)
    manager.update_drag_position(FakeMouseEvent(900, 900, True), window)

    assert not manager.is_dragging
    assert window.pos() == QPoint(140, 120)
    assert manager.settings_manager.saved[-1] == ("window_position", (140, 120))


def test_hovering_never_moves_the_window_if_the_release_was_lost(setup):
    """Regression: a drag whose release event went missing stayed active, so
    the toolbar followed the cursor whenever it was merely hovered."""
    manager, window = setup
    manager.start_drag(FakeMouseEvent(500, 500, True), window)
    # ...the release event never arrives...

    manager.update_drag_position(FakeMouseEvent(700, 650, False), window)   # plain hover

    assert window.pos() == QPoint(100, 100)
    assert not manager.is_dragging

    manager.update_drag_position(FakeMouseEvent(800, 800, False), window)
    assert window.pos() == QPoint(100, 100)
