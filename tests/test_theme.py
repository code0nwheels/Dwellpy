"""Tests for the colour themes and the colour drift."""

import colorsys

import pytest

from dwellpy.config.constants import Colors, DEFAULT_SETTINGS
from dwellpy.config.settings_schema import validate_value
from dwellpy.ui import theme


def _lightness(hex_color):
    r, g, b = (int(hex_color[i:i + 2], 16) / 255 for i in (1, 3, 5))
    return colorsys.rgb_to_hls(r, g, b)[1]


def test_dark_theme_keeps_the_existing_colours():
    p = theme.DARK
    assert (p.bg, p.button_bg, p.text, p.border) == (
        Colors.DARK_BG, Colors.DARK_BUTTON_BG, Colors.TEXT_COLOR, Colors.BORDER_COLOR)
    assert (p.blue, p.green, p.red) == (Colors.BLUE_ACCENT, Colors.GREEN_ACCENT, Colors.RED_ACCENT)


def test_oled_theme_is_true_black_and_never_fills_buttons():
    p = theme.OLED
    assert p.bg == p.button_bg == "#000000"
    assert p.fill(p.blue) == "#000000"
    assert p.icon_opacity < 1.0
    # Everything that is not an accent stays dim
    for name in ('text', 'border', 'disabled_text', 'subtle_text'):
        assert _lightness(getattr(p, name)) < 0.5, name


def test_unknown_theme_name_falls_back_to_dark():
    assert theme.set_theme('neon') is theme.DARK


def test_theme_setting_rejects_unknown_names():
    assert validate_value('theme', 'oled') == (True, 'oled')
    assert validate_value('theme', 'neon') == (False, None)
    assert DEFAULT_SETTINGS['theme'] == 'dark'


@pytest.mark.parametrize("key,low,high", [
    ('burnin_orbit_px', 1, 8),
    ('burnin_orbit_secs', 10, 3600),
    ('burnin_dim_after_secs', 5, 3600),
    ('burnin_dim_opacity', 5, 100),
])
def test_burn_in_numbers_are_clamped(key, low, high):
    assert validate_value(key, -1000) == (True, low)
    assert validate_value(key, 10 ** 6) == (True, high)


@pytest.mark.parametrize("t", [0, 105, 300, 700, 1125, 2000, 5000])
def test_drift_stays_within_fifteen_percent_brightness(t):
    base = theme.OLED
    moved = theme.drifted(base, t)
    for name in theme.color_fields():
        before, after = getattr(base, name), getattr(moved, name)
        if _lightness(before) == 0:
            assert _lightness(after) == 0
            continue
        ratio = _lightness(after) / _lightness(before)
        assert 0.84 <= ratio <= 1.16, (name, t, ratio)


def test_drift_keeps_the_meaning_of_accent_colours():
    """Red stays red: the accents may change brightness, never hue."""
    base = theme.OLED
    for t in (375, 1125):
        moved = theme.drifted(base, t)
        for name in ('red', 'green', 'blue'):
            hue_before = colorsys.rgb_to_hls(*(int(getattr(base, name)[i:i + 2], 16) / 255 for i in (1, 3, 5)))[0]
            hue_after = colorsys.rgb_to_hls(*(int(getattr(moved, name)[i:i + 2], 16) / 255 for i in (1, 3, 5)))[0]
            assert abs(hue_before - hue_after) < 0.01, name


def test_drift_only_touches_colours_and_backgrounds_stay_black():
    moved = theme.drifted(theme.OLED, 375)
    assert moved.bg == moved.button_bg == "#000000"
    assert moved.border != theme.OLED.border


def test_current_follows_theme_and_drift():
    theme.set_theme('oled')
    assert theme.current() is theme.OLED
    theme.set_drift(375)
    assert theme.current() == theme.drifted(theme.OLED, 375)
    theme.set_drift(None)
    assert theme.current() is theme.OLED
