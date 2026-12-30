#!/usr/bin/env python3
"""Behavioral tests for the component runtime CLI contract (split from
test_component_framework.py): component_runtime.sh --list-components /
--select / --default / --all / --auth, dependency and preflight semantics,
and entry-source regressions, driven through isolated Bash subprocesses."""

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

HARNESS = f"""
set -uo pipefail
source "{REPO}/component_runtime.sh"
comp_a() {{ echo "ran:a"; }}
comp_b() {{ echo "ran:b"; }}
comp_c() {{ echo "ran:c"; }}
configure_alpha() {{ echo "configured:alpha"; }}
status_alpha() {{ echo "Super+W"; }}
pre() {{ echo "preflight"; }}
post() {{ echo "postflight"; }}
ISC_REPO_NAME="demo"
ISC_REPO_LABEL="Demo"
ISC_PREFLIGHT="pre"
ISC_POSTFLIGHT="post"
ISC_COMPONENTS=(
  "alpha|Alpha|on|comp_a"
  "beta|Beta|on|comp_b"
  "gamma|Gamma|off|comp_c"
)
component_main "$@"
"""


def run(args):
    """Run the harness installer with args and return (rc, stdout)."""
    result = subprocess.run(
        ["bash", "-c", HARNESS, "bash", *args],
        cwd=REPO,
        check=False,
        capture_output=True,
        text=True,
    )
    return result.returncode, result.stdout

def test_list_components_format():
    """--list-components should print id<TAB>label<TAB>default per component."""
    rc, out = run(["--list-components"])
    assert rc == 0, out
    lines = [ln for ln in out.splitlines() if ln.strip()]
    assert lines == ["alpha\tAlpha\ton", "beta\tBeta\ton", "gamma\tGamma\toff"], out


def test_list_components_includes_optional_section_metadata():
    """A seventh manifest field should expose a fourth section column."""
    section_harness = HARNESS.replace(
        '"alpha|Alpha|on|comp_a"', '"alpha|Alpha|on|comp_a|||Models"'
    )
    result = subprocess.run(
        ["bash", "-c", section_harness, "bash", "--list-components"],
        cwd=REPO,
        check=False,
        capture_output=True,
        text=True,
    )

    assert result.returncode == 0, result.stderr
    assert result.stdout.splitlines()[0] == "alpha\tAlpha\ton\tModels"


def test_list_components_includes_optional_requirement_metadata():
    """An eighth manifest field should expose required component ids."""
    dependency_harness = HARNESS.replace(
        '"beta|Beta|on|comp_b"', '"beta|Beta|on|comp_b|||Agent tools|alpha"'
    )
    result = subprocess.run(
        ["bash", "-c", dependency_harness, "bash", "--list-components"],
        cwd=REPO,
        check=False,
        capture_output=True,
        text=True,
    )

    assert result.returncode == 0, result.stderr
    assert result.stdout.splitlines()[1] == "beta\tBeta\ton\tAgent tools\talpha"


def test_list_components_preserves_empty_section_before_requirement():
    """Requirement metadata must retain an empty fourth section column."""
    dependency_harness = HARNESS.replace(
        '"beta|Beta|on|comp_b"', '"beta|Beta|on|comp_b||||alpha"'
    )
    result = subprocess.run(
        ["bash", "-c", dependency_harness, "bash", "--list-components"],
        cwd=REPO,
        check=False,
        capture_output=True,
        text=True,
    )

    assert result.returncode == 0, result.stderr
    assert result.stdout.splitlines()[1] == "beta\tBeta\ton\t\talpha"


def test_manifest_configurator_is_discoverable_and_invokable():
    """A ninth manifest field should expose a repository-owned nested screen."""
    configurable = HARNESS.replace(
        '"alpha|Alpha|on|comp_a"',
        '"alpha|Alpha|on|comp_a|||||configure_alpha"',
    )
    listed = subprocess.run(
        ["bash", "-c", configurable, "bash", "--list-configurable-components"],
        cwd=REPO, check=False, capture_output=True, text=True,
    )
    invoked = subprocess.run(
        ["bash", "-c", configurable, "bash", "--configure-component", "alpha"],
        cwd=REPO, check=False, capture_output=True, text=True,
    )
    assert listed.returncode == 0 and listed.stdout.splitlines() == ["alpha"]
    assert invoked.returncode == 0 and "configured:alpha" in invoked.stdout
    components = subprocess.run(
        ["bash", "-c", configurable, "bash", "--list-components"],
        cwd=REPO, check=False, capture_output=True, text=True,
    )
    assert components.stdout.splitlines()[0] == "alpha\tAlpha\ton"


