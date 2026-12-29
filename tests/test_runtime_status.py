"""Public component lifecycle error handling in a temporary installer."""

import subprocess

import pytest

from test_component_lifecycle import harness, run


@pytest.mark.parametrize("args", [("--detect",), (), ("--default",), ("--select", "alpha")])
def test_detector_error_stops_dependent_actions(tmp_path, args):
    """Keep unknown state out of listings, menu plans and prerequisite decisions.
    Parameters: tmp_path - isolated installer root; args - public command arguments.
    Returns: None.
    """
    print(f"tmp_path={tmp_path} args={args}")
    script = harness(tmp_path / "receipts").replace(
        '[[ -f "$WORK/gamma_present" ]]', 'echo checked >>"$WORK/checks"; return 7'
    ).replace("comp_a||un_a", "comp_a||un_a||gamma").replace("beta|Beta|on", "beta|Beta|off")
    result = subprocess.run(
        ["bash", "-c", script, "bash", *args], cwd=tmp_path, stdin=subprocess.DEVNULL,
        capture_output=True, text=True, timeout=10,
    )
    assert result.returncode != 0, result
    assert "gamma\tabsent" not in result.stdout
    assert "gamma" in result.stderr and "7" in result.stderr
    assert (tmp_path / "checks").read_text() == "checked\n"
    assert not (tmp_path / "log").exists()
    print(None)


@pytest.mark.parametrize(("action", "component", "expected"), [
    ("--select", "alpha", 1),
    ("--select", "gamma", 0),
    ("--uninstall", "alpha", 1),
    ("--uninstall", "gamma", 1),
])
def test_receipt_failure_status(tmp_path, action, component, expected):
    """Report required receipt failures while preserving independent operations.
    Parameters: tmp_path - isolated root; action - CLI mode; component - blocked ID; expected - exit status.
    Returns: None.
    """
    print(f"tmp_path={tmp_path} action={action} component={component} expected={expected}")
    receipts = tmp_path / "receipts"
    blocked = receipts / "demo" / component
    blocked.mkdir(parents=True)
    peer = blocked.parent / "beta"
    if action == "--uninstall":
        peer.touch()
    status, output = run(receipts, [action, f"{component},beta"])
    assert status == expected, output
    assert blocked.is_dir()
    assert peer.is_file() == (action == "--select")
    print(None)


@pytest.mark.parametrize("required", ["", "beta"])
def test_configure_fields_are_not_requirements(tmp_path, required):
    """Select a configurable component with and without a real dependency.
    Parameters: tmp_path - isolated installer root; required - prerequisite ID or empty.
    Returns: None.
    """
    print(f"tmp_path={tmp_path} required={required}")
    receipts = tmp_path / "receipts"
    if required:
        (receipts / "demo").mkdir(parents=True)
        (receipts / "demo" / required).touch()
    script = harness(receipts).replace(
        "comp_a||un_a", f"comp_a||un_a|Tools|{required}|configure_a|status_a|select_configure"
    )
    result = subprocess.run(
        ["bash", "-c", script, "bash", "--select", "alpha"], cwd=tmp_path,
        capture_output=True, text=True, timeout=10,
    )
    assert result.returncode == 0, result
    assert (tmp_path / "log").read_text() == "install:a\n"
    print(None)
