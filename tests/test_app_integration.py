"""End-to-end wiring test: build the real application objects (offscreen, with
a fake mouse so nothing is really clicked) and drive them the way the event
loop would."""

import pytest
from pynput.mouse import Button

from dwellpy.managers.lifecycle import ComponentInitializer


class FakeMouse:
    position = (0, 0)

    def __init__(self):
        self.events = []

    def click(self, button, count=1):
        self.events.append(("click", button, count))

    def press(self, button):
        self.events.append(("press", button))

    def release(self, button):
        self.events.append(("release", button))

    def scroll(self, dx, dy):
        self.events.append(("scroll", dx, dy))


@pytest.fixture
def app(qapp, tmp_path, monkeypatch):
    import logging

    monkeypatch.setenv("DWELLPY_DATA_DIR", str(tmp_path / "data"))
    # DWELLPY_DATA_DIR relocates both settings locations, keeping the
    # developer's real settings out of the test

    # Scrolling posts straight to the window under the real cursor on Windows
    monkeypatch.setattr("dwellpy.ui.scroll_widget.ScrollWidget._perform_scroll", lambda self: None)

    initializer = ComponentInitializer(logging.getLogger("test"))
    components = initializer.initialize_managers()
    mouse = FakeMouse()
    components["click_manager"].mouse = mouse
    components["click_manager"].min_click_interval = 0
    ui = initializer.initialize_ui(components)
    initializer.connect_components(ui, components)
    initializer.configure_adaptive_polling(components["input_manager"], components["settings_manager"])

    yield ui, components, mouse

    ui.release_held_drag()
    ui.cleanup_scroll_widget()
    components["feedback_manager"].cleanup()
    ui.window.close()


def test_starts_inactive_and_dwell_does_nothing_until_switched_on(app):
    ui, components, mouse = app
    assert ui.is_active is False

    ui.process_dwell_event((500, 500))

    assert mouse.events == []


def test_dwell_clicks_in_each_mode(app):
    ui, components, mouse = app
    ui.toggle_active()

    ui.set_mode("LEFT")
    ui.process_dwell_event((500, 500))
    ui.set_mode("RIGHT")
    ui.process_dwell_event((500, 500))
    ui.set_mode("DOUBLE")
    ui.process_dwell_event((500, 500))

    assert [e for e in mouse.events if e[0] == "click"] == [
        ("click", Button.left, 1), ("click", Button.right, 1), ("click", Button.left, 2),
    ]


def test_drag_takes_two_dwells_and_switching_off_releases_it(app):
    ui, components, mouse = app
    ui.toggle_active()
    ui.set_mode("DRAG")

    ui.process_dwell_event((100, 100))
    assert mouse.events[-1] == ("press", Button.left)

    ui.toggle_active()            # switched off mid-drag
    assert mouse.events[-1] == ("release", Button.left)
    assert components["click_manager"].left_button_held is False


def test_physical_click_on_a_toolbar_button_runs_its_command(app):
    """Regression: only ON/OFF responded to real clicks."""
    ui, components, mouse = app
    ui.on_button_click("ON_OFF")
    assert ui.is_active

    ui.on_button_click("RIGHT")

    assert ui.current_mode == "RIGHT"


def test_dwelling_on_the_menu_hamburger_does_not_click_through(app):
    ui, components, mouse = app
    ui.toggle_active()
    ui.menu_hover = "hamburger"

    ui.process_dwell_event((500, 500))

    assert mouse.events == []


def test_switching_off_stops_an_active_scroll(app):
    ui, components, mouse = app
    ui.toggle_active()
    ui.scroll_widget.start_scrolling("up")
    assert ui.scroll_widget.is_scrolling

    ui.scroll_widget.set_active(False)

    assert not ui.scroll_widget.is_scrolling


def test_polling_tick_drives_a_dwell_click(app):
    ui, components, mouse = app
    # The floating widgets follow the real (offscreen) cursor, which would sit
    # on top of them; switch them off so the dwell is a plain click.
    components["settings_manager"].set_setting("scroll_enabled", False)
    components["settings_manager"].set_setting("menu_enabled", False)
    ui.toggle_active()
    manager, detector = components["input_manager"], components["detector"]

    now = [0.0]
    detector._clock = manager._clock = lambda: now[0]
    manager._position_source = lambda: (640, 480)
    detector.dwell_time = 1.0
    detector.reset()

    for _ in range(15):
        manager._tick()
        now[0] += 0.1

    assert [e for e in mouse.events if e[0] == "click"] == [("click", Button.left, 1)]


