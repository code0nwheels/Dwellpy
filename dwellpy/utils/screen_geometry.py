"""Keeping windows on a real screen.

With several monitors the bounding box of all screens usually contains
areas no monitor covers (different sizes, staggered arrangements), so a
window must be clamped to one actual screen, never to the bounding box.

The core functions work on plain ``(x, y, width, height)`` tuples so they
can be tested without a display.
"""

from typing import List, Optional, Sequence, Tuple

Rect = Tuple[int, int, int, int]  # x, y, width, height


def _distance_to_rect(px: float, py: float, rect: Rect) -> float:
    """Distance from a point to the nearest point of rect (0 if inside)."""
    x, y, w, h = rect
    dx = max(x - px, 0, px - (x + w))
    dy = max(y - py, 0, py - (y + h))
    return (dx * dx + dy * dy) ** 0.5


def pick_screen(px: float, py: float, screens: Sequence[Rect]) -> Optional[Rect]:
    """The screen containing the point, or the nearest one if none does."""
    if not screens:
        return None
    return min(screens, key=lambda rect: _distance_to_rect(px, py, rect))


def clamp_to_screen(x: int, y: int, width: int, height: int, screen: Rect) -> Tuple[int, int]:
    """Move a window the least distance needed to fit inside one screen."""
    sx, sy, sw, sh = screen
    # If the window is larger than the screen, keep its top-left visible
    max_x = max(sx, sx + sw - width)
    max_y = max(sy, sy + sh - height)
    return max(sx, min(x, max_x)), max(sy, min(y, max_y))


def clamp_to_screens(x: int, y: int, width: int, height: int,
                     screens: Sequence[Rect]) -> Tuple[int, int]:
    """
    Fit a window onto the screen its centre is on (or nearest to).

    Returns the position unchanged when no screens are known.
    """
    screen = pick_screen(x + width / 2, y + height / 2, screens)
    if screen is None:
        return x, y
    return clamp_to_screen(x, y, width, height, screen)


def current_screen_rects() -> List[Rect]:
    """Geometry of every connected screen, in Qt logical coordinates."""
    from PyQt6.QtGui import QGuiApplication

    app = QGuiApplication.instance()
    if app is None:
        return []
    rects = []
    for screen in app.screens():
        geometry = screen.geometry()
        rects.append((geometry.x(), geometry.y(), geometry.width(), geometry.height()))
    return rects


def clamp_window_position(x: int, y: int, width: int, height: int) -> Tuple[int, int]:
    """Fit a window of the given size onto a connected screen."""
    return clamp_to_screens(x, y, width, height, current_screen_rects())


def screen_rect_for(x: int, y: int, width: int = 0, height: int = 0):
    """QRect of the screen a window at (x, y) belongs to, or None if unknown."""
    from PyQt6.QtCore import QRect

    screen = pick_screen(x + width / 2, y + height / 2, current_screen_rects())
    if screen is None:
        return None
    return QRect(*screen)