def test_manifest_config_status_is_discoverable():
    """A tenth manifest field should expose the current editable value."""
    configurable = HARNESS.replace(
        '"alpha|Alpha|on|comp_a"',
        '"alpha|Alpha|on|comp_a|||||configure_alpha|status_alpha"',
    )
    listed = subprocess.run(
        ["bash", "-c", configurable, "bash", "--list-component-config-values"],
        cwd=REPO, check=False, capture_output=True, text=True,
    )
    assert listed.returncode == 0
    assert listed.stdout.splitlines() == ["alpha\tSuper+W"]


def test_select_rejects_dependency_without_selected_or_installed_requirement():
    """Direct --select calls must enforce the same dependency as the menu."""
    dependency_harness = HARNESS.replace(
        '"beta|Beta|on|comp_b"', '"beta|Beta|on|comp_b|||Agent tools|alpha"'
    )
    with tempfile.TemporaryDirectory() as receipt_dir:
        result = subprocess.run(
            ["bash", "-c", dependency_harness, "bash", "--select", "beta"],
            cwd=REPO,
            check=False,
            capture_output=True,
            text=True,
            env={**os.environ, "ISC_RECEIPT_DIR": receipt_dir},
        )

    assert result.returncode != 0
    assert "requires component 'alpha'" in result.stdout
    assert "ran:b" not in result.stdout


def test_select_accepts_dependency_selected_in_same_run():
    """A dependent may run when its requirement is selected in the same run."""
    dependency_harness = HARNESS.replace(
        '"beta|Beta|on|comp_b"', '"beta|Beta|on|comp_b|||Agent tools|alpha"'
    )
    result = subprocess.run(
        ["bash", "-c", dependency_harness, "bash", "--select", "alpha,beta"],
        cwd=REPO,
        check=False,
        capture_output=True,
        text=True,
    )

    assert result.returncode == 0, result.stdout
    assert "ran:a" in result.stdout and "ran:b" in result.stdout


def test_failed_requirement_prevents_dependent_execution():
    """Selecting a prerequisite is insufficient when its install function fails."""
    dependency_harness = HARNESS.replace(
        'comp_a() { echo "ran:a"; }', 'comp_a() { echo "failed:a"; return 1; }'
    ).replace(
        '"beta|Beta|on|comp_b"', '"beta|Beta|on|comp_b|||Agent tools|alpha"'
    )
    with tempfile.TemporaryDirectory() as receipt_dir:
        result = subprocess.run(
            ["bash", "-c", dependency_harness, "bash", "--select", "alpha,beta"],
            cwd=REPO,
            check=False,
            capture_output=True,
            text=True,
            env={**os.environ, "ISC_RECEIPT_DIR": receipt_dir},
        )

    assert result.returncode != 0
    assert "failed:a" in result.stdout
    assert "ran:b" not in result.stdout


def test_default_runs_only_default_on():
    """--default should run default-on components and skip default-off ones."""
    rc, out = run(["--default"])
    assert rc == 0, out
    assert "ran:a" in out and "ran:b" in out and "ran:c" not in out


def test_all_runs_every_component():
    """--all should run every component including default-off ones."""
    rc, out = run(["--all"])
    assert rc == 0, out
    assert "ran:a" in out and "ran:b" in out and "ran:c" in out


def test_select_runs_exact_subset_in_manifest_order():
    """--select should run exactly the requested ids in manifest order."""
    rc, out = run(["--select", "gamma,alpha"])
    assert rc == 0, out
    order = [ln.split(":")[1] for ln in out.splitlines() if ln.startswith("ran:")]
    assert order == ["a", "c"], out


