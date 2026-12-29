#!/usr/bin/env python3
"""Integrity tests for the pinned, hash-verified framework download fallback.

component_loader.sh and component_runtime.sh must pin the framework to the full
reviewed immutable commit SHA for network downloads, and
verify every downloaded framework file against the trusted manifest's sha256 entries
before anything is sourced. These tests drive both download paths through
isolated Bash subprocesses with fixture "raw" directories served over file://
URLs: correct hashes load, while a hash mismatch, a missing manifest, a missing
manifest entry, or a self-consistent but unanchored ref override aborts the
whole load. No network access and no system state changes.
"""

import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

from logging_utils import get_logger, log_call

MANIFEST = REPO / ".installer-support" / "manifest.json"

# Framework files the loader downloads into its cache on the fallback path.
# component_menu.sh / component_runtime.sh are facades that source their
# component_menu_*.sh / component_runtime_*.sh sibling modules from the same
# directory, so the loader downloads the whole module set.
FRAMEWORK_FILES = (
    "component_logging.sh",
    "installer_helpers.sh",
    "safe_system_action.sh",
    "tmux_background_output.py",
    "repeatable_fields.py",
    "installation_config.py",
    "installation_config.sh",
    "component_menu.sh",
    "component_menu_aggregate.sh",
    "component_menu_loop.sh",
    "component_menu_render.sh",
    "component_menu_state.sh",
    "component_menu_tty.sh",
    "component_runtime.sh",
    "component_runtime_bootstrap.sh",
    "component_runtime_manifest.sh",
    "component_runtime_menu.sh",
    "component_runtime_operations.sh",
    "component_runtime_receipts.sh",
    "component_runtime_state.sh",
)


def _menu_module_files():
    """List the menu engine's module files (facade + siblings) in the repo.

    Parameters: none.
    Returns: the sorted list of component_menu*.sh file names in the repo root.
    """
    print("parameters=none")
    result = sorted(path.name for path in REPO.glob("component_menu*.sh"))
    print(result)
    return result


def _pinned_ref():
    """Return the reviewed upstream download pin.

    Parameters: none.
    Returns: the expected immutable Git revision.
    """
    print("parameters=none")
    result = "33d7d1306ec15a46ac11523c540008efc132af08"
    print(result)
    return result


def _base_env(tmp, **extra):
    """Build a clean subprocess environment rooted in a temp directory.

    Parameters: tmp - Path of the temporary directory; extra - env overrides.
    Returns: an environment dict with inherited ISC_* overrides removed.
    """
    print(f"tmp={tmp} extra={extra}")
    env = {k: v for k, v in os.environ.items() if not k.startswith("ISC_")}
    env.update({
        "PATH": "/usr/bin:/bin",
        "HOME": str(tmp / "home"),
        "XDG_CACHE_HOME": str(tmp / "cache"),
        "SCRIPT_DIR": str(tmp / "consumer"),
    })
    env.update(extra)
    print(f"env_keys={sorted(env)}")
    return env


def _run_bash(script, env):
    """Run a bash -c script with the given environment.

    Parameters: script - Bash source to execute; env - environment dict.
    Returns: the CompletedProcess result.
    """
    print(f"script={script!r}")
    result = subprocess.run(
        ["bash", "-c", script], capture_output=True, text=True, env=env, check=False
    )
    print(f"returncode={result.returncode} stdout={result.stdout!r} stderr={result.stderr!r}")
    return result


