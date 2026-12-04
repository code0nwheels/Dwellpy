"""Colour themes: the classic dark theme and an OLED-friendly true-black one.

Everything that paints the toolbar or the floating widgets reads its colours
from ``current()`` at draw time, so switching theme (or drifting it) only
needs a restyle and a repaint.

The OLED theme follows RustyKeys: true black, thin dim outlines, dim legends,
and nothing bright or filled. Accent states are shown as coloured outlines
rather than solid blocks.
"""

import colorsys
import math
from dataclasses import dataclass, fields, replace
from typing import Optional, Tuple

RGBA = Tuple[int, int, int, int]


@dataclass(frozen=True)
class Palette:
    name: str
    # Toolbar
    bg: str
    button_bg: str
    text: str
    border: str
    disabled_text: str
    subtle_text: str
    blue: str
    blue_hover: str
    green: str
    green_hover: str
    red: str
    red_hover: str
    gray_hover: str
    light_hover: str
    # Dark fills active buttons with the accent; OLED only outlines them
    filled_accents: bool
    # Opacity the (mostly white) icons are drawn at
    icon_opacity: float
    # Floating scroll / menu widgets
    widget_bg: RGBA
    widget_bg_locked: RGBA
    widget_fill: RGBA          # idle arrow / inactive menu item fill
    widget_fill_hover: RGBA    # hovered menu item fill
    widget_edge: RGBA          # inactive menu item outline
    widget_glyph: RGBA         # arrows and fallback text
    scroll_active: RGBA        # arrow fill while scrolling

    def fill(self, accent: str) -> str:
        """Background for a button in an accent state."""
        return accent if self.filled_accents else self.button_bg

    def hover_fill(self, accent_hover: str) -> str:
        return accent_hover if self.filled_accents else self.button_bg


DARK = Palette(
    name='dark',
    bg="#1e1e1e",
    button_bg="#2d2d2d",
    text="#ffffff",
    border="#3c3c3c",
    disabled_text="#999999",
    subtle_text="#999999",
    blue="#0078d7",
    blue_hover="#0069c0",
    green="#2ecc71",
    green_hover="#27ae60",
    red="#e74c3c",
    red_hover="#d63031",
    gray_hover="#3d3d3d",
    light_hover="#5d5d5d",
    filled_accents=True,
    icon_opacity=1.0,
    widget_bg=(30, 30, 30, 200),
    widget_bg_locked=(40, 40, 40, 220),
    widget_fill=(60, 60, 60, 255),
    widget_fill_hover=(70, 70, 70, 220),
    widget_edge=(80, 80, 80, 255),
    widget_glyph=(255, 255, 255, 255),
    scroll_active=(0, 150, 255, 255),
)

OLED = Palette(
    name='oled',
    bg="#000000",
    button_bg="#000000",
    text="#7a6e64",
    border="#302b27",
    disabled_text="#4a4440",
    subtle_text="#5c544e",
    blue="#2a6496",
    blue_hover="#3478b0",
    green="#2f7a4c",
    green_hover="#3a915c",
    red="#8a3a30",
    red_hover="#a3453a",
    gray_hover="#000000",
    light_hover="#4a423c",
    filled_accents=False,
    icon_opacity=0.5,
    widget_bg=(0, 0, 0, 235),
    widget_bg_locked=(0, 0, 0, 245),
    widget_fill=(16, 14, 13, 255),
    widget_fill_hover=(24, 21, 19, 235),
    widget_edge=(48, 43, 39, 255),
    widget_glyph=(122, 110, 100, 255),
    scroll_active=(42, 100, 150, 255),
)

THEMES = {p.name: p for p in (DARK, OLED)}

# Drift (RustyKeys' legend drift): neutral colours wander in hue, and every
# colour in brightness, slowly enough that no one notices it happening.
DRIFT_LIGHT_PERIOD = 420.0     # seconds
DRIFT_HUE_PERIOD = 1500.0      # seconds
DRIFT_LIGHT_AMOUNT = 0.15      # +/- 15 % brightness
DRIFT_HUE_DEGREES = 40.0       # +/- hue for the neutral colours

# Neutral colours may change hue. The accents only change brightness: red,
# green and blue carry meaning (temporary mode, on/off, default mode).
_HUE_DRIFT_FIELDS = ('text', 'border', 'disabled_text', 'subtle_text', 'light_hover')
_LIGHT_DRIFT_FIELDS = _HUE_DRIFT_FIELDS + (
    'blue', 'blue_hover', 'green', 'green_hover', 'red', 'red_hover')

_base: Palette = DARK
_drift_time: Optional[float] = None
_cached: Optional[Tuple[Palette, Optional[float], Palette]] = None


def _shift(hex_color: str, hue_deg: float, light_factor: float) -> str:
    r, g, b = (int(hex_color[i:i + 2], 16) / 255 for i in (1, 3, 5))
    h, lum, s = colorsys.rgb_to_hls(r, g, b)
    h = (h + hue_deg / 360.0) % 1.0
    lum = max(0.0, min(1.0, lum * light_factor))
    r, g, b = colorsys.hls_to_rgb(h, lum, s)
    return "#{:02x}{:02x}{:02x}".format(*(round(c * 255) for c in (r, g, b)))


def drift_factors(t: float) -> Tuple[float, float]:
    """(hue offset in degrees, brightness factor) at time ``t`` seconds."""
    light = 1 + DRIFT_LIGHT_AMOUNT * math.sin(t / DRIFT_LIGHT_PERIOD * 2 * math.pi)
    hue = DRIFT_HUE_DEGREES * math.sin(t / DRIFT_HUE_PERIOD * 2 * math.pi)
    return hue, light


def drifted(palette: Palette, t: float) -> Palette:
    """The palette as it looks ``t`` seconds into the drift cycle."""
    hue, light = drift_factors(t)
    changes = {}
    for name in _LIGHT_DRIFT_FIELDS:
        changes[name] = _shift(getattr(palette, name),
                               hue if name in _HUE_DRIFT_FIELDS else 0.0, light)
    return replace(palette, **changes)


def set_theme(name: str) -> Palette:
    """Select the base theme by name (unknown names fall back to dark)."""
    global _base
    _base = THEMES.get(name, DARK)
    return current()


def set_drift(t: Optional[float]) -> None:
    """Set the drift time in seconds, or None to switch drift off."""
    global _drift_time
    _drift_time = t


def theme_name() -> str:
    return _base.name


def current() -> Palette:
    """The palette to paint with right now."""
    global _cached
    if _cached is not None and _cached[0] is _base and _cached[1] == _drift_time:
        return _cached[2]
    palette = _base if _drift_time is None else drifted(_base, _drift_time)
    _cached = (_base, _drift_time, palette)
    return palette


TOOLBAR_CENTRAL = "toolbar_central"


def toolbar_background_style() -> str:
    """Background stylesheet for the toolbar window.

    Scoped to the window and its central widget: an unscoped rule would
    cascade into every child, such as the exit dialog (its parent is the
    toolbar) and paint its labels black under the OLED theme.
    """
    return (f"QMainWindow, QWidget#{TOOLBAR_CENTRAL} "
            f"{{ background-color: {current().bg}; }}")


def color_fields():
    """Names of the hex-colour fields (used by tests)."""
    return [f.name for f in fields(Palette) if f.type is str and f.name != 'name']
