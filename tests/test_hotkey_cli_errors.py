"""Regression checks for the reasons printed by rejected hotkey commands."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent


@pytest.mark.parametrize("arguments,reason", [
    (["accel", "foo+x"], "Invalid hotkey: unknown modifier 'foo' in hotkey 'foo+x'\n"),
    (["display", "<Super>"], "Invalid hotkey: accelerator '<Super>' has no key\n"),
    (["modifier", "q"], "Invalid modifier: unknown modifier 'q'\n"),
    (["add-modifier", "<Super>w", "win"], "Invalid modifier: Super is already part of Super+W\n"),
    (["config-set", "/nonexistent/x", "bad", "v"], "Could not save field: invalid config key 'bad'\n"),
])
def test_rejection_explains_itself(arguments, reason):
    """A rejected value exits two, keeps stdout empty and names the reason.

    Parameters: arguments - command and values; reason - expected stderr.
    Returns: None.
    """
    print(f"arguments={arguments!r} reason={reason!r}")
    result = subprocess.run(["python3", str(ROOT / "hotkey_capture.py"), *arguments],
                            capture_output=True, text=True, check=False)
    assert (result.returncode, result.stdout, result.stderr) == (2, "", reason)
    print(None)


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