def _make_raw(tmp, manifest_entries=None, tamper=None):
    """Create a fixture raw directory with framework files and a manifest.

    Parameters: tmp - temp root Path; manifest_entries - file keys the manifest
        covers (default: every FRAMEWORK_FILES entry); tamper - file name whose
        content is altered after its hash was recorded.
    Returns: the raw directory Path.
    """
    print(f"tmp={tmp} manifest_entries={manifest_entries} tamper={tamper}")
    raw = tmp / "raw"
    support = raw / ".installer-support"
    support.mkdir(parents=True)
    for name in FRAMEWORK_FILES:
        (raw / name).write_bytes((REPO / name).read_bytes())
    entries = manifest_entries if manifest_entries is not None else list(FRAMEWORK_FILES)
    document = {
        "schema": 1,
        "source_repository": "https://github.com/mikaeltorni/linux_installation_scripts_functions",
        "source_revision": _pinned_ref(),
        "files": {
            name: hashlib.sha256((raw / name).read_bytes()).hexdigest() for name in entries
        },
    }
    (support / "manifest.json").write_text(json.dumps(document, indent=2) + "\n", encoding="utf-8")
    if tamper is not None:
        with (raw / tamper).open("ab") as handle:
            handle.write(b"\n# tampered after hashing\n")
    print(raw)
    return raw


def _loader_only_dir(tmp, with_manifest=False):
    """Copy only component_loader.sh into a temp dir to force the download path.

    Parameters: tmp - temp root Path; with_manifest - also place the repo-local
        manifest as the vendored anchor next to the loader.
    Returns: the loader directory Path.
    """
    print(f"tmp={tmp} with_manifest={with_manifest}")
    loader_dir = tmp / "loader-only"
    loader_dir.mkdir()
    (loader_dir / "component_loader.sh").write_bytes(
        (REPO / "component_loader.sh").read_bytes()
    )
    if with_manifest:
        support = loader_dir / ".installer-support"
        support.mkdir()
        (support / "manifest.json").write_bytes(MANIFEST.read_bytes())
    print(loader_dir)
    return loader_dir


def _runtime_only_dir(tmp, with_manifest=True):
    """Copy the runtime module set into a temp dir to force its menu download.

    component_runtime.sh is a facade that sources its component_runtime_*.sh
    sibling modules from the same directory, so the whole set is copied.

    Parameters: tmp - temp root Path; with_manifest - write a manifest next to
        the runtime carrying the real component_menu module hashes.
    Returns: the runtime directory Path.
    """
    print(f"tmp={tmp} with_manifest={with_manifest}")
    runtime_dir = tmp / "runtime-only"
    runtime_dir.mkdir()
    for path in sorted(REPO.glob("component_runtime*.sh")):
        (runtime_dir / path.name).write_bytes(path.read_bytes())
    if with_manifest:
        support = runtime_dir / ".installer-support"
        support.mkdir()
        document = {
            "schema": 1,
            "source_revision": _pinned_ref(),
            "files": {
                name: hashlib.sha256((REPO / name).read_bytes()).hexdigest()
                for name in _menu_module_files()
            },
        }
        (support / "manifest.json").write_text(
            json.dumps(document, indent=2) + "\n", encoding="utf-8"
        )
    print(runtime_dir)
    return runtime_dir


def test_default_ref_is_the_reviewed_commit_sha():
    """The loader default ref must be the reviewed full commit SHA, not master.

    Parameters: none.
    Returns: None.
    """
    print("parameters=none")
    with tempfile.TemporaryDirectory() as directory:
        tmp = Path(directory)
        loader_dir = _loader_only_dir(tmp)
        result = _run_bash(
            f'source "{loader_dir}/component_loader.sh"; printf "%s" "$ISC_FUNCTIONS_REF"',
            _base_env(tmp),
        )
        assert result.returncode == 0, result.stderr
        assert re.fullmatch(r"[0-9a-f]{40}", result.stdout), result.stdout
        assert result.stdout == _pinned_ref(), (result.stdout, _pinned_ref())
        assert result.stdout != "master"
    print(None)


def test_default_raw_url_embeds_the_pinned_ref():
    """The default download base URL must contain the pinned SHA, not master.

    Parameters: none.
    Returns: None.
    """
    print("parameters=none")
    with tempfile.TemporaryDirectory() as directory:
        tmp = Path(directory)
        loader_dir = _loader_only_dir(tmp)
        result = _run_bash(
            f'source "{loader_dir}/component_loader.sh"; printf "%s" "$ISC_FUNCTIONS_RAW"',
            _base_env(tmp),
        )
        assert result.returncode == 0, result.stderr
        assert _pinned_ref() in result.stdout, result.stdout
        assert "/master" not in result.stdout, result.stdout
    print(None)