def test_contract_and_expand_keep_the_toolbar_working(app):
    ui, components, mouse = app
    ui.contraction_manager.contract_ui(force_contract=True)
    assert ui.contraction_manager.is_contracted

    ui.contraction_manager.expand_ui()

    assert not ui.contraction_manager.is_contracted
    components["settings_manager"].set_setting("expansion_direction", "vertical")
    components["settings_manager"].set_setting("expansion_direction", "auto")


def test_floating_widgets_follow_the_cursor_without_errors(app):
    """Runs the widget positioning / show-hide code paths end to end."""
    ui, components, mouse = app
    ui.toggle_active()

    for position in [(400, 300), (420, 310), (900, 600), (5, 5), (900, 600), (900, 600)]:
        ui.update_movement_detection(position)
        ui.update_scroll_widget_position(position)
        ui.update_menu_widget_position(position)
    ui._check_for_stuck_widgets()

    assert ui.scroll_widget.is_active
    assert ui.menu_widget.is_active


def test_widget_unlock_threshold_reaches_both_widgets(app):
    ui, components, mouse = app

    components["settings_manager"].set_setting("widget_unlock_threshold", 220)

    assert ui.scroll_widget.unlock_threshold == 220
    assert ui.menu_widget.unlock_threshold == 220


def test_saved_menu_icon_size_is_applied_at_startup(app):
    ui, components, mouse = app

    components["settings_manager"].set_setting("menu_item_size", 50)
    ui.connect_managers(components["settings_manager"], components["exit_manager"])

    assert ui.menu_widget.item_size == 50


def test_switching_to_the_oled_theme_restyles_the_toolbar_live(app):
    ui, components, mouse = app
    settings = components["settings_manager"]
    ui.toggle_active()

    settings.set_setting("theme", "oled")

    assert "#000000" in ui.window.styleSheet()
    for button_id, button in ui.buttons.items():
        assert "background-color: #000000" in button.styleSheet(), button_id

    settings.set_setting("theme", "dark")
    assert "#1e1e1e" in ui.window.styleSheet()
    assert "background-color: #0078d7" in ui.buttons[ui.default_mode].styleSheet()


def test_burn_in_dim_fades_the_toolbar_and_entering_restores_it(app):
    ui, components, mouse = app
    settings = components["settings_manager"]
    settings.set_setting("burnin_dim_enabled", True)
    settings.set_setting("burnin_dim_opacity", 40)

    ui.is_cursor_over_window = False
    ui.burn_in.pointer_left()
    ui.burn_in.dim_timer.timeout.emit()
    assert ui.window.windowOpacity() == pytest.approx(0.4, abs=0.01)

    ui.on_window_enter(None)
    assert ui.window.windowOpacity() == pytest.approx(1.0)
    assert not ui.burn_in.is_dimmed


def test_burn_in_settings_reach_the_controller(app):
    ui, components, mouse = app
    settings = components["settings_manager"]

    settings.set_setting("burnin_orbit_enabled", True)
    settings.set_setting("burnin_orbit_secs", 20)

    assert ui.burn_in.orbit_timer.isActive()
    assert ui.burn_in.orbit_timer.interval() == 20000


def test_oled_toolbar_style_does_not_leak_into_the_exit_dialog(app, qtbot):
    """The exit dialog is a child of the toolbar; the OLED background must not
    cascade into it (it once painted the dialog's label black)."""
    from PyQt6.QtWidgets import QLabel

    from dwellpy.ui.dialogs.exit_dialog import ExitDialog

    ui, components, mouse = app
    components["settings_manager"].set_setting("theme", "oled")

    dialog = ExitDialog(ui.window)
    qtbot.addWidget(dialog)
    dialog.show()
    image = dialog.grab().toImage()

    # Sample the middle of the message label and the dialog's own background
    label = dialog.findChild(QLabel)
    centre = label.geometry().center()
    label_bg = image.pixelColor(label.geometry().left() + 2, centre.y())
    dialog_bg = image.pixelColor(5, dialog.height() - 5)
    assert label_bg.name() == dialog_bg.name() != "#000000"


