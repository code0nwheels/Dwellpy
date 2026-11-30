"""Tests for settings validation, persistence and migration."""

import json

import pytest

from dwellpy.config.constants import DEFAULT_SETTINGS, MAX_DWELL_TIME, MAX_TRANSPARENCY
from dwellpy.config.settings_schema import sanitize_settings
from dwellpy.core.dwell_algorithm import DwellDetector
from dwellpy.managers.settings_manager import SettingsManager, normalize_expansion_direction


@pytest.fixture
def paths(tmp_path):
    return str(tmp_path / "user" / "dwell_settings.json"), str(tmp_path / "app" / "dwell_settings.json")


def make_manager(paths):
    settings_file, legacy_file = paths
    return SettingsManager(DwellDetector(), settings_file=settings_file, legacy_settings_file=legacy_file)


def write(path, data):
    import os
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(data if isinstance(data, str) else json.dumps(data))


# --- schema ---------------------------------------------------------------

def test_defaults_are_valid_under_their_own_schema():
    settings, problems = sanitize_settings(dict(DEFAULT_SETTINGS))
    assert problems == []
    assert settings == DEFAULT_SETTINGS


@pytest.mark.parametrize("key,bad", [
    ("move_limit", "13"),
    ("dwell_time", None),
    ("dwell_time", float("nan")),
    ("transparency_enabled", "yes"),
    ("scroll_enabled", 1),
    ("window_position", [1, 2, 3]),
    ("window_position", "100,100"),
    ("expansion_direction", "diagonal"),
    ("click_color_left", "green"),
    ("move_limit", True),
])
def test_bad_values_fall_back_to_default_individually(key, bad):
    settings, problems = sanitize_settings({key: bad, "menu_item_size": 40})

    assert settings[key] == DEFAULT_SETTINGS[key]
    assert settings["menu_item_size"] == 40      # the good value survives
    assert problems


def test_out_of_range_numbers_are_clamped():
    settings, _ = sanitize_settings({
        "transparency_level": 100,      # would make the toolbar invisible
        "dwell_time": 99,
        "scroll_speed": 0,              # would spin the scroll timer
        "polling_normal_interval": 0,   # would busy-loop the GUI thread
    })

    assert settings["transparency_level"] == MAX_TRANSPARENCY
    assert settings["dwell_time"] == MAX_DWELL_TIME
    assert settings["scroll_speed"] >= 20
    assert settings["polling_normal_interval"] >= 20


def test_unknown_keys_are_dropped_and_reported():
    settings, problems = sanitize_settings({"left_click_color": "#ffffff"})

    assert "left_click_color" not in settings
    assert any("left_click_color" in p for p in problems)


def test_non_object_json_gives_defaults():
    settings, problems = sanitize_settings([1, 2, 3])
    assert settings == DEFAULT_SETTINGS and problems


@pytest.mark.parametrize("stored,expected", [
    ("up", "vertical"), ("down", "vertical"), ("left", "horizontal"),
    ("right", "horizontal"), ("auto", "auto"), ("nonsense", "auto"),
])
def test_legacy_expansion_directions_are_mapped(stored, expected):
    assert normalize_expansion_direction(stored) == expected
    assert sanitize_settings({"expansion_direction": stored})[0]["expansion_direction"] == expected


# --- persistence ----------------------------------------------------------

def test_round_trip(paths):
    manager = make_manager(paths)
    manager.set_setting("dwell_time", 0.7)
    manager.set_setting("click_color_left", "#123456")
    manager.save_settings()

    reloaded = make_manager(paths)

    assert reloaded.get_setting("dwell_time") == 0.7
    assert reloaded.get_setting("click_color_left") == "#123456"
    assert reloaded.dwell_detector.dwell_time == 0.7


def test_garbage_types_do_not_prevent_startup(paths):
    write(paths[0], {"move_limit": "wide", "dwell_time": None, "window_position": 5})

    manager = make_manager(paths)

    assert manager.get_setting("move_limit") == DEFAULT_SETTINGS["move_limit"]
    assert manager.dwell_detector.dwell_time == DEFAULT_SETTINGS["dwell_time"]


def test_corrupt_file_is_kept_aside_not_overwritten(paths):
    write(paths[0], '{"dwell_time": 0.4, ')        # truncated JSON

    manager = make_manager(paths)
    manager.save_settings()

    assert manager.get_setting("dwell_time") == DEFAULT_SETTINGS["dwell_time"]
    with open(paths[0] + ".corrupt", encoding="utf-8") as f:
        assert "0.4" in f.read()


def test_settings_migrate_from_application_directory(paths):
    settings_file, legacy_file = paths
    write(legacy_file, {"dwell_time": 0.3, "move_limit": 13})

    manager = make_manager(paths)

    assert manager.get_setting("dwell_time") == 0.3
    with open(settings_file, encoding="utf-8") as f:
        assert json.load(f)["move_limit"] == 13


def test_new_location_wins_over_legacy(paths):
    settings_file, legacy_file = paths
    write(legacy_file, {"dwell_time": 0.3})
    write(settings_file, {"dwell_time": 1.5})

    assert make_manager(paths).get_setting("dwell_time") == 1.5


def test_save_is_atomic_and_leaves_no_temp_file(paths, monkeypatch):
    manager = make_manager(paths)
    manager.set_setting("dwell_time", 0.6)
    manager.save_settings()

    # A failure while writing must leave the previous file intact
    def boom(*args, **kwargs):
        raise OSError("disk full")
    monkeypatch.setattr(json, "dump", boom)
    manager.settings["dwell_time"] = 1.9
    manager.save_settings()
    monkeypatch.undo()

    import os
    assert not os.path.exists(paths[0] + ".tmp")
    with open(paths[0], encoding="utf-8") as f:
        assert json.load(f)["dwell_time"] == 0.6


def test_every_dialog_setting_key_is_a_known_setting():
    """Regression: the dialog used keys ('left_click_color', 'auto_start') that
    were never loaded back, so those settings silently did nothing."""
    import pathlib
    import re
    import dwellpy

    root = pathlib.Path(dwellpy.__file__).parent
    pattern = re.compile(r"""(?:get_setting|set_setting)\(\s*['"]([a-z_]+)['"]""")
    unknown = {}
    for path in root.rglob("*.py"):
        for key in pattern.findall(path.read_text(encoding="utf-8")):
            if key not in DEFAULT_SETTINGS:
                unknown.setdefault(key, path.name)
    assert unknown == {}