def test_repo_manifest_hashes_match_framework_files():
    """The repo-local manifest must carry correct sha256 entries for the framework files.

    Parameters: none.
    Returns: None.
    """
    print("parameters=none")
    document = json.loads(MANIFEST.read_text(encoding="utf-8"))
    content = b"".join(
        name.encode() + b"\0" + (MANIFEST.parent / name).read_bytes()
        for name in sorted(document["files"])
    )
    assert document["source_revision"] == "sha256:" + hashlib.sha256(content).hexdigest()
    for name in ("component_loader.sh", *FRAMEWORK_FILES):
        assert name in document["files"], f"missing manifest entry: {name}"
        digest = hashlib.sha256((REPO / name).read_bytes()).hexdigest()
        assert document["files"][name] == digest, f"stale manifest hash: {name}"
    loader_source = (REPO / "component_loader.sh").read_text(encoding="utf-8")
    runtime_source = (REPO / "component_runtime.sh").read_text(encoding="utf-8")
    assert _pinned_ref() in loader_source, "loader must preserve the reviewed download pin"
    assert _pinned_ref() in runtime_source, "runtime must preserve the reviewed download pin"
    print(None)


def test_readme_documents_pinned_curl_bash_usage():
    """The README curl|bash example must pin the commit SHA instead of master.

    Parameters: none.
    Returns: None.
    """
    print("parameters=none")
    text = (REPO / "README.md").read_text(encoding="utf-8")
    assert _pinned_ref() in text, "README must show the pinned commit SHA"
    assert "ISC_FUNCTIONS_REF:-master" not in text, "README must not fall back to master"
    print(None)


def test_download_with_correct_hashes_loads():
    """Downloads whose sha256 matches the manifest must activate the framework.

    Parameters: none.
    Returns: None.
    """
    print("parameters=none")
    with tempfile.TemporaryDirectory() as directory:
        tmp = Path(directory)
        raw = _make_raw(tmp)
        loader_dir = _loader_only_dir(tmp)
        script = (
            f'source "{loader_dir}/component_loader.sh"\n'
            "isc_activate_components\n"
            'declare -F component_main >/dev/null && echo "runtime:ok"\n'
            'echo "libdir:$ISC_COMPONENT_LIB_DIR"\n'
        )
        env = _base_env(tmp, ISC_FUNCTIONS_RAW=f"file://{raw}")
        result = _run_bash(script, env)
        assert result.returncode == 0, result.stderr
        assert "runtime:ok" in result.stdout, result.stdout
        cache = tmp / "cache" / "installation_scripts" / "components"
        assert f"libdir:{cache}" in result.stdout, result.stdout
        for name in FRAMEWORK_FILES:
            assert (cache / name).is_file(), f"missing cached file: {name}"
    print(None)


def test_download_hash_mismatch_aborts_whole_load():
    """A tampered framework file must abort the load before anything is sourced.

    Parameters: none.
    Returns: None.
    """
    print("parameters=none")
    with tempfile.TemporaryDirectory() as directory:
        tmp = Path(directory)
        raw = _make_raw(tmp, tamper="component_menu.sh")
        loader_dir = _loader_only_dir(tmp)
        script = (
            f'source "{loader_dir}/component_loader.sh"\n'
            "if isc_activate_components; then echo LOADED; else echo ABORTED; fi\n"
            'declare -F component_main >/dev/null && echo "runtime:ok" || echo "runtime:absent"\n'
        )
        env = _base_env(tmp, ISC_FUNCTIONS_RAW=f"file://{raw}")
        result = _run_bash(script, env)
        assert "ABORTED" in result.stdout, result.stdout
        assert "runtime:absent" in result.stdout, result.stdout
        assert not (tmp / "cache" / "installation_scripts" / "components" / "component_menu.sh").exists()
        assert "sha256 verification failed for component_menu.sh" in result.stderr, result.stderr
    print(None)


