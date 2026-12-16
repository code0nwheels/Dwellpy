"""Validation rules for persisted settings.

Settings come from a JSON file the user (or an older version) may have
edited, so every value is checked on load. A bad value falls back to its
default on its own; it never invalidates the rest of the file.
"""

import re
from typing import Any, Dict, List, Tuple

from .constants import (
    DEFAULT_SETTINGS, EXPANSION_DIRECTIONS,
    MIN_MOVE_LIMIT, MAX_MOVE_LIMIT, MIN_DWELL_TIME, MAX_DWELL_TIME,
    MIN_TRANSPARENCY, MAX_TRANSPARENCY,
    MENU_ITEM_SIZE_MIN, MENU_ITEM_SIZE_MAX,
    WIDGET_APPEARANCE_DELAY_MIN, WIDGET_APPEARANCE_DELAY_MAX,
    WIDGET_UNLOCK_THRESHOLD_MIN, WIDGET_UNLOCK_THRESHOLD_MAX,
    THEMES,
    BURNIN_ORBIT_PX_MIN, BURNIN_ORBIT_PX_MAX,
    BURNIN_ORBIT_SECS_MIN, BURNIN_ORBIT_SECS_MAX,
    BURNIN_DIM_AFTER_MIN, BURNIN_DIM_AFTER_MAX,
    BURNIN_DIM_OPACITY_MIN, BURNIN_DIM_OPACITY_MAX,
)

# key -> (kind, minimum, maximum). Out-of-range numbers are clamped.
NUMERIC_RULES: Dict[str, Tuple[type, float, float]] = {
    'move_limit': (int, MIN_MOVE_LIMIT, MAX_MOVE_LIMIT),
    'dwell_time': (float, MIN_DWELL_TIME, MAX_DWELL_TIME),
    'transparency_level': (int, MIN_TRANSPARENCY, MAX_TRANSPARENCY),
    'scroll_offset': (int, 20, 400),
    'scroll_angle': (int, -360, 360),
    'scroll_speed': (int, 20, 200),
    'scroll_amount': (int, 1, 10),
    'scroll_opacity_base': (int, 10, 100),
    'scroll_opacity_hover': (int, 10, 100),
    'menu_offset': (int, 20, 400),
    'menu_angle': (int, -360, 360),
    'menu_opacity_base': (int, 10, 100),
    'menu_opacity_hover': (int, 10, 100),
    'menu_item_size': (int, MENU_ITEM_SIZE_MIN, MENU_ITEM_SIZE_MAX),
    'widget_appearance_delay': (float, WIDGET_APPEARANCE_DELAY_MIN, WIDGET_APPEARANCE_DELAY_MAX),
    'widget_unlock_threshold': (int, WIDGET_UNLOCK_THRESHOLD_MIN, WIDGET_UNLOCK_THRESHOLD_MAX),
    'polling_normal_interval': (int, 20, 500),
    'polling_idle_interval': (int, 100, 5000),
    'polling_idle_threshold': (int, 1, 1000),
    'burnin_orbit_px': (int, BURNIN_ORBIT_PX_MIN, BURNIN_ORBIT_PX_MAX),
    'burnin_orbit_secs': (int, BURNIN_ORBIT_SECS_MIN, BURNIN_ORBIT_SECS_MAX),
    'burnin_dim_after_secs': (int, BURNIN_DIM_AFTER_MIN, BURNIN_DIM_AFTER_MAX),
    'burnin_dim_opacity': (int, BURNIN_DIM_OPACITY_MIN, BURNIN_DIM_OPACITY_MAX),
}

CHOICE_RULES: Dict[str, List[str]] = {
    'expansion_direction': list(EXPANSION_DIRECTIONS),
    'theme': list(THEMES),
}

# Values written by older versions that map onto a current choice
LEGACY_CHOICES: Dict[str, Dict[str, str]] = {
    'expansion_direction': {
        'up': 'vertical', 'down': 'vertical',
        'left': 'horizontal', 'right': 'horizontal',
    },
}

_HEX_COLOR = re.compile(r'^#[0-9a-fA-F]{6}$')


def _is_number(value: Any) -> bool:
    # bool is a subclass of int, but True is not a sensible pixel count
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def validate_value(key: str, value: Any) -> Tuple[bool, Any]:
    """
    Check one setting.

    Returns:
        (ok, value): ok is False when the value is unusable (use the default).
        When ok is True the returned value may have been clamped or converted.
    """
    default = DEFAULT_SETTINGS[key]

    if key == 'window_position':
        if (isinstance(value, (list, tuple)) and len(value) == 2
                and all(_is_number(v) for v in value)):
            return True, (int(value[0]), int(value[1]))
        return False, None

    if key in NUMERIC_RULES:
        kind, low, high = NUMERIC_RULES[key]
        if not _is_number(value) or value != value:  # reject NaN too
            return False, None
        value = max(low, min(high, value))
        return True, (int(round(value)) if kind is int else float(value))

    if key in CHOICE_RULES:
        value = LEGACY_CHOICES.get(key, {}).get(value, value)
        return (True, value) if value in CHOICE_RULES[key] else (False, None)

    if key.startswith('click_color_'):
        if isinstance(value, str) and _HEX_COLOR.match(value):
            return True, value.lower()
        return False, None

    if isinstance(default, bool):
        return (True, value) if isinstance(value, bool) else (False, None)

    # No specific rule: at least require the same type as the default
    return (True, value) if isinstance(value, type(default)) else (False, None)


def sanitize_settings(loaded: Any) -> Tuple[Dict[str, Any], List[str]]:
    """
    Turn raw loaded data into a complete, valid settings dict.

    Returns:
        (settings, problems): settings always has every known key; problems
        lists human-readable notes about anything dropped or replaced.
    """
    settings = dict(DEFAULT_SETTINGS)
    problems: List[str] = []

    if not isinstance(loaded, dict):
        problems.append("settings file does not contain a JSON object; using defaults")
        return settings, problems

    for key, value in loaded.items():
        if key not in DEFAULT_SETTINGS:
            problems.append(f"ignored unknown setting '{key}'")
            continue
        ok, cleaned = validate_value(key, value)
        if not ok:
            problems.append(f"invalid value for '{key}' ({value!r}); using default")
            continue
        if cleaned != value and not (key == 'window_position' and list(cleaned) == list(value)):
            problems.append(f"adjusted '{key}' from {value!r} to {cleaned!r}")
        settings[key] = cleaned

    return settings, problems
