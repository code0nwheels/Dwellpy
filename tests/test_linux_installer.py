"""The Linux install script, run with stand-ins for git, sudo and the network."""

import os
import pathlib
import subprocess
import sys

import pytest

pytestmark = pytest.mark.skipif(sys.platform != "linux", reason="Linux install script")

UTILS = pathlib.Path(__file__).resolve().parent.parent / "utils"

# Replaces "git clone": creates the few files the script looks at.
FAKE_GIT = """git() {
    [ -z "$CLONE_FAILS" ] || return 1
    mkdir -p "${@: -1}/dwellpy"
    echo new > "${@: -1}/dwellpy/version"
}
"""

# Replaces "python3 -m venv": the environment's python3 logs how it is called.
FAKE_PYTHON = """python3() {
    mkdir -p "$3/bin"
    printf '#!/bin/bash\\necho "$@" >> "$HOME/calls"\\n[ -z "$PIP_FAILS" ]\\n' > "$3/bin/python3"
    chmod +x "$3/bin/python3"
}
"""


def run(home, commands, script="linux-install.sh", **env):
    """Run ``commands`` with the script's functions, without a terminal."""
    source = (UTILS / script).read_text(encoding="utf-8")
    functions, _, main_call = source.rstrip().rpartition("\n")
    assert main_call == 'main "$@"'
    return subprocess.run(
        ["bash"],
        input=f"{functions}\n{FAKE_GIT}{FAKE_PYTHON}{commands}\n",
        env={"PATH": os.environ["PATH"], "HOME": str(home), **env},
        capture_output=True,
        encoding="utf-8",
        start_new_session=True,  # no controlling terminal: /dev/tty cannot be opened
        timeout=60,
    )


@pytest.fixture
def previous_install(tmp_path):
    package = tmp_path / ".local" / "dwellpy" / "dwellpy"
    package.mkdir(parents=True)
    (package / "version").write_text("old\n")
    (package / "dwell_settings.json").write_text('{"dwell_time": 2.5}')
    return package


def test_dependencies_are_installed_where_the_launcher_looks(tmp_path):
    result = run(tmp_path, "install_dwellpy; test_dwellpy; create_launcher; finish_install")

    assert result.returncode == 0, result.stdout + result.stderr
    install_dir = tmp_path / ".local" / "dwellpy"
    assert f"-m pip install --quiet -e {install_dir}" in (tmp_path / "calls").read_text()
    launcher = (tmp_path / ".local" / "bin" / "dwellpy").read_text()
    assert '"$DWELLPY_DIR/.venv/bin/python3" -m dwellpy.main' in launcher


def test_update_keeps_the_settings(tmp_path, previous_install):
    result = run(tmp_path, "install_dwellpy; finish_install")

    assert result.returncode == 0, result.stdout + result.stderr
    assert (previous_install / "version").read_text() == "new\n"
    assert (previous_install / "dwell_settings.json").read_text() == '{"dwell_time": 2.5}'
    assert not (tmp_path / ".local" / "dwellpy.previous").exists()


@pytest.mark.parametrize("failure", ["CLONE_FAILS", "PIP_FAILS"])
def test_failed_update_keeps_the_previous_version(tmp_path, previous_install, failure):
    result = run(tmp_path, "install_dwellpy; finish_install", **{failure: "1"})

    assert result.returncode != 0
    assert (previous_install / "version").read_text() == "old\n"
    assert (previous_install / "dwell_settings.json").exists()


def test_install_is_not_reported_as_working_when_it_cannot_start(tmp_path):
    result = run(tmp_path, "install_dwellpy; PIP_FAILS=1; export PIP_FAILS; test_dwellpy; echo DONE")

    assert result.returncode != 0
    assert "DONE" not in result.stdout


@pytest.mark.parametrize("script", ["linux-install.sh", "linux-uninstall.sh"])
def test_questions_do_not_read_the_script_when_it_is_piped(tmp_path, script):
    # "curl ... | bash": stdin is the script, so a plain read would eat this
    result = run(tmp_path, 'ask "Continue?"\necho "answer=[$REPLY]"', script=script)

    assert result.returncode == 0, result.stdout + result.stderr
    assert "answer=[]" in result.stdout


@pytest.mark.parametrize("distro, like, expected", [
    ("ubuntu", "debian", "apt"),
    ("linuxmint", "ubuntu debian", "apt"),
    ("zorin", "ubuntu debian", "apt"),
    ("fedora", "", "dnf"),
    ("rocky", "rhel centos fedora", "yum"),
    ("endeavouros", "arch", "pacman"),
    ("opensuse-tumbleweed", "opensuse suse", "zypper"),
    ("nixos", "", ""),
])
def test_package_manager(tmp_path, distro, like, expected):
    result = run(tmp_path, 'detect_package_manager; echo "$PACKAGE_MANAGER"',
                 DISTRO=distro, ID_LIKE=like)

    assert result.returncode == 0, result.stderr
    assert result.stdout == f"{expected}\n"
