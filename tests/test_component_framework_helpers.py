#!/usr/bin/env python3
"""installer_helpers.sh and shared-logging tests (split from
test_component_framework.py): run_as_target sudo-free paths, log routing,
sudo-deferral reporting, and linked-repository auth gating."""

import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

def test_logging_writes_leveled_lines_to_log_dir():
    """isc_log should write timestamped, leveled, tagged lines into ISC_LOG_DIR."""
    with tempfile.TemporaryDirectory() as tmp:
        logdir = Path(tmp) / ".log"
        script = f"""
set -uo pipefail
export ISC_LOG_DIR="{logdir}"
export ISC_LOG_TAG="demo"
source "{REPO}/component_logging.sh"
isc_log_info "hello world"
isc_log_error "boom happened"
printf 'file:%s\\n' "$(isc_log_file)"
"""
        result = subprocess.run(["bash", "-c", script], capture_output=True, text=True)
        assert result.returncode == 0, result.stderr
        log_file = logdir / "installer_components.log"
        assert log_file.is_file(), result.stdout
        text = log_file.read_text()
        assert "[INFO" in text and "hello world" in text
        assert "[ERROR" in text and "boom happened" in text
        assert "[demo]" in text


def test_repeated_run_as_target_does_not_fork_for_logging_or_identity():
    """Repeated target commands must not spawn a helper process per log line.

    Parameters: none
    Returns: None.
    """
    print("parameters=none")
    with tempfile.TemporaryDirectory() as tmp:
        logdir = Path(tmp) / ".log"
        calls = Path(tmp) / "calls"
        script = f"""
set -euo pipefail
export ISC_LOG_DIR="{logdir}"
source "{REPO}/installer_helpers.sh"
date() {{ echo date >>"{calls}"; command date "$@"; }}
mkdir() {{ echo mkdir >>"{calls}"; command mkdir "$@"; }}
id() {{ echo "id $*" >>"{calls}"; command id "$@"; }}
_isc_log_severity() {{ echo severity-subshell >>"{calls}"; printf 1; }}
for _ in 1 2 3 4 5; do run_as_target true; done
"""
        result = subprocess.run(["bash", "-c", script], capture_output=True, text=True)
        assert result.returncode == 0, result.stderr
        seen = calls.read_text().splitlines()
        lines = (logdir / "installer_components.log").read_text().splitlines()
        assert len(lines) == 10, lines
        assert all(re.match(r"\d{4}-\d\d-\d\d \d\d:\d\d:\d\d \[DEBUG  \] \[framework\] run_as_target: ", line)
                   for line in lines), lines
        assert seen.count("mkdir") <= 1, seen
        assert "date" not in seen and "severity-subshell" not in seen, seen
        assert seen.count("id -un") <= 2, seen
    print(None)


def test_logging_respects_level_threshold():
    """Messages below ISC_LOG_LEVEL should be dropped, higher ones recorded."""
    with tempfile.TemporaryDirectory() as tmp:
        logdir = Path(tmp) / ".log"
        script = f"""
set -uo pipefail
export ISC_LOG_DIR="{logdir}"
export ISC_LOG_LEVEL="warn"
source "{REPO}/component_logging.sh"
isc_log_debug "should-not-appear"
isc_log_warn "should-appear"
"""
        result = subprocess.run(["bash", "-c", script], capture_output=True, text=True)
        assert result.returncode == 0, result.stderr
        text = (logdir / "installer_components.log").read_text()
        assert "should-appear" in text
        assert "should-not-appear" not in text

def test_installer_helpers_use_root_optional_run_as_target():
    """The shared run_as_target must avoid unconditional sudo (sudo-free path)."""
    source = (REPO / "installer_helpers.sh").read_text()
    # Same-user branch runs without sudo; only a differing user escalates.
    assert 'if [ "$_ISC_EFFECTIVE_USER" = "$TARGET_USER" ]; then' in source
    assert "sudo -H -u" in source
    assert 'source "$_isc_helpers_dir/component_logging.sh"' in source
    for fn in (
        "run_as_target()",
        "msg()",
        "need_cmd()",
        "apt_install()",
        "ensure_session_bus()",
        "installer_auth_enabled()",
        "isc_repo_url_allowed()",
        "ensure_linked_repository()",
    ):
        assert fn in source, f"missing {fn}"


