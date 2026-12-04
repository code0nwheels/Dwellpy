"""Shared pytest configuration.

Qt is forced onto the offscreen platform so the suite runs without a display
(CI runners, SSH sessions) and never pops windows up on a developer's desktop.
"""

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


@pytest.fixture(autouse=True)
def _reset_theme():
    """The active theme is module state; never let one test's theme leak into another."""
    from dwellpy.ui import theme
    yield
    theme.set_theme('dark')
    theme.set_drift(None)
