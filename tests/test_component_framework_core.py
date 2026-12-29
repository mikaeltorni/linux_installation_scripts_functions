#!/usr/bin/env python3
"""ISC_CORE / ISC_PREFLIGHT hook tests for the component runtime (split from
test_component_framework.py), driven through isolated Bash subprocesses."""

import os
import shlex
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

CORE_HARNESS = """
set -uo pipefail
source "{repo}/component_runtime.sh"
comp_a() {{ echo "ran:a"; }}
comp_b() {{ echo "ran:b"; }}
pre() {{ echo "preflight"; }}
core() {{ echo "core"; return {core_rc}; }}
ISC_REPO_NAME="demo"
ISC_REPO_LABEL="Demo"
ISC_PREFLIGHT="pre"
ISC_CORE="core"
ISC_COMPONENTS=(
  "alpha|Alpha|on|comp_a"
  "beta|Beta|off|comp_b"
)
component_main "$@"
"""


def run_core(args, core_rc=0):
    """Run a harness that declares an ISC_CORE hook; return (rc, stdout)."""
    with tempfile.TemporaryDirectory() as tmp:
        result = subprocess.run(
            ["bash", "-c", CORE_HARNESS.format(repo=REPO, core_rc=core_rc), "bash", *args],
            cwd=REPO,
            check=False,
            capture_output=True,
            text=True,
            stdin=subprocess.DEVNULL,
            env={**os.environ, "ISC_RECEIPT_DIR": str(Path(tmp) / "receipts")},
        )
    return result.returncode, result.stdout + result.stderr


def test_core_hook_runs_even_for_a_blank_selection():
    """ISC_CORE must install the repo core even when no component is selected."""
    rc, out = run_core(["--select", ""])
    assert rc == 0, out
    assert "core" in out, out
    assert "No components selected" in out, out
    assert "ran:a" not in out, out


def test_core_hook_runs_once_before_any_component():
    """ISC_CORE runs exactly once, ahead of the first component and the preflight."""
    rc, out = run_core(["--all"])
    assert rc == 0, out
    lines = [line for line in out.splitlines() if line in ("core", "preflight", "ran:a", "ran:b")]
    assert lines.count("core") == 1, out
    assert lines.index("core") < lines.index("preflight") < lines.index("ran:a"), out
    assert "ran:b" in out, out


def test_core_hook_failure_aborts_before_components_run():
    """A failing ISC_CORE is fatal: components must not install on a broken core."""
    rc, out = run_core(["--all"], core_rc=1)
    assert rc == 2, out
    assert "ran:a" not in out, out
    assert "ran:b" not in out, out


def test_preflight_is_still_skipped_for_a_blank_selection():
    """ISC_PREFLIGHT keeps its per-run semantics: a no-op run starts nothing."""
    rc, out = run_core(["--select", ""])
    assert rc == 0, out
    assert "preflight" not in out, out


def test_core_hook_runs_when_the_config_selection_is_empty():
    """A no-argument (non-TTY) run whose saved/derived selection is empty is
    still an install of the repository core — the same guarantee `--select ''`
    gives. Without this, deselecting every row leaves a dead repo."""
    harness = CORE_HARNESS.replace('"alpha|Alpha|on|comp_a"', '"alpha|Alpha|off|comp_a"')
    with tempfile.TemporaryDirectory() as tmp:
        result = subprocess.run(
            ["bash", "-c", harness.format(repo=REPO, core_rc=0), "bash"],
            cwd=REPO,
            check=False,
            capture_output=True,
            text=True,
            stdin=subprocess.DEVNULL,
            env={**os.environ, "ISC_RECEIPT_DIR": str(Path(tmp) / "receipts")},
        )
    out = result.stdout + result.stderr
    assert result.returncode == 0, out
    assert "core" in out, out
    assert "No components selected" in out, out
    assert "ran:a" not in out, out
    assert "ran:b" not in out, out


def test_menu_load_failure_aborts_before_core():
    """Reject an interactive request if the menu cannot load.
    Parameters: none.
    Returns: None.
    """
    print("parameters=none")
    failure = """
# Simulate a missing interactive menu.
# Parameters: none. Returns: failure.
_isc_load_menu() {
    [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf 'parameters=none; status=1\n' >&2
    return 1
}
"""
    harness = CORE_HARNESS.format(repo=REPO, core_rc=0).replace(
        'component_main "$@"', failure + 'component_main "$@"'
    )
    with tempfile.TemporaryDirectory() as tmp:
        result = subprocess.run(
            ["script", "-qec", shlex.join(["bash", "-c", harness]), "/dev/null"],
            env={**os.environ, "HOME": tmp, "ISC_RECEIPT_DIR": tmp + "/receipts"},
            stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=10,
        )
        assert result.returncode != 0, result.stdout
        assert "Interactive menu unavailable" in result.stdout, result.stdout
        assert not {"core", "preflight", "ran:a", "ran:b"}.intersection(result.stdout.splitlines())
        assert not (Path(tmp) / "receipts").exists()
    print(None)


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