def test_download_missing_manifest_aborts():
    """No manifest anywhere must abort the download fallback (fail closed).

    Parameters: none.
    Returns: None.
    """
    print("parameters=none")
    with tempfile.TemporaryDirectory() as directory:
        tmp = Path(directory)
        raw = tmp / "raw"
        raw.mkdir()
        for name in FRAMEWORK_FILES:
            (raw / name).write_bytes((REPO / name).read_bytes())
        loader_dir = _loader_only_dir(tmp)
        script = (
            f'source "{loader_dir}/component_loader.sh"\n'
            "if isc_component_lib_dir >/dev/null; then echo LOADED; else echo ABORTED; fi\n"
        )
        env = _base_env(tmp, ISC_FUNCTIONS_RAW=f"file://{raw}")
        result = _run_bash(script, env)
        assert "ABORTED" in result.stdout, result.stdout
        assert "manifest" in result.stderr.lower(), result.stderr
    print(None)


def test_download_missing_manifest_entry_aborts():
    """A manifest without an entry for a downloaded file must abort the load.

    Parameters: none.
    Returns: None.
    """
    print("parameters=none")
    with tempfile.TemporaryDirectory() as directory:
        tmp = Path(directory)
        entries = [name for name in FRAMEWORK_FILES if name != "component_menu.sh"]
        raw = _make_raw(tmp, manifest_entries=entries)
        loader_dir = _loader_only_dir(tmp)
        script = (
            f'source "{loader_dir}/component_loader.sh"\n'
            "if isc_component_lib_dir >/dev/null; then echo LOADED; else echo ABORTED; fi\n"
        )
        env = _base_env(tmp, ISC_FUNCTIONS_RAW=f"file://{raw}")
        result = _run_bash(script, env)
        assert "ABORTED" in result.stdout, result.stdout
        assert "component_menu.sh" in result.stderr, result.stderr
    print(None)


def test_ref_override_cannot_bypass_vendored_manifest():
    """ISC_FUNCTIONS_RAW/REF select a ref but never skip hash verification.

    Parameters: none.
    Returns: None.
    """
    print("parameters=none")
    with tempfile.TemporaryDirectory() as directory:
        tmp = Path(directory)
        # The vendored manifest next to the loader anchors the good hashes.
        loader_dir = _loader_only_dir(tmp, with_manifest=True)
        # The override raw dir is fully self-consistent (its own manifest matches
        # its own tampered files) but does not match the vendored anchor.
        evil = tmp / "evil"
        support = evil / ".installer-support"
        support.mkdir(parents=True)
        for name in FRAMEWORK_FILES:
            (evil / name).write_bytes((REPO / name).read_bytes())
        with (evil / "component_runtime.sh").open("ab") as handle:
            handle.write(b"\n# injected by an untrusted mirror\n")
        document = {
            "schema": 1,
            "source_revision": "0" * 40,
            "files": {
                name: hashlib.sha256((evil / name).read_bytes()).hexdigest()
                for name in FRAMEWORK_FILES
            },
        }
        (support / "manifest.json").write_text(json.dumps(document, indent=2) + "\n", encoding="utf-8")
        script = (
            f'source "{loader_dir}/component_loader.sh"\n'
            "if isc_component_lib_dir >/dev/null; then echo LOADED; else echo ABORTED; fi\n"
        )
        env = _base_env(tmp, ISC_FUNCTIONS_RAW=f"file://{evil}", ISC_FUNCTIONS_REF="0" * 40)
        result = _run_bash(script, env)
        assert "ABORTED" in result.stdout, result.stdout
        assert "component_runtime.sh" in result.stderr, result.stderr
    print(None)


