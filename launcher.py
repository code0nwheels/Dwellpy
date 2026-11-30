#!/usr/bin/env python3
"""
PyInstaller entry point for Dwellpy.

PyInstaller needs a plain script (not a module inside the package) so that
``dwellpy`` is imported as a package and its relative imports work. Lives in
the project root, next to the ``dwellpy/`` folder, so it also runs from a
checkout with ``python launcher.py``. Everywhere else, use ``python -m dwellpy``.
"""

from dwellpy.main import main

if __name__ == "__main__":
    main()
