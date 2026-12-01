"""Import-level smoke tests: the package and its entry point must import."""

import importlib


def test_package_exposes_version():
    import dwellpy

    assert isinstance(dwellpy.__version__, str) and dwellpy.__version__


def test_main_module_imports():
    module = importlib.import_module("dwellpy.main")
    assert callable(module.main)
