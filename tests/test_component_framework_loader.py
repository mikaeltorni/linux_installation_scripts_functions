#!/usr/bin/env python3
"""component_loader.sh resolution/activation tests (split from
test_component_framework.py): local sibling resolution, the hash-verified
download fallback, and the shared helper/hotkey exposure."""

import os
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

def test_framework_files_exist():
    """The framework files should exist in the repository root."""
    for name in (
        "component_menu.sh",
        "component_runtime.sh",
        "component_loader.sh",
        "component_logging.sh",
        "installer_helpers.sh",
    ):
        assert (REPO / name).is_file(), f"missing {name}"


def test_lib_dir_resolves_from_the_loaders_own_location():
    """A sourced loader must find its siblings without SCRIPT_DIR or ~/projects.

    Consumer repos source ``component_loader.sh`` by absolute path after finding
    it themselves. Those that name their root something other than ``SCRIPT_DIR``
    (and any checkout living outside ``~/projects``, including root/sudo runs
    where ``$HOME`` changes) previously fell through to the network. The loader
    knows where it lives, so that location is the authoritative candidate.
    """
    with tempfile.TemporaryDirectory() as directory:
        tmp_path = Path(directory)
        result = subprocess.run(
            ["bash", "-c", f'source "{REPO / "component_loader.sh"}"; isc_component_lib_dir'],
            env={
                **{k: v for k, v in os.environ.items()
                   if k not in ("ISC_FUNCTIONS_DIR", "ISC_COMPONENT_LIB_DIR", "SCRIPT_DIR")},
                "HOME": str(tmp_path / "scratch-home"),
                "XDG_CACHE_HOME": str(tmp_path / "cache"),
                # No network fallback is reachable, so any miss fails loudly.
                "ISC_FUNCTIONS_RAW": f"file://{tmp_path / 'nonexistent'}",
            },
            capture_output=True, text=True, check=False,
        )
        assert result.returncode == 0, result.stderr
        assert Path(result.stdout.strip()) == REPO


def test_download_fallback_includes_repeatable_fields():
    """A lone consumer checkout must receive the Python nested-row helper."""
    with tempfile.TemporaryDirectory() as directory:
        tmp_path = Path(directory)
        raw = tmp_path / "raw"
        raw.mkdir()
        framework_names = sorted(
            path.name for path in REPO.glob("component_*.sh")
        ) + [
            "installer_helpers.sh", "safe_system_action.sh",
            "repeatable_fields.py", "installation_config.py", "installation_config.sh",
            "tmux_background_output.py",
        ]
        for name in framework_names:
            raw.joinpath(name).write_bytes(REPO.joinpath(name).read_bytes())
        home = tmp_path / "home"
        result = subprocess.run(
            ["bash", "-c", f'source "{REPO / "component_loader.sh"}"; isc_load_helpers; printf "%s" "$ISC_REPEATABLE_FIELDS_PY"'],
            env={**os.environ, "HOME": str(home), "XDG_CACHE_HOME": str(tmp_path / "cache"),
                 "ISC_FUNCTIONS_RAW": f"file://{raw}", "SCRIPT_DIR": str(tmp_path / "consumer")},
            capture_output=True, text=True, check=False,
        )
        assert result.returncode == 0, result.stderr
        assert Path(result.stdout).is_file()
        assert Path(result.stdout).name == "repeatable_fields.py"

def test_loader_resolves_sibling_checkout():
    """isc_activate_components should find the framework via a sibling checkout."""
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)
        # Sibling layout: base/linux_installation_scripts_functions + base/consumer
        sib = base / "linux_installation_scripts_functions"
        sib.mkdir()
        for path in sorted(REPO.glob("component_*.sh")):
            (sib / path.name).write_text(path.read_text())
        consumer = base / "consumer"
        consumer.mkdir()
        script = f"""
set -uo pipefail
SCRIPT_DIR="{consumer}"
source "{sib}/component_loader.sh"
isc_activate_components
declare -F component_main >/dev/null && echo "runtime:ok"
echo "libdir:$ISC_COMPONENT_LIB_DIR"
"""
        # Run with HOME pointed away so only the sibling path can satisfy it.
        result = subprocess.run(
            ["bash", "-c", script],
            cwd=consumer,
            env={"PATH": "/usr/bin:/bin", "HOME": str(base / "nohome")},
            capture_output=True,
            text=True,
        )
    assert result.returncode == 0, result.stderr
    assert "runtime:ok" in result.stdout, result.stdout
    assert str(sib) in result.stdout, result.stdout

def test_loader_sources_shared_helpers_from_sibling():
    """isc_load_helpers should make run_as_target/msg available from a sibling."""
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)
        sib = base / "linux_installation_scripts_functions"
        sib.mkdir()
        for path in sorted(REPO.glob("component_*.sh")):
            (sib / path.name).write_text(path.read_text())
        (sib / "installer_helpers.sh").write_text((REPO / "installer_helpers.sh").read_text())
        consumer = base / "consumer"
        consumer.mkdir()
        script = f"""
set -uo pipefail
SCRIPT_DIR="{consumer}"
TARGET_USER="$(id -un)"; TARGET_HOME="$HOME"
RUNTIME_DIR="/run/user/$(id -u)"; USER_BUS="unix:path=$RUNTIME_DIR/bus"; DISPLAY_VAL=":0"
source "{sib}/component_loader.sh"
isc_load_helpers
declare -F run_as_target >/dev/null && echo "helpers:ok"
run_as_target id -un
"""
        result = subprocess.run(
            ["bash", "-c", script],
            cwd=consumer,
            env={"PATH": "/usr/bin:/bin", "HOME": str(base / "nohome")},
            capture_output=True,
            text=True,
        )
    assert result.returncode == 0, result.stderr
    assert "helpers:ok" in result.stdout, result.stdout

def test_hotkey_capture_is_opt_in():
    """Interactive hotkey capture must be gated behind ISC_HOTKEY_INTERACTIVE.

    A plain install (including `sudo bash install.sh` and the master run) must
    apply the shown defaults non-interactively and never open an evdev grab, so
    it can never appear to hang.
    """
    capture = (REPO / "hotkey_capture.sh").read_text(encoding="utf-8")
    assert 'ISC_HOTKEY_INTERACTIVE:-0' in capture


if __name__ == "__main__":
    tests = [v for n, v in globals().items() if n.startswith("test_") and callable(v)]
    failures = 0
    for test in sorted(tests, key=lambda item: item.__name__):
        try:
            test()
            print(f"PASS: {test.__doc__}")
        except Exception as error:  # noqa: BLE001
            failures += 1
            print(f"FAIL: {test.__doc__} - {error}")
    raise SystemExit(failures)
