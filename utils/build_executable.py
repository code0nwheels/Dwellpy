#!/usr/bin/env python3
"""
Build script for creating the Dwellpy executable with PyInstaller.

Usage (from the project root, with the app's dependencies and PyInstaller
installed in the current Python environment):

    python utils/build_executable.py [--skip-installer]

The PyInstaller spec file (dwellpy.spec) is generated for the current
platform on every run; it is a build artifact and is not kept in git.
Any failing step makes the script exit with a non-zero status.
"""

import argparse
import shutil
import subprocess
import sys
import platform
from pathlib import Path

SPEC_FILE = Path('dwellpy.spec')
ICON_DIR = Path('dwellpy/assets/icons')

MACOS_INFO_PLIST_COMMON = """\
        'NSPrincipalClass': 'NSApplication',
        'NSAppleScriptEnabled': False,
        'NSHighResolutionCapable': True,
        'LSMinimumSystemVersion': '10.14.0',
        'LSUIElement': True,
        'NSAppleEventsUsageDescription': 'Dwellpy needs accessibility permissions to monitor mouse movements and provide dwell clicking functionality.',
        'NSAccessibilityUsageDescription': 'Dwellpy requires accessibility permissions to detect mouse hover events and perform clicks for users with motor disabilities.',
        'LSApplicationCategoryType': 'public.app-category.utilities',
"""


def is_windows():
    """Check if running on Windows."""
    return platform.system().lower() == 'windows'


def is_macos():
    """Check if running on macOS."""
    return platform.system().lower() == 'darwin'


def clean_build():
    """Remove the output of previous builds."""
    print("Cleaning previous build artifacts...")

    for dir_name in ('build', 'dist'):
        if Path(dir_name).exists():
            shutil.rmtree(dir_name)
            print(f"   Removed: {dir_name}")

    if SPEC_FILE.exists():
        SPEC_FILE.unlink()
        print(f"   Removed: {SPEC_FILE}")


def check_pyinstaller():
    """Check that PyInstaller is installed for the Python running this script."""
    print("Checking PyInstaller...")

    try:
        result = subprocess.run([sys.executable, '-m', 'PyInstaller', '--version'],
                                capture_output=True, text=True, timeout=60)
    except subprocess.TimeoutExpired:
        print("   ERROR: PyInstaller version check timed out")
        return False

    if result.returncode == 0:
        print(f"   OK: PyInstaller {result.stdout.strip()}")
        return True

    print("   ERROR: PyInstaller is not installed in this Python environment")
    print("   Install with: python -m pip install pyinstaller")
    if result.stderr:
        print(f"   {result.stderr.strip()}")
    return False


def check_dependencies():
    """Check that the application's own dependencies are installed."""
    print("Checking Python dependencies...")

    required = ['PyQt6', 'pynput', 'psutil']
    missing = []

    for package in required:
        try:
            __import__(package)
            print(f"   OK: {package}")
        except ImportError:
            missing.append(package)
            print(f"   MISSING: {package}")

    if missing:
        print(f"\nERROR: Missing dependencies: {', '.join(missing)}")
        print("Install them with: python -m pip install -e .")
        return False

    return True


def check_launcher():
    """Check if launcher.py exists."""
    print("Checking launcher.py...")

    if Path('launcher.py').exists():
        print("   OK: launcher.py found")
        return True

    print("   ERROR: launcher.py not found in the project root directory")
    return False


def select_icon():
    """
    Pick the executable icon for the current platform.

    Returns the icon path (posix style, relative to the project root) or
    None if no usable icon exists.
    """
    if is_windows():
        candidates = ['Dwellpy.ico']
    elif is_macos():
        # .icns preferred; PyInstaller converts a PNG if Pillow is installed
        candidates = ['Dwellpy.icns', 'Dwellpy.png']
    else:
        candidates = ['Dwellpy.png']

    for name in candidates:
        if (ICON_DIR / name).exists():
            return (ICON_DIR / name).as_posix()
    return None


def check_icon():
    """Check if the icon file for this platform exists."""
    print("Checking icon file...")

    icon = select_icon()
    if icon:
        print(f"   OK: using {icon}")
        return True

    print(f"   ERROR: no icon for this platform found in {ICON_DIR.as_posix()}/")
    return False


