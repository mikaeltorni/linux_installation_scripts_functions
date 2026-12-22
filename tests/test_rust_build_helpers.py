"""Exercise the shared Rust build helpers with isolated tools and sources."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

HELPERS = Path(__file__).resolve().parents[1] / 'rust_build_helpers.sh'
PRELUDE = r'''set -euo pipefail
REPO_ROOT="$PWD"; DIST_DIR="$REPO_ROOT/dist"; DIST_BIN="$DIST_DIR/demo"
log() { printf '%s\n' "$*" >&2; }
source "$HELPERS"
'''


class RustBuildHelperTests(unittest.TestCase):
    """Check each helper through a script that sources it like a builder."""

    def setUp(self):
        """Create a fake repository, home and restricted PATH.

        Parameters: self - fixture owner.
        Returns: None.
        """
        print(f'self={object.__repr__(self)}')
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        base = Path(temporary.name)
        self.repo, self.home, self.bin = base / 'repo', base / 'home', base / 'bin'
        for path in (self.repo / 'src', self.repo / 'dist', self.home, self.bin):
            path.mkdir(parents=True)
        for path in ('src/main.rs', 'Cargo.toml', 'Cargo.lock'):
            (self.repo / path).touch()
            os.utime(self.repo / path, (1000, 1000))
        for name in ('bash', 'find', 'head', 'dirname'):
            (self.bin / name).symlink_to(shutil.which(name))
        print(None)

    def tool(self, path, body='exit 0'):
        """Write an executable shell stub.

        Parameters: self - fixture owner; path - stub path; body - shell body.
        Returns: None.
        """
        print(f'self={object.__repr__(self)} path={path} body={body!r}')
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(f'#!{shutil.which("bash")}\n{body}\n')
        path.chmod(0o755)
        print(None)

    def run_helper(self, script, **extra):
        """Run a script after sourcing the helpers.

        Parameters: self - fixture owner; script - shell text; extra - environment.
        Returns: the completed process.
        """
        print(f'self={object.__repr__(self)} script={script!r} extra={extra!r}')
        env = {'PATH': str(self.bin), 'HOME': str(self.home), 'HELPERS': str(HELPERS), **extra}
        result = subprocess.run([str(self.bin / 'bash'), '-c', PRELUDE + script],
                                cwd=self.repo, env=env, text=True, capture_output=True)
        print(result)
        return result

    def test_dist_freshness(self):
        """A binary is fresh only when present and newer than every input.

        Parameters: self - fixture owner.
        Returns: None.
        """
        print(f'self={object.__repr__(self)}')
        self.assertEqual(self.run_helper('dist_is_fresh').returncode, 1)
        self.tool(self.repo / 'dist/demo')
        os.utime(self.repo / 'dist/demo', (2000, 2000))
        self.assertEqual(self.run_helper('dist_is_fresh').returncode, 0)
        for path in ('src/main.rs', 'Cargo.toml', 'Cargo.lock'):
            with self.subTest(path=path):
                os.utime(self.repo / path, (3000, 3000))
                self.assertEqual(self.run_helper('dist_is_fresh').returncode, 1)
                os.utime(self.repo / path, (1000, 1000))
        print(None)

    def test_container_engine_preference(self):
        """Docker is preferred, podman is the fallback, neither fails.

        Parameters: self - fixture owner.
        Returns: None.
        """
        print(f'self={object.__repr__(self)}')
        self.assertEqual(self.run_helper('container_engine').returncode, 1)
        for name in ('podman', 'docker'):
            self.tool(self.bin / name)
            self.assertEqual(self.run_helper('container_engine').stdout, f'{name}\n')
        print(None)

    def test_cargo_discovery(self):
        """Missing cargo fails; HOME cargo and the sandbox toolchain are found.

        Parameters: self - fixture owner.
        Returns: None.
        """
        print(f'self={object.__repr__(self)}')
        self.assertEqual(self.run_helper('ensure_cargo_on_path').returncode, 1)
        real = self.home.parent / 'real'
        self.tool(real / '.cargo/bin/cargo')
        (real / '.rustup').mkdir()
        found = self.run_helper(
            'ensure_cargo_on_path; printf "%s %s" "$CARGO_HOME" "$RUSTUP_HOME"',
            PATH=f'{self.bin}:{real}/.cargo/bin')
        self.assertEqual(found.stdout, f'{real}/.cargo {real}/.rustup')
        self.tool(self.home / '.cargo/bin/cargo')
        (self.home / '.rustup').mkdir()
        found = self.run_helper('ensure_cargo_on_path; command -v cargo')
        self.assertEqual(found.stdout, f'{self.home}/.cargo/bin/cargo\n')
        print(None)

    def test_reclaim_ownership(self):
        """Only a sudo run changes ownership, and a chown failure is reported.

        Parameters: self - fixture owner.
        Returns: None.
        """
        print(f'self={object.__repr__(self)}')
        calls = self.home / 'calls'
        self.tool(self.bin / 'chown', f'echo "$*" >> "{calls}"')
        for uid, owner in (('1000', 'demo'), ('0', ''), ('0', 'root')):
            with self.subTest(uid=uid, owner=owner):
                self.tool(self.bin / 'id', f'echo {uid}')
                result = self.run_helper('reclaim_build_artifacts_for_invoker', SUDO_USER=owner)
                self.assertEqual((result.returncode, calls.exists()), (0, False))
        self.tool(self.bin / 'id', 'echo 0')
        result = self.run_helper('reclaim_build_artifacts_for_invoker', SUDO_USER='demo')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(calls.read_text(), f'-R demo:demo {self.repo}/dist\n')
        self.tool(self.bin / 'chown', 'exit 1')
        result = self.run_helper('reclaim_build_artifacts_for_invoker', SUDO_USER='demo')
        self.assertEqual(result.returncode, 1)
        self.assertIn('could not chown', result.stderr)
        print(None)


if __name__ == '__main__':
    unittest.main()
