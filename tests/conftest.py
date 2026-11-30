"""Shared pytest configuration.

Qt is forced onto the offscreen platform so the suite runs without a display
(CI runners, SSH sessions) and never pops windows up on a developer's desktop.
"""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
