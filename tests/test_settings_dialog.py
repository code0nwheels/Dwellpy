"""Smoke tests for the settings dialog: every control must work without crashing."""

import pytest

from dwellpy.core.dwell_algorithm import DwellDetector
from dwellpy.managers.button_manager import ButtonManager
from dwellpy.managers.settings_manager import SettingsManager
from dwellpy.ui.dialogs.settings_dialog import SettingsDialog


@pytest.fixture
def manager(tmp_path):
    return SettingsManager(
        DwellDetector(),
        settings_file=str(tmp_path / "app" / "dwell_settings.json"),
        fallback_settings_file=str(tmp_path / "user" / "dwell_settings.json"),
    )


@pytest.fixture
def dialog(qtbot, manager):
    dlg = SettingsDialog(settings_manager=manager, button_manager=ButtonManager())
    qtbot.addWidget(dlg)
    return dlg


def test_visible_clicks_toggle_enables_and_disables_colour_buttons(dialog, manager):
    dialog.visible_clicks_check.setChecked(True)
    dialog.visible_clicks_check.setChecked(False)

    assert manager.get_setting("visible_clicks_enabled") is False
    assert not dialog.visual_tab.left_click_color_button.isEnabled()
    assert not dialog.visual_tab.drag_end_color_button.isEnabled()

    dialog.visible_clicks_check.setChecked(True)
    assert dialog.visual_tab.left_click_color_button.isEnabled()


def test_every_expansion_direction_choice_is_accepted(dialog, manager):
    combo = dialog.expansion_direction_combo
    seen = set()
    for index in range(combo.count()):
        combo.setCurrentIndex(index)
        assert manager.get_setting("expansion_direction") == combo.itemData(index)
        seen.add(combo.itemData(index))

    assert seen == {"auto", "horizontal", "vertical"}


def test_active_on_launch_toggle_only_changes_its_own_setting(dialog, manager):
    slider_enabled = dialog.unlock_threshold_slider.isEnabled()

    dialog.active_check.setChecked(not dialog.active_check.isChecked())

    assert manager.get_setting("default_active") == dialog.active_check.isChecked()
    assert dialog.unlock_threshold_slider.isEnabled() == slider_enabled


def test_auto_start_toggle_configures_the_system(dialog, manager, monkeypatch):
    calls = []
    monkeypatch.setattr(manager, "_apply_auto_start_setting",
                        lambda enabled: (calls.append(enabled), (True, ""))[1])

    dialog.auto_start_check.setChecked(True)

    assert calls == [True]
    assert manager.get_setting("auto_start_enabled") is True


def test_auto_start_failure_reverts_the_checkbox(dialog, manager, monkeypatch):
    from PyQt6.QtWidgets import QMessageBox
    monkeypatch.setattr(manager, "_apply_auto_start_setting", lambda enabled: (False, "nope"))
    shown = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *args: shown.append(args[2]))

    dialog.auto_start_check.setChecked(True)

    assert shown == ["nope"]
    assert dialog.auto_start_check.isChecked() is False
    assert manager.get_setting("auto_start_enabled") is False


def test_colour_picker_writes_the_key_the_feedback_widget_reads(dialog, manager, monkeypatch):
    from PyQt6.QtGui import QColor
    from PyQt6.QtWidgets import QColorDialog
    monkeypatch.setattr(QColorDialog, "getColor", lambda *args, **kwargs: QColor("#abcdef"))

    dialog.event_handlers.open_color_picker("left", dialog.visual_tab.left_click_color_button)
    dialog.event_handlers.open_color_picker("drag_down", dialog.visual_tab.drag_start_color_button)

    assert manager.get_setting("click_color_left") == "#abcdef"
    assert manager.get_setting("click_color_drag_down") == "#abcdef"


def test_sliders_update_settings(dialog, manager):
    dialog.time_slider.setValue(7)
    dialog.move_limit_slider.setValue(9)

    assert manager.get_setting("dwell_time") == pytest.approx(0.7)
    assert manager.dwell_detector.dwell_time == pytest.approx(0.7)
    assert manager.get_setting("move_limit") == 9


def test_oled_tab_sets_theme_and_burn_in_settings(dialog, manager):
    dialog.theme_radios["oled"].setChecked(True)
    assert manager.get_setting("theme") == "oled"
    dialog.theme_radios["dark"].setChecked(True)
    assert manager.get_setting("theme") == "dark"

    dialog.burnin_orbit_check.setChecked(True)
    assert manager.get_setting("burnin_orbit_enabled") is True
    assert dialog.burnin_orbit_secs_frame.isEnabled()

    # The slider counts in 10 s steps
    dialog.burnin_orbit_secs_slider.setValue(12)
    assert manager.get_setting("burnin_orbit_secs") == 120

    dialog.burnin_dim_opacity_slider.setValue(dialog.burnin_dim_opacity_slider.minimum())
    assert manager.get_setting("burnin_dim_opacity") == 5


def test_oled_tab_arrows_repeat_on_hover(dialog, manager):
    before = dialog.burnin_dim_after_secs_slider.value()
    dialog.event_handlers.perform_action("burnin_dim_after_secs", "plus")
    assert dialog.burnin_dim_after_secs_slider.value() == before + 1
    assert manager.get_setting("burnin_dim_after_secs") == (before + 1) * 5