def test_menu_download_with_correct_hash_loads():
    """_isc_load_menu must source a downloaded component_menu.sh that matches the manifest.

    Parameters: none.
    Returns: None.
    """
    print("parameters=none")
    with tempfile.TemporaryDirectory() as directory:
        tmp = Path(directory)
        raw = tmp / "raw"
        raw.mkdir()
        for name in _menu_module_files():
            (raw / name).write_bytes((REPO / name).read_bytes())
        runtime_dir = _runtime_only_dir(tmp, with_manifest=True)
        script = (
            f'source "{runtime_dir}/component_runtime.sh"\n'
            "if _isc_load_menu; then echo MENU_OK; else echo MENU_FAIL; fi\n"
            'declare -F cm_single_submenu >/dev/null && echo "menu:loaded" || echo "menu:absent"\n'
        )
        env = _base_env(tmp, ISC_MENU_RAW_URL=f"file://{raw}/component_menu.sh")
        result = _run_bash(script, env)
        assert "MENU_OK" in result.stdout, (result.stdout, result.stderr)
        assert "menu:loaded" in result.stdout, result.stdout
    print(None)


def test_menu_download_hash_mismatch_aborts():
    """A tampered downloaded component_menu.sh must not be sourced.

    Parameters: none.
    Returns: None.
    """
    print("parameters=none")
    with tempfile.TemporaryDirectory() as directory:
        tmp = Path(directory)
        raw = tmp / "raw"
        raw.mkdir()
        for name in _menu_module_files():
            (raw / name).write_bytes((REPO / name).read_bytes())
        with (raw / "component_menu.sh").open("ab") as handle:
            handle.write(b"\n# tampered menu\n")
        runtime_dir = _runtime_only_dir(tmp, with_manifest=True)
        script = (
            f'source "{runtime_dir}/component_runtime.sh"\n'
            "if _isc_load_menu; then echo MENU_OK; else echo MENU_FAIL; fi\n"
            'declare -F cm_single_submenu >/dev/null && echo "menu:loaded" || echo "menu:absent"\n'
        )
        env = _base_env(tmp, ISC_MENU_RAW_URL=f"file://{raw}/component_menu.sh")
        result = _run_bash(script, env)
        assert "MENU_FAIL" in result.stdout, result.stdout
        assert "menu:absent" in result.stdout, result.stdout
        assert "component_menu.sh" in result.stderr, result.stderr
    print(None)


def test_menu_download_missing_manifest_aborts():
    """_isc_load_menu must fail closed when no manifest can verify the download.

    Parameters: none.
    Returns: None.
    """
    print("parameters=none")
    with tempfile.TemporaryDirectory() as directory:
        tmp = Path(directory)
        raw = tmp / "raw"
        raw.mkdir()
        for name in _menu_module_files():
            (raw / name).write_bytes((REPO / name).read_bytes())
        # No manifest next to the runtime and none beside the remote file.
        runtime_dir = _runtime_only_dir(tmp, with_manifest=False)
        script = (
            f'source "{runtime_dir}/component_runtime.sh"\n'
            "if _isc_load_menu; then echo MENU_OK; else echo MENU_FAIL; fi\n"
            'declare -F cm_single_submenu >/dev/null && echo "menu:loaded" || echo "menu:absent"\n'
        )
        env = _base_env(tmp, ISC_MENU_RAW_URL=f"file://{raw}/component_menu.sh")
        result = _run_bash(script, env)
        assert "MENU_FAIL" in result.stdout, result.stdout
        assert "menu:absent" in result.stdout, result.stdout
        assert "manifest" in result.stderr.lower(), result.stderr
    print(None)


def test_menu_default_url_uses_pinned_ref_not_master():
    """The runtime's menu download default must use the pinned ref, not master.

    Parameters: none.
    Returns: None.
    """
    print("parameters=none")
    source = (REPO / "component_runtime.sh").read_text(encoding="utf-8")
    assert "/master/component_menu.sh" not in source, "mutable master ref still hardcoded"
    assert "ISC_MENU_RAW_URL" in source and "ISC_FUNCTIONS_REF" in source
    assert _pinned_ref() in source, "runtime must carry the pinned SHA fallback"
    print(None)


@log_call(get_logger("loader-integrity-tests", "loader_integrity_tests.log"))
def _selfcheck():
    """Trace marker so the integrity suite exercises the shared logging helper.

    Parameters: none.
    Returns: a fixed marker string.
    """
    print("parameters=none")
    result = "ok"
    print(result)
    return result


if __name__ == "__main__":
    _selfcheck()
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