def test_preflight_and_postflight_run_once():
    """Preflight runs before and postflight after the selected components."""
    rc, out = run(["--select", "alpha"])
    assert rc == 0, out
    assert out.count("preflight") == 1 and out.count("postflight") == 1
    assert out.index("preflight") < out.index("ran:a") < out.index("postflight")


def test_required_install_hooks():
    """Check required and advisory callbacks around real component installs.
    Parameters: none.
    Returns: None.
    """
    print("parameters=none")
    for phase in ("pre", "post"):
        hook = f"ISC_{phase.upper()}FLIGHT"
        for required, callback, selection, hook_rc, status in (
            ("1", phase, "alpha,beta", 7, 2),
            ("1", phase, "alpha,beta", 0, 0),
            ("1", phase, "", 7, 0),
            ("1", "missing", "alpha", 7, 2),
            ("1", "", "alpha", 7, 2),
            ("", phase, "alpha", 7, 0),
        ):
            case = phase, required, callback, selection, hook_rc
            script = HARNESS.replace(f'{hook}="{phase}"', f'{hook}="{callback}"')
            marker = f'echo "{phase}flight"'
            script = script.replace(marker, f"{marker}; return {hook_rc}")
            with tempfile.TemporaryDirectory() as home:
                result = subprocess.run(
                    ["bash", "-c", script, "bash", "--select", selection],
                    env={"HOME": home, f"{hook}_REQUIRED": required},
                    text=True, capture_output=True, timeout=10,
                )
            assert result.returncode == status, (case, result)
            lines = result.stdout.splitlines()
            ran = bool(selection and (phase == "post" or not status))
            assert lines.count(f"{phase}flight") == int(bool(selection) and callback == phase), case
            assert ("ran:a" in lines) == ran, case
            assert ("ran:b" in lines) == ("beta" in selection and ran), case
            if phase == "pre":
                assert ("postflight" in lines) == ran, case
    print(None)


def test_unknown_component_is_rejected():
    """Reject unknown components without running installation hooks.

    Parameters: none.
    Returns: None.
    """
    print("parameters=none")
    rc, out = run(["--select", "nonexistent"])
    assert rc == 2, out
    assert "preflight" not in out and "postflight" not in out

    print(None)

