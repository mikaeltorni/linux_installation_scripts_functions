"""Export selection through the public runtime without truncating caller output."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory(prefix='framework-export-stream-') as directory:
    temporary = Path(directory)
    fixture = temporary/'install.sh'
    fixture.write_text('''#!/bin/bash
set -euo pipefail
SCRIPT_DIR="$FIXTURE_DIRECTORY"
source "$FRAMEWORK_ROOT/component_runtime.sh"
ISC_REPO_NAME=fixture
ISC_COMPONENTS=("alpha|Alpha|on|apply_alpha|detect_alpha||||apply_alpha|alpha_status")
# Keep the fixture operation free of external effects.
# Parameters: none. Returns: zero.
apply_alpha() { printf 'parameters=none\\n0\\n' >&2; }
# Expose any unexpected reads of machine configuration.
# Parameters: none. Returns: zero with a sample value.
alpha_status() {
    printf 'parameters=none\\n' >&2
    echo status >> "$FIXTURE_DIRECTORY/probes"
    printf 'local-value\\n'
    printf '0\\n' >&2
}
# Record detection calls while simulating a noisy implementation.
# Parameters: none. Returns: one because the component is absent.
detect_alpha() {
    printf 'parameters=none\\n'
    echo detect >> "$FIXTURE_DIRECTORY/probes"
    printf '1\\n'
    return 1
}
component_main "$@"
''')
    environment = dict(PATH=os.environ['PATH'], HOME=str(temporary/'home'),
                       XDG_STATE_HOME=str(temporary/'state'), XDG_CACHE_HOME=str(temporary/'cache'),
                       FRAMEWORK_ROOT=str(ROOT), FIXTURE_DIRECTORY=str(temporary))
    output = temporary/'combined-output'
    marker = b'earlier installation output\n'
    with output.open('wb') as stream:
        stream.write(marker)
        stream.flush()
        result = subprocess.run(['bash', str(fixture), '--export-selection'], env=environment,
                                stdout=stream, stderr=subprocess.PIPE, timeout=30)
    assert result.returncode == 0, result.stderr.decode(errors='replace')
    data = output.read_bytes()
    assert data.startswith(marker), ('export truncated prior caller output', data[:100])
    assert b'\0' not in data, 'export introduced holes in redirected output'
    document = json.loads(data[len(marker):])
    assert document['scope'] == 'standalone' and document['components']['alpha']['on'] == 1, document
    probes = temporary / 'probes'
    assert not probes.exists(), probes.read_text()
    configs = temporary / 'installation_configs'
    configs.mkdir()
    document['components']['alpha']['on'] = 0
    (configs / 'disabled.json').write_text(json.dumps(document))
    configured = subprocess.run(['bash', str(fixture), '--config', 'disabled.json', '--export-selection'],
                                env=environment, text=True, capture_output=True, timeout=30)
    assert configured.returncode == 0, configured.stderr
    assert json.loads(configured.stdout)['components']['alpha']['on'] == 0, configured.stdout
    assert not probes.exists(), probes.read_text()
    incomplete = temporary / 'incomplete'
    incomplete.mkdir()
    shutil.copytree(ROOT, incomplete, dirs_exist_ok=True,
                    ignore=lambda path, names: [name for name in names if not name.startswith('component_')])
    failed = subprocess.run(['bash', str(fixture), '--export-selection'],
                            env={**environment, 'FRAMEWORK_ROOT': str(incomplete)},
                            text=True, capture_output=True, timeout=30)
    assert failed.returncode != 0 and not failed.stdout and 'installation_config.sh' in failed.stderr, failed
    assert not probes.exists(), probes.read_text()
    result = subprocess.run(['bash', str(fixture), '--detect'], env=environment, text=True, capture_output=True, timeout=30)
    assert result.returncode == 0 and result.stdout == 'alpha\tabsent\n', (result.stdout,result.stderr)
    assert probes.read_text() == 'detect\n'
print('PASS: public selection export preserves preceding output and valid JSON on redirected stdout')