def macos_bundle_section(icon):
    """Return the spec text that wraps the executable in a macOS .app bundle."""
    icon_file = Path(icon).name
    return f"""

# Create macOS app bundle for proper GUI application behavior
app = BUNDLE(
    exe,
    name='Dwellpy.app',
    icon='{icon}',
    bundle_identifier='com.dwellpy.dwellpy',
    info_plist={{
{MACOS_INFO_PLIST_COMMON}        'CFBundleDocumentTypes': [
            {{
                'CFBundleTypeName': 'Dwellpy Settings',
                'CFBundleTypeIconFile': '{icon_file}',
                'LSItemContentTypes': ['public.json'],
                'LSHandlerRank': 'Owner',
                'CFBundleTypeRole': 'Editor'
            }}
        ],
        'CFBundleURLTypes': [
            {{
                'CFBundleURLName': 'com.dwellpy.settings',
                'CFBundleURLSchemes': ['dwellpy']
            }}
        ]
    }},
)"""


def create_spec_file():
    """Generate the PyInstaller spec file for the current platform."""
    print(f"Generating {SPEC_FILE} for {platform.system()}...")

    icon = select_icon()
    if icon is None:
        print("   ERROR: no icon available")
        return False

    bundle_section = macos_bundle_section(icon) if is_macos() else ""
    if bundle_section:
        print("   Including macOS app bundle")

    spec_content = f'''# -*- mode: python ; coding: utf-8 -*-
"""
PyInstaller spec file for Dwellpy.

GENERATED by utils/build_executable.py on every build - do not edit or
commit; change the generator instead.
"""

import sys
from pathlib import Path

from PyInstaller.utils.hooks import collect_submodules

# The build script runs PyInstaller from the project root
project_root = Path.cwd()
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

a = Analysis(
    # Entry point - the launcher script in the project root
    ['launcher.py'],

    pathex=[str(project_root)],
    binaries=[],

    # dwellpy.utils.helpers.get_asset_path() looks for
    # <bundle root>/assets/icons/<name> when frozen
    datas=[
        ('dwellpy/assets', 'assets'),
        ('docs/README.md', 'docs'),
    ],

    # Every module in the dwellpy package, found at build time so this
    # list cannot go stale, plus the input backends
    hiddenimports=collect_submodules('dwellpy') + [
        'pynput.mouse',
        'pynput.keyboard',
    ],

    # Packages to exclude (reduces size)
    excludes=[
        'tkinter',
        'matplotlib',
        'numpy',
        'scipy',
        'pandas',
        'PIL',
        'cv2',
    ],
    noarchive=False,
)

pyz = PYZ(a.pure)

# One-file executable
exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='Dwellpy',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,  # Set to True for debugging
    disable_windowed_traceback=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon='{icon}',
){bundle_section}
'''

    SPEC_FILE.write_text(spec_content, encoding='utf-8')
    print(f"   Created {SPEC_FILE}")
    return True


def build_executable():
    """Build the executable using PyInstaller."""
    print("Building executable...")

    cmd = [sys.executable, '-m', 'PyInstaller', '--clean', '--noconfirm', str(SPEC_FILE)]
    print(f"   Running: {' '.join(cmd)}")
    sys.stdout.flush()

    # Let PyInstaller write straight to the console so CI logs show it
    result = subprocess.run(cmd)

    if result.returncode == 0:
        print("   Build completed successfully!")
        return True

    print(f"   ERROR: PyInstaller exited with status {result.returncode}")
    return False


def test_executable():
    """Check that the build produced the expected executable."""
    print("Checking build output...")

    if is_windows():
        exe_path = Path('dist/Dwellpy.exe')
    else:
        exe_path = Path('dist/Dwellpy')

    if not exe_path.is_file():
        print(f"   ERROR: Executable not found: {exe_path}")
        return False

    print(f"   OK: Executable found: {exe_path}")
    print(f"   Size: {exe_path.stat().st_size / 1024 / 1024:.1f} MB")

    if is_macos():
        app_path = Path('dist/Dwellpy.app')
        if not (app_path / 'Contents' / 'MacOS' / 'Dwellpy').exists():
            print(f"   ERROR: App bundle missing or incomplete: {app_path}")
            return False
        print(f"   OK: App bundle found: {app_path}")

    return True


