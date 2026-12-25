#!/usr/bin/env bash
# run_tests.sh - Run the framework test suite without changing system state.
#
# Usage:
#   bash tests/run_tests.sh

set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(dirname "$SCRIPT_DIR")"

echo "Syntax-checking shell sources..."
bash -n "$ROOT_DIR"/component_logging.sh "$ROOT_DIR"/component_menu.sh \
  "$ROOT_DIR"/component_menu_aggregate.sh "$ROOT_DIR"/component_menu_loop.sh \
  "$ROOT_DIR"/component_menu_render.sh "$ROOT_DIR"/component_menu_state.sh \
  "$ROOT_DIR"/component_menu_tty.sh \
  "$ROOT_DIR"/component_runtime.sh "$ROOT_DIR"/component_runtime_bootstrap.sh \
  "$ROOT_DIR"/component_runtime_manifest.sh "$ROOT_DIR"/component_runtime_menu.sh \
  "$ROOT_DIR"/component_runtime_operations.sh "$ROOT_DIR"/component_runtime_receipts.sh \
  "$ROOT_DIR"/component_runtime_state.sh \
  "$ROOT_DIR"/component_loader.sh "$ROOT_DIR"/installation_config.sh "$ROOT_DIR"/installer_helpers.sh "$ROOT_DIR"/rust_build_helpers.sh "$ROOT_DIR"/hotkey_capture.sh "$ROOT_DIR"/hotkey_text.sh "$ROOT_DIR"/monitor_layout.sh
python3 -m py_compile "$ROOT_DIR"/installation_config.py
bash -n "$ROOT_DIR"/install.sh "$ROOT_DIR"/lib/framework_install.sh "$ROOT_DIR"/installer/components.sh
python3 -m py_compile "$ROOT_DIR"/hotkey_capture.py "$ROOT_DIR"/hotkey_accelerator.py \
  "$ROOT_DIR"/hotkey_binding.py "$ROOT_DIR"/hotkey_cli.py "$ROOT_DIR"/hotkey_config.py \
  "$ROOT_DIR"/hotkey_evdev.py "$ROOT_DIR"/hotkey_tty.py "$ROOT_DIR"/hotkey_vocabulary.py \
  "$ROOT_DIR"/repeatable_fields.py "$ROOT_DIR"/monitor_layout.py
echo "  OK"

fail=0
for t in "$SCRIPT_DIR"/test_*.py; do
  [ -f "$t" ] || continue
  echo "Running $(basename "$t")..."
  python3 "$t" || fail=$((fail + 1))
done

if [ "$fail" -eq 0 ]; then
  echo "All tests passed."
else
  echo "$fail test file(s) failed." >&2
fi
exit "$fail"
