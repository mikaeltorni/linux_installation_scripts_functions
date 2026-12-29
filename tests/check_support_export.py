"""Exercise exported shared framework support as an isolated, network-free consumer."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

root = Path(__file__).resolve().parents[1]
entrypoint = root / 'scripts/export_support.py'
with tempfile.TemporaryDirectory(prefix='installer-support-') as directory:
    temporary = Path(directory)
    consumer = temporary / 'consumer'
    consumer.mkdir()
    support = consumer / '.installer-support'
    command = [sys.executable, str(entrypoint), '--output', str(support)]
    result = subprocess.run(command, text=True, capture_output=True)
    assert result.returncode == 0, (result.stdout, result.stderr)
    document = json.loads((support / 'manifest.json').read_text())
    assert document['source_repository'] == 'https://github.com/mikaeltorni/linux_installation_scripts_functions'
    assert document['license'] == 'MIT'
    assert 'Permission is hereby granted' in (support / 'LICENSE.md').read_text()
    assert {'component_runtime.sh', 'component_menu.sh', 'installer_helpers.sh', 'installation_config.py', 'hotkey_capture.py', 'monitor_layout.py', 'bootstrap.sh'} <= set(document['files'])
    before = {path.name: path.read_bytes() for path in support.iterdir()}
    check = subprocess.run([*command, '--check'], text=True, capture_output=True)
    assert check.returncode == 0, (check.stdout, check.stderr)
    assert before == {path.name: path.read_bytes() for path in support.iterdir()}
    helper = support / "safe_system_action.sh"
    assert helper.stat().st_mode & 0o111 == 0o111
    helper.chmod(0o644)
    stale_mode = subprocess.run([*command, "--check"], text=True, capture_output=True)
    assert stale_mode.returncode == 2 and helper.stat().st_mode & 0o111 == 0
    repeated = subprocess.run(command, text=True, capture_output=True)
    assert repeated.returncode == 0 and before == {path.name: path.read_bytes() for path in support.iterdir()}
    assert helper.stat().st_mode & 0o111 == 0o111
    exported_mode = helper.stat().st_mode
    tools = temporary / 'tools'
    tools.mkdir()
    marker = temporary / 'network-used'
    for name in ('curl', 'wget', 'git'):
        file = tools / name
        file.write_text('#!/bin/sh\nprintf "%s\\n" "$0 $*" >> "$NETWORK_MARKER"\nexit 97\n')
        file.chmod(0o755)
    script = consumer / 'install.sh'
    script.write_text('''#!/bin/bash
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# Standard target-user environment every child installer defines before
# loading the shared helpers (run_as_target reads these).
TARGET_USER="$(id -un)"; TARGET_HOME="$HOME"
RUNTIME_DIR="/run/user/$(id -u)"; USER_BUS="unix:path=$RUNTIME_DIR/bus"; DISPLAY_VAL=":0"
source "$SCRIPT_DIR/.installer-support/bootstrap.sh"
isc_load_helpers
isc_activate_components
ISC_REPO_NAME=demo
ISC_COMPONENTS=("alpha|Alpha|on|apply_alpha")
apply_alpha() { printf 'alpha\\n' >> "$CALLS"; }
component_main "$@"
''')
    env = {key: value for key, value in os.environ.items() if not key.startswith(('ISC_', 'SUDO_'))}
    env.update(HOME=str(temporary / 'home'), XDG_CACHE_HOME=str(temporary / 'cache'), XDG_STATE_HOME=str(temporary / 'state'), PATH=str(tools) + ':/usr/bin:/bin', NETWORK_MARKER=str(marker), CALLS=str(temporary / 'calls'))
    env.pop('MT_STACK_VERBOSE', None)
    helper.chmod(0o644)
    listed = subprocess.run(['bash', str(script), '--list-components'], text=True, capture_output=True, env=env)
    assert listed.returncode == 0 and 'alpha\tAlpha\ton' in listed.stdout, (listed.stdout, listed.stderr)
    assert listed.stderr == '', listed.stderr
    assert helper.stat().st_mode & 0o777 == 0o644, "discovery changed helper permissions"
    helper.chmod(exported_mode)
    for setting in ('0', '1'):
        repeated_list = subprocess.run(['bash', str(script), '--list-components'], text=True,
                                       capture_output=True, env={**env, 'MT_STACK_VERBOSE': setting}, timeout=30)
        assert repeated_list.returncode == 0 and repeated_list.stdout == listed.stdout
        if setting == '1':
            assert 'arguments=' in repeated_list.stderr, repeated_list.stderr
        else:
            assert repeated_list.stderr == '', repeated_list.stderr
    assert not (temporary / 'calls').exists()
    installed = subprocess.run(['bash', str(script), '--select', 'alpha'], text=True, capture_output=True, env=env)
    assert installed.stderr == '', installed.stderr
    assert installed.returncode == 0, (installed.stdout, installed.stderr)
    assert (temporary / 'calls').read_text() == 'alpha\n'
    rejected = subprocess.run(['bash', str(script), '--unknown-option'], text=True, capture_output=True, env=env)
    assert rejected.returncode == 2 and 'ERROR: unknown option' in rejected.stderr, rejected.stderr
    assert len(rejected.stderr.splitlines()) == 1, rejected.stderr
    assert (temporary / 'calls').read_text() == 'alpha\n'
    assert not marker.exists(), 'Isolated consumer attempted a network download'
    assert helper.stat().st_mode == exported_mode
    cache = support / '__pycache__'
    cache.mkdir()
    (cache / 'consumer.pyc').write_bytes(b'generated bytecode')
    diagnostics = support / '.log'
    diagnostics.mkdir()
    (diagnostics / 'consumer.log').write_bytes(b'generated diagnostics')
    for extra in (['--check'], []):
        cached = subprocess.run([*command, *extra], text=True, capture_output=True)
        assert cached.returncode == 0, cached.stderr[-1000:]
        assert (cache / 'consumer.pyc').read_bytes() == b'generated bytecode'
        assert (diagnostics / 'consumer.log').read_bytes() == b'generated diagnostics'
    (support / 'component_menu.sh').write_text('changed\n')
    stale = subprocess.run([*command, '--check'], text=True, capture_output=True)
    assert stale.returncode != 0, 'Changed generated support was accepted'
    for bad in (['--output'], ['--unknown'], ['--output', str(root)]):
        rejected = subprocess.run([sys.executable, str(entrypoint), *bad], text=True, capture_output=True)
        assert rejected.returncode != 0, bad
print('PASS: licensed reproducible support export, exact verification, isolated framework consumer and rejection preserving state')