def create_installer_info():
    """Create information about the build."""
    print("Creating build information...")

    if is_windows():
        icon_info = "- Icon embedded in executable (.ico format)"
        usage = "Double-click the executable to run Dwellpy."
    else:
        icon_info = ("- Icon bundled in assets (PyQt6 window icon)\n"
                     "- Desktop file automatically created on first launch (Linux)")
        usage = "Run ./Dwellpy from a terminal or double-click it in a file manager."

    info_content = f"""# Dwellpy Build Information

## Executable Location
- **One-file build**: `dist/Dwellpy.exe` (Windows) or `dist/Dwellpy` (Linux/Mac)
- No Python installation required on the target machine

## Icon Support
{icon_info}

## Build Environment
- System: {platform.system()} {platform.release()}
- Python: {platform.python_version()}
- Target: Single executable file

## Troubleshooting
- **Antivirus detection**: Some antivirus may flag PyInstaller executables as suspicious
- **Slow startup**: First run may take a few seconds to extract bundled files
- **Debugging**: Change `console=False` to `console=True` in the spec template in
  `utils/build_executable.py` and rebuild to see console output

## Usage
{usage} Settings and logs are stored in the per-user Dwellpy data directory.
"""

    Path('BUILD_INFO.md').write_text(info_content, encoding='utf-8')
    print("   Created BUILD_INFO.md")


def run_packaging_script(script, description):
    """Run a packaging helper script; return False if it is missing or fails."""
    script = Path(script)
    if not script.exists():
        print(f"   ERROR: {description} script not found: {script}")
        return False

    sys.stdout.flush()
    result = subprocess.run([sys.executable, str(script)], cwd=Path.cwd())
    if result.returncode != 0:
        print(f"   ERROR: {description} failed (exit status {result.returncode})")
        return False

    print(f"   OK: {description} succeeded")
    return True


def macos_post_build():
    """Create the macOS DMG."""
    if not is_macos():
        return True  # Skip on non-macOS

    print("macOS post-build actions...")
    return run_packaging_script('utils/create_macos_dmg.py', 'DMG creation')


def windows_post_build():
    """Create the Windows NSIS installer."""
    if not is_windows():
        return True  # Skip on non-Windows

    print("Windows post-build actions...")
    return run_packaging_script('utils/create_windows_installer.py',
                                'Windows installer creation')


def main():
    """Main build process."""
    parser = argparse.ArgumentParser(description="Build the Dwellpy executable")
    parser.add_argument(
        '--skip-installer', action='store_true',
        help="only build the executable; do not create the Windows installer / macOS DMG")
    args = parser.parse_args()

    print("Building Dwellpy Executable")
    print("=" * 40)

    # Show system info
    print(f"System: {platform.system()} {platform.release()}")
    print(f"Python: {platform.python_version()}")
    print()

    # Check we're in the right directory
    if not Path('dwellpy').is_dir() or not Path('pyproject.toml').exists():
        print("ERROR: Run this script from the project root directory")
        print("   (where the 'dwellpy' folder is located)")
        sys.exit(1)

    # Build process
    steps = [
        ("Clean build artifacts", clean_build),
        ("Check PyInstaller", check_pyinstaller),
        ("Check Python dependencies", check_dependencies),
        ("Check launcher script", check_launcher),
        ("Check icon file", check_icon),
        ("Create spec file", create_spec_file),
        ("Build executable", build_executable),
        ("Check build output", test_executable),
        ("Create build info", create_installer_info),
    ]
    if args.skip_installer:
        print("Installer/DMG creation will be skipped (--skip-installer)")
    else:
        steps += [
            ("macOS post-build actions", macos_post_build),
            ("Windows post-build actions", windows_post_build),
        ]

    for step_name, step_func in steps:
        print(f"\nStep: {step_name}")
        try:
            result = step_func()
            if result is False:  # Explicit False check
                print(f"ERROR: Step failed: {step_name}")
                sys.exit(1)
        except Exception as e:
            print(f"ERROR in {step_name}: {e}")
            import traceback
            traceback.print_exc()
            sys.exit(1)

    print("\n" + "=" * 40)
    print("SUCCESS: Build completed successfully!")
    print("\nYour executable is in: dist/")
    print("See BUILD_INFO.md for build details")


if __name__ == "__main__":
    main()