def test_installer_helpers_route_internal_logs_through_isc_api():
    """installer_helpers should keep log() only as a compatibility alias."""
    source = (REPO / "installer_helpers.sh").read_text()
    body_after_bootstrap = source.split("# msg - Print", maxsplit=1)[1]
    assert 'log "' not in body_after_bootstrap
    assert "log() { isc_log" in source
    assert "isc_log_warn" in body_after_bootstrap


def test_installer_helpers_log_sudo_deferrals_to_shared_log():
    """Root-optional helper deferrals should be observable in the shared log."""
    with tempfile.TemporaryDirectory() as tmp:
        logdir = Path(tmp) / ".log"
        script = f"""
set -uo pipefail
export ISC_LOG_DIR="{logdir}"
export ISC_LOG_TAG="helpers"
source "{REPO}/installer_helpers.sh"
note_sudo_required "install demo package"
report_sudo_required
"""
        result = subprocess.run(["bash", "-c", script], capture_output=True, text=True)
        assert result.returncode == 0, result.stderr
        assert "SKIP (requires sudo): install demo package" in result.stdout
        text = (logdir / "installer_components.log").read_text()
        assert "[WARN" in text
        assert "root-only step deferred: install demo package" in text
        assert "root-only steps still pending: install demo package" in text


def test_run_as_target_adds_system_path_for_commands():
    """run_as_target should preserve commands when PATH is stripped."""
    script = f"""
set -uo pipefail
source "{REPO}/installer_helpers.sh"
TARGET_USER="$(id -un)"; TARGET_HOME="$HOME"
RUNTIME_DIR="/run/user/$(id -u)"; USER_BUS="unix:path=$RUNTIME_DIR/bus"; DISPLAY_VAL=":0"
PATH=/tmp
run_as_target sh -c 'printf "%s\\n" "$PATH"; command -v sh >/dev/null'
"""
    result = subprocess.run(["bash", "-c", script], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    assert "/usr/bin" in result.stdout
    assert "/bin" in result.stdout


def test_run_as_target_clears_sudo_identity_for_target_commands():
    """Target-user commands should not inherit a parent sudo identity."""
    script = f"""
set -uo pipefail
source "{REPO}/installer_helpers.sh"
TARGET_USER="$(id -un)"; TARGET_HOME="$HOME"
RUNTIME_DIR="/run/user/$(id -u)"; USER_BUS="unix:path=$RUNTIME_DIR/bus"; DISPLAY_VAL=":0"
export SUDO_USER=root SUDO_UID=0 SUDO_GID=0
run_as_target sh -c 'printf "sudo_user=%s\\nsudo_uid=%s\\nsudo_gid=%s\\n" "${{SUDO_USER-unset}}" "${{SUDO_UID-unset}}" "${{SUDO_GID-unset}}"'
"""
    result = subprocess.run(["bash", "-c", script], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    assert result.stdout == "sudo_user=\nsudo_uid=\nsudo_gid=\n"


def test_run_as_target_clears_sudo_identity_in_sudo_branch():
    """The sudo -u branch should scrub sudo identity variables too."""
    with tempfile.TemporaryDirectory() as tmp:
        bin_dir = Path(tmp) / "bin"
        bin_dir.mkdir()
        (bin_dir / "id").write_text(
            "#!/bin/sh\nif [ \"$1\" = \"-un\" ]; then printf 'root\\n'; else /usr/bin/id \"$@\"; fi\n",
            encoding="utf-8",
        )
        (bin_dir / "sudo").write_text(
            """#!/bin/sh
if [ "$1" = "-H" ]; then shift; fi
if [ "$1" = "-u" ]; then shift 2; fi
exec "$@"
""",
            encoding="utf-8",
        )
        (bin_dir / "id").chmod(0o755)
        (bin_dir / "sudo").chmod(0o755)
        script = f"""
set -uo pipefail
source "{REPO}/installer_helpers.sh"
TARGET_USER=demo; TARGET_HOME=/home/demo
RUNTIME_DIR="/run/user/1001"; USER_BUS="unix:path=$RUNTIME_DIR/bus"; DISPLAY_VAL=":0"
export SUDO_USER=root SUDO_UID=0 SUDO_GID=0
PATH="{bin_dir}"
run_as_target sh -c 'printf "sudo_user=%s\\nsudo_uid=%s\\nsudo_gid=%s\\n" "${{SUDO_USER-unset}}" "${{SUDO_UID-unset}}" "${{SUDO_GID-unset}}"'
"""
        result = subprocess.run(["bash", "-c", script], capture_output=True, text=True)

    assert result.returncode == 0, result.stderr
    assert result.stdout == "sudo_user=\nsudo_uid=\nsudo_gid=\n"

ALLOWED_LINKED_URL = "https://github.com/mikaeltorni/linked.git"


def test_linked_repository_helper_uses_existing_checkout_without_update_flag():
    """Linked repo helper must never pull an existing sibling silently."""
    with tempfile.TemporaryDirectory() as tmp:
        checkout = Path(tmp) / "linked"
        (checkout / ".git").mkdir(parents=True)
        script = f"""
set -uo pipefail
INSTALLER_AUTH=1
source "{REPO}/installer_helpers.sh"
TARGET_USER="$(id -un)"; TARGET_HOME="$HOME"
RUNTIME_DIR="/run/user/$(id -u)"; USER_BUS="unix:path=$RUNTIME_DIR/bus"; DISPLAY_VAL=":0"
run_as_target() {{
  printf 'RUN'
  printf ' <%s>' "$@"
  printf '\\n'
}}
ensure_linked_repository "linked repo" "{checkout}" "{ALLOWED_LINKED_URL}"
"""
        result = subprocess.run(["bash", "-c", script], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    assert "Using existing linked repo repository (not updating; set INSTALLER_UPDATE_REPOS=1 to update)" in result.stdout
    assert "RUN <git>" not in result.stdout
    assert "<pull>" not in result.stdout


def test_linked_repository_helper_updates_existing_checkout_only_with_update_flag():
    """INSTALLER_UPDATE_REPOS=1 opts in to a pull; before/after SHAs are logged."""
    with tempfile.TemporaryDirectory() as tmp:
        checkout = Path(tmp) / "linked"
        (checkout / ".git").mkdir(parents=True)
        script = f"""
set -uo pipefail
INSTALLER_AUTH=1
INSTALLER_UPDATE_REPOS=1
source "{REPO}/installer_helpers.sh"
TARGET_USER="$(id -un)"; TARGET_HOME="$HOME"
RUNTIME_DIR="/run/user/$(id -u)"; USER_BUS="unix:path=$RUNTIME_DIR/bus"; DISPLAY_VAL=":0"
run_as_target() {{
  case "$*" in
    *"config --get remote.origin.url"*|*"rev-parse"*)
      printf 'RUN <%s>\\n' "$*" >&2
      case "$*" in
        *"config"*) printf '{ALLOWED_LINKED_URL}\\n' ;;
        *) printf 'abc123def\\n' ;;
      esac
      ;;
    *)
      printf 'RUN'
      printf ' <%s>' "$@"
      printf '\\n'
      ;;
  esac
}}
ensure_linked_repository "linked repo" "{checkout}" "{ALLOWED_LINKED_URL}"
"""
        result = subprocess.run(["bash", "-c", script], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    assert "Updating existing linked repo repository (before: abc123def)" in result.stdout
    assert f"RUN <env> <GIT_TERMINAL_PROMPT=0> <git> <-C> <{checkout}> <pull>" in result.stdout
    assert "Updated linked repo repository: abc123def -> abc123def" in result.stdout


def test_linked_repository_helper_refuses_update_when_origin_not_allowlisted():
    """An explicit update fails closed when the checkout origin is not allowlisted."""
    with tempfile.TemporaryDirectory() as tmp:
        checkout = Path(tmp) / "linked"
        (checkout / ".git").mkdir(parents=True)
        script = f"""
set -uo pipefail
INSTALLER_AUTH=1
INSTALLER_UPDATE_REPOS=1
source "{REPO}/installer_helpers.sh"
TARGET_USER="$(id -un)"; TARGET_HOME="$HOME"
RUNTIME_DIR="/run/user/$(id -u)"; USER_BUS="unix:path=$RUNTIME_DIR/bus"; DISPLAY_VAL=":0"
run_as_target() {{
  case "$*" in
    *"config --get remote.origin.url"*)
      printf 'RUN <%s>\\n' "$*" >&2
      printf 'https://evil.example/linked.git\\n'
      ;;
    *)
      printf 'RUN'
      printf ' <%s>' "$@"
      printf '\\n'
      ;;
  esac
}}
ensure_linked_repository "linked repo" "{checkout}" "{ALLOWED_LINKED_URL}"
"""
        result = subprocess.run(["bash", "-c", script], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    assert "not allowlisted" in result.stdout
    assert "<pull>" not in result.stdout + result.stderr


def test_linked_repository_helper_rejects_non_allowlisted_url():
    """Non-allowlisted clone URLs fail closed before any git command runs."""
    with tempfile.TemporaryDirectory() as tmp:
        checkout = Path(tmp) / "linked"
        (checkout / ".git").mkdir(parents=True)
        for url in ("https://example.invalid/linked.git",
                    "https://github.com/other-owner/linked.git",
                    "git@github.com:mikaeltorni/linked.git",
                    "ssh://git@github.com/mikaeltorni/linked.git",
                    str(checkout)):
            script = f"""
set -uo pipefail
INSTALLER_AUTH=1
INSTALLER_UPDATE_REPOS=1
source "{REPO}/installer_helpers.sh"
TARGET_USER="$(id -un)"; TARGET_HOME="$HOME"
RUNTIME_DIR="/run/user/$(id -u)"; USER_BUS="unix:path=$RUNTIME_DIR/bus"; DISPLAY_VAL=":0"
run_as_target() {{
  printf 'RUN <%s>\\n' "$*"
}}
ensure_linked_repository "linked repo" "{checkout}" "{url}"
"""
            result = subprocess.run(["bash", "-c", script], capture_output=True, text=True)
            assert result.returncode == 1, (url, result.stdout)
            assert "not allowlisted" in result.stdout, (url, result.stdout)
            assert "RUN" not in result.stdout + result.stderr, (url, result.stdout)


def test_linked_repository_helper_blocks_missing_checkout_without_auth():
    """Linked repo helper should not clone private siblings unless auth is on."""
    with tempfile.TemporaryDirectory() as tmp:
        checkout = Path(tmp) / "linked"
        script = f"""
set -uo pipefail
source "{REPO}/installer_helpers.sh"
TARGET_USER="$(id -un)"; TARGET_HOME="$HOME"
RUNTIME_DIR="/run/user/$(id -u)"; USER_BUS="unix:path=$RUNTIME_DIR/bus"; DISPLAY_VAL=":0"
run_as_target() {{
  printf 'RUN'
  printf ' <%s>' "$@"
  printf '\\n'
}}
ensure_linked_repository "linked repo" "{checkout}" "{ALLOWED_LINKED_URL}"
"""
        result = subprocess.run(["bash", "-c", script], capture_output=True, text=True)
    assert result.returncode == 1
    assert "pass --auth or set INSTALLER_AUTH=1 to clone it" in result.stdout
    assert "RUN <git>" not in result.stdout


def test_linked_repository_helper_clones_missing_checkout_with_auth():
    """Clones are --single-branch and the cloned commit is recorded + verified."""
    with tempfile.TemporaryDirectory() as tmp:
        checkout = Path(tmp) / "linked"
        script = f"""
set -uo pipefail
INSTALLER_AUTH=1
source "{REPO}/installer_helpers.sh"
TARGET_USER="$(id -un)"; TARGET_HOME="$HOME"
RUNTIME_DIR="/run/user/$(id -u)"; USER_BUS="unix:path=$RUNTIME_DIR/bus"; DISPLAY_VAL=":0"
run_as_target() {{
  if [ "$1" = "git" ] && [ "$4" = "rev-parse" ]; then
    printf 'RUN <%s>\\n' "$*" >&2
    printf 'cafe123\\n'
  else
    printf 'RUN'
    printf ' <%s>' "$@"
    printf '\\n'
    if [ "$1" = env ] && [ "$3" = git ] && [ "$4" = clone ]; then
      mkdir -p "{checkout}/.git"
    fi
  fi
}}
ensure_linked_repository "linked repo" "{checkout}" "{ALLOWED_LINKED_URL}"
"""
        result = subprocess.run(["bash", "-c", script], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    assert "Cloning linked repo repository" in result.stdout
    assert f"RUN <env> <GIT_TERMINAL_PROMPT=0> <git> <clone> <--single-branch> <{ALLOWED_LINKED_URL}> <{checkout}>" in result.stdout
    assert "Cloned linked repo at commit: cafe123" in result.stdout
    assert "<pull>" not in result.stdout + result.stderr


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