def _drive_cursor(app, monkeypatch):
    """Run the real polling tick with a scripted cursor and clock."""
    import time

    from PyQt6.QtCore import QPoint

    from dwellpy.ui import ui_manager
    from dwellpy.ui.components import floating_widget, widget_coordination

    ui, components, mouse = app
    manager, detector = components["input_manager"], components["detector"]
    now, cursor = [1000.0], [0, 0]
    monkeypatch.setattr(time, "monotonic", lambda: now[0])
    detector._clock = manager._clock = lambda: now[0]
    for module in (floating_widget, widget_coordination):
        monkeypatch.setattr(module, "get_cursor_position", lambda: QPoint(*cursor))
    monkeypatch.setattr(ui_manager, "get_cursor_position_tuple", lambda: tuple(cursor))
    manager._position_source = lambda: tuple(cursor)
    detector.move_limit, detector.dwell_time = 13, 0.3

    def tick(position, count=1):
        cursor[:] = position
        for _ in range(count):
            manager._tick()
            while ui.menu_widget.animation_timer.isActive():
                ui.menu_widget._animate_expansion()
            now[0] += 0.1

    return tick


def _open_menu(ui, tick):
    tick((600, 400), 10)                   # rest: the hamburger appears below
    tick((600, 425), 3)                    # move onto it: the menu opens
    assert ui.menu_widget.is_expanded


def test_sweeping_across_the_menu_does_not_switch_off(app, monkeypatch):
    """Regression: the dwell was already running when the cursor reached OFF."""
    ui, components, mouse = app
    tick = _drive_cursor(app, monkeypatch)
    ui.toggle_active()
    _open_menu(ui, tick)

    hovered = set()
    for step in range(1, 12):              # slow enough to count as resting
        tick((600 - 10 * step, 425 - 6 * step))
        hovered.add(ui.menu_hover)

    assert "OFF" in hovered
    assert ui.is_active


def test_resting_on_menu_off_switches_off_after_the_longer_dwell(app, monkeypatch):
    ui, components, mouse = app
    tick = _drive_cursor(app, monkeypatch)
    ui.toggle_active()
    _open_menu(ui, tick)

    tick((548, 395), 8)
    assert ui.menu_hover == "OFF"
    assert ui.is_active                    # 0.3s dwell time is not enough

    tick((548, 395), 5)
    assert not ui.is_active


def test_leaving_menu_off_drops_its_longer_hold(app, monkeypatch):
    ui, components, mouse = app
    tick = _drive_cursor(app, monkeypatch)
    ui.toggle_active()
    _open_menu(ui, tick)
    tick((548, 395))
    assert ui.menu_hover == "OFF"

    tick((575, 425))                       # the empty part of the menu
    assert ui.menu_hover == "expanded"

    assert components["detector"]._hold_until <= components["input_manager"]._clock()


def test_other_menu_items_keep_the_normal_dwell_time(app, monkeypatch):
    ui, components, mouse = app
    tick = _drive_cursor(app, monkeypatch)
    ui.toggle_active()
    _open_menu(ui, tick)

    tick((652, 455), 5)

    assert ui.current_mode == "RIGHT"


def test_resting_on_the_contracted_toolbar_does_not_switch_off(app, monkeypatch):
    """Regression: expanding puts ON/OFF under the cursor, and the same rest
    that opened the toolbar then switched the clicker off."""
    ui, components, mouse = app
    tick = _drive_cursor(app, monkeypatch)
    ui.window.move(100, 0)
    ui.window.show()
    ui.toggle_active()
    ui.contraction_manager.contract_ui(force_contract=True)
    on_off = (121, 21)

    tick(on_off)
    ui.contraction_manager.expand_ui()     # what the expand timer does
    assert ui._toolbar_button_at(on_off) == "ON_OFF"
    ui.button_manager.set_hover("ON_OFF")  # Qt's enter event
    tick(on_off, 10)
    assert ui.is_active
    assert mouse.events == []              # nor clicked through to the button

    # Leaving the button and coming back is deliberate
    tick((121, 300), 2)
    tick(on_off, 10)
    assert not ui.is_active


def test_resting_on_the_contracted_toolbar_can_still_switch_on(app, monkeypatch):
    ui, components, mouse = app
    tick = _drive_cursor(app, monkeypatch)
    ui.window.move(100, 0)
    ui.window.show()
    ui.contraction_manager.contract_ui(force_contract=True)

    tick((121, 21))
    ui.contraction_manager.expand_ui()
    ui.button_manager.set_hover("ON_OFF")
    tick((121, 21), 5)

    assert ui.is_active


def test_switching_off_is_logged_with_its_cause(app, caplog):
    ui, components, mouse = app
    ui.toggle_active()

    with caplog.at_level("INFO"):
        ui.handle_menu_item_selection("OFF")

    assert "Clicker switched off by menu widget" in caplog.text