def test_component_runtime_accepts_auth_argument():
    """component_main should consume --auth and export INSTALLER_AUTH."""
    with tempfile.TemporaryDirectory() as tmp:
        script = f"""
set -uo pipefail
source "{REPO}/component_runtime.sh"
ISC_REPO_NAME=test_repo
ISC_COMPONENTS=("show|Show auth|on|show_auth")
show_auth() {{ printf 'AUTH=%s\\n' "${{INSTALLER_AUTH:-0}}"; }}
component_main --auth --default
"""
        result = subprocess.run(["bash", "-c", script], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    assert "AUTH=1" in result.stdout
    assert "ignoring unknown argument: --auth" not in result.stdout

def test_interactive_submenu_is_not_redirected_to_devnull():
    """The standalone interactive submenu must render to the terminal.

    Regression: `_isc_interactive_select >/dev/null` sent the whole menu to
    /dev/null (it only sets result globals, echoing nothing), leaving the user
    staring at a blank screen while the menu silently waited for keypresses.
    Parameters: none.
    Returns: None.
    """
    print("parameters=none")
    runtime = (REPO / "component_runtime.sh").read_text(encoding="utf-8")
    assert "_isc_interactive_select >/dev/null" not in runtime
    assert 'if cm_single_submenu "$repo"; then rc=0; else rc=$?; fi' in runtime
    print(None)

def test_no_arg_no_tty_run_survives_set_e_without_menu_module():
    """No-arg component_main under `set -e` must apply defaults without a TTY.

    Child installers run with `set -euo pipefail`. When stdin is not a TTY the
    menu module is never loaded, so _isc_prepare_selection_state's trailing
    cm_reconcile_dependencies guard must not surface a non-zero status —
    otherwise every no-arg master/child run aborts before any component runs.
    """
    harness = HARNESS.replace("set -uo pipefail", "set -euo pipefail")
    with tempfile.TemporaryDirectory() as tmp:
        config_dir = Path(tmp) / "installation_configs"
        config_dir.mkdir()
        row = {"config_value": "", "favorite": 0, "on": 1, "startup": 0,
               "sticky": 0, "uninstall": 0, "workspace": 0}
        (config_dir / "default.json").write_text(json.dumps({
            "components": {"alpha": dict(row), "beta": dict(row, on=0),
                           "gamma": dict(row, on=0)},
            "repo": "demo", "schema_version": 1, "scope": "standalone",
        }), encoding="utf-8")
        result = subprocess.run(
            ["bash", "-c", harness, "bash"],
            cwd=tmp,
            check=False,
            capture_output=True,
            text=True,
            stdin=subprocess.DEVNULL,
            env={**os.environ, "ISC_RECEIPT_DIR": str(Path(tmp) / "receipts")},
        )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "ran:a" in result.stdout
    assert "ran:b" not in result.stdout
    assert "ran:c" not in result.stdout

def test_component_runtime_rejects_unknown_option():
    """A mistyped flag must abort instead of silently running a default install."""
    script = f"""
set -uo pipefail
source "{REPO}/component_runtime.sh"
ISC_REPO_NAME=test_repo
ISC_COMPONENTS=("alpha|Alpha|on|install_alpha" "beta|Beta|on|install_beta")
install_alpha() {{ printf 'RAN alpha\\n'; }}
install_beta() {{ printf 'RAN beta\\n'; }}
component_main --slect alpha
"""
    result = subprocess.run(["bash", "-c", script], capture_output=True, text=True)
    assert result.returncode == 2, result.stdout + result.stderr
    assert "RAN alpha" not in result.stdout
    assert "RAN beta" not in result.stdout
    assert "unknown option" in (result.stdout + result.stderr).lower()


def test_component_runtime_rejects_stray_positional_token():
    """Reject trailing operands before any component runs.

    Parameters: none.
    Returns: None.
    """
    print("parameters=none")
    script = f"""
set -uo pipefail
source "{REPO}/component_runtime.sh"
ISC_REPO_NAME=test_repo
ISC_COMPONENTS=("alpha|Alpha|on|install_alpha")
# Record alpha installation.
# Parameters: none. Returns: zero.
install_alpha() {{ printf 'parameters=none\\n' >&2; printf 'RAN alpha\\n'; printf '0\\n' >&2; }}
component_main --select alpha stray-token
"""
    result = subprocess.run(["bash", "-c", script], capture_output=True, text=True)
    assert result.returncode == 2, result.stdout + result.stderr
    assert "RAN alpha" not in result.stdout
    print(None)

def test_unused_selected_from_state_helper_is_gone():
    """Selection is resolved by component_main; the unused helper must stay gone."""
    runtime = (REPO / "component_runtime.sh").read_text(encoding="utf-8")
    assert "_isc_selected_from_state()" not in runtime
    assert "isc_route_readonly_args()" in runtime


def test_default_skips_dependent_whose_requirement_is_off_without_failing():
    """`--default` must stay installable when a default-on entry depends on a
    default-off one: the dependent is skipped with a warning, like the
    interactive menu's silent reconcile, and the run still succeeds."""
    dependency_harness = HARNESS.replace(
        '"alpha|Alpha|on|comp_a"', '"alpha|Alpha|off|comp_a"'
    ).replace(
        '"beta|Beta|on|comp_b"', '"beta|Beta|on|comp_b|||Agent tools|alpha"'
    )
    with tempfile.TemporaryDirectory() as receipt_dir:
        result = subprocess.run(
            ["bash", "-c", dependency_harness, "bash", "--default"],
            cwd=REPO,
            check=False,
            capture_output=True,
            text=True,
            env={**os.environ, "ISC_RECEIPT_DIR": receipt_dir},
        )

    assert result.returncode == 0, result.stdout + result.stderr
    assert "requires component 'alpha'" in result.stdout
    assert "ran:b" not in result.stdout
    assert "Components with failures" not in result.stdout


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
