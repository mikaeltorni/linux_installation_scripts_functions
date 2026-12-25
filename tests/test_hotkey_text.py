"""Public checks for the in-shell hotkey functions and their command twins."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
FUNCTIONS = {
    "accel": "isc_hotkey_to_accelerator",
    "display": "isc_hotkey_text_display",
    "modifier": "isc_normalize_modifier",
    "add-modifier": "isc_hotkey_add_modifier",
}
CASES = [
    ("accel", "super+shift+s"), ("accel", "shift+cmd+SHIFT+Page_Up"),
    ("accel", " win + meta + 1 "), ("accel", "F5"), ("accel", ""),
    ("accel", "super+"), ("accel", "foo+x"), ("accel", "super+*"),
    ("display", "<Super><Control>w"), ("display", "alt+super+Page_Up"),
    ("display", "<Super>"), ("display", "<Hyper>x"), ("display", "++"),
    ("display", " "), ("display", "<>x"), ("display", "<Super><Alt>é"),
    ("modifier", "WINDOWS"), ("modifier", " ctrl "), ("modifier", "super+x"),
    ("modifier", "<Super>"), ("modifier", "q"), ("modifier", ""),
    ("add-modifier", "<Super>W", "shift"), ("add-modifier", "alt+x", "ctrl"),
    ("add-modifier", "<Super>w", "win"), ("add-modifier", "w", "q"),
    ("add-modifier", "", "shift"),
]


def shell(script: str, *arguments: str, **environment: str) -> subprocess.CompletedProcess:
    """Run a script with the public hotkey functions loaded and no cargo or Python.

    Parameters: script - Bash source; arguments - positional values; environment -
    extra variables.
    Returns: the completed process with text output.
    """
    print(f"script={script!r} arguments={arguments!r}")
    result = subprocess.run(
        ["/bin/bash", "-c",
         'set -euo pipefail; source "$1/hotkey_capture.sh"; shift; PATH=/nonexistent; ' + script,
         "test", str(ROOT), *arguments],
        env={**os.environ, **environment}, capture_output=True, text=True, check=False,
    )
    print(result)
    return result


@pytest.mark.parametrize("case", CASES, ids=lambda case: " ".join(case))
def test_shell_matches_command(case):
    """Shell functions return the command's status, value and reason.

    Parameters: case - command name followed by its values.
    Returns: None.
    """
    print(f"case={case!r}")
    actual = shell('"$@"', FUNCTIONS[case[0]], *case[1:])
    expected = subprocess.run(
        ["python3", str(ROOT / "hotkey_capture.py"), *case],
        capture_output=True, text=True, check=False,
    )
    assert (actual.returncode, actual.stdout) == (expected.returncode, expected.stdout)
    reasons = [text.partition(": ")[2] for text in (actual.stderr, expected.stderr)]
    assert reasons[0] == reasons[1]
    assert bool(reasons[0]) == (expected.returncode != 0)
    print(None)


def test_one_call_reads_many_values(tmp_path):
    """One read resolves overrides, first saved lines, empty values and defaults.

    Parameters: tmp_path - isolated directory.
    Returns: None.
    """
    print(f"tmp_path={tmp_path!r}")
    config = tmp_path / "keys.conf"
    config.write_bytes(b"# note\nA=<Super>a=b\r\nA=second\nEMPTY=\n B=no\nLAST=end")
    result = shell('isc_hotkey_field_values "$@"', str(config), "A", "da", "EMPTY", "de",
                   "B", "db", "LAST", "dl", "SET", "ds", SET="override")
    assert result.returncode == 0, result.stderr
    assert result.stdout.split("\n") == ["<Super>a=b", "", "db", "end", "override", ""]
    single = shell('isc_hotkey_field_value "$@"', str(config), "A", "da")
    assert single.stdout == "<Super>a=b\n"
    print(None)


def test_bulk_read_rejects_bad_input_and_accepts_missing_file(tmp_path):
    """A missing file yields defaults; an unpaired key is rejected.

    Parameters: tmp_path - isolated directory.
    Returns: None.
    """
    print(f"tmp_path={tmp_path!r}")
    missing = str(tmp_path / "none")
    assert shell('isc_hotkey_field_values "$@"', missing, "A", "da").stdout == "da\n"
    result = shell('isc_hotkey_field_values "$@"', missing, "A", "da", "B")
    assert (result.returncode, result.stdout) == (2, "")
    print(None)


@pytest.mark.parametrize("delivery", ["install", "export"])
def test_delivered_copy_resolves_fields(tmp_path, delivery):
    """Installed and exported copies include everything the wrapper sources.

    Parameters: tmp_path - isolated directory; delivery - how files are copied.
    Returns: None.
    """
    print(f"tmp_path={tmp_path!r} delivery={delivery!r}")
    target = tmp_path / "support"
    command = {
        "install": ["bash", str(ROOT / "install.sh"), "--select", "installer_helpers"],
        "export": ["python3", str(ROOT / "scripts/export_support.py"), "--output", str(target)],
    }[delivery]
    environment = {**os.environ, "HOME": str(tmp_path), "XDG_STATE_HOME": str(tmp_path / "state"),
                   "XDG_CONFIG_HOME": str(tmp_path / "config"), "ISC_INSTALL_DIR": str(target)}
    copied = subprocess.run(command, env=environment, capture_output=True, text=True, check=False)
    assert copied.returncode == 0, copied.stderr
    result = subprocess.run(
        ["bash", "-c", 'source "$1/hotkey_capture.sh"; isc_hotkey_field_status /none KEY "<Super>w"',
         "test", str(target)], capture_output=True, text=True, check=False)
    assert (result.returncode, result.stdout) == (0, "Super+W\n"), result.stderr
    print(None)


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
