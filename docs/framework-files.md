# Installer framework files and deployed modules

[Back to the Linux Installation Scripts Functions README](../README.md)

## What's here

| File | Purpose |
|---|---|
| `component_menu.sh` | Pure-Bash TUI engine: a two-level selection menu (repository rows with enable/disable, per-repository component submenus, and live `on/total` counts). No external dependencies. Entry facade: it declares the shared `CM_*` state and sources its `component_menu_*.sh` siblings (`_tty`, `_state`, `_render`, `_loop`, `_aggregate`) from the same directory. |
| `component_runtime.sh` | The per-repository installer contract: `--list-components`, `--select id,…`, `--default`, `--all`, an interactive submenu, and optional `ISC_CORE` / `ISC_PREFLIGHT` / `ISC_POSTFLIGHT` hooks. Entry facade: it keeps the guard, logging bootstrap, pinned ref and public entry points, and sources its `component_runtime_*.sh` siblings (`_bootstrap`, `_manifest`, `_receipts`, `_operations`, `_state`, `_menu`) from the same directory. |
| `hotkey_capture.py` | Shared interactive press-to-capture hotkey engine (CLI used by `hotkey_capture.sh`). Entry facade re-exporting the `hotkey_*.py` modules: `_vocabulary`, `_binding`, `_accelerator`, `_config`, `_tty`, `_evdev`, `_cli`. |
| `monitor_layout.sh` / `monitor-layout` | Shared display-monitor discovery. `monitor-layout list` and `monitor-layout count` print the same rows as the Python helper: `number<TAB>connector<TAB>name<TAB>primary<TAB>x<TAB>y<TAB>width<TAB>height`, numbered like GNOME Settings → Displays. `ISC_MONITOR_LIST` overrides detection for headless runs and tests. |
| `repeatable_fields.py` / `repeatable-fields` | Shared one-based row mutations for repository-owned configurators that add repeated values and edit boolean/group metadata. `isc_load_helpers` exports the Python module path as `ISC_REPEATABLE_FIELDS_PY`. The `repeatable-fields` command reads a JSON command script on stdin and prints `results` and `items`. |

```sh
printf '%s' '{"commands":[["add",{"source":"first"}],["set",1,"env","USE_FIRST"],["toggle",1,"startup"],["set-group",1,3]]}' | repeatable-fields
```

`add` returns the new one-based row number. `set`, `toggle`, and `set-group` return true or false. A negative group exits 1 and prints `group must be zero or greater`.

`installation-config` reads and writes the shared installation JSON. Its commands are `export --state-file PATH [--output PATH]`, `apply --config PATH --state-file PATH`, `diff --baseline PATH --current PATH`, and `roundtrip --state-file PATH`. `export` prints sorted JSON. `apply` writes the tab-separated state file. `diff` prints one change per line. `roundtrip` exits 0 when export and apply reproduce the same document. `is-empty`, `scope`, `repo-enabled`, and `component-ids` answer the installer's selection questions.

The installation JSON document (`installation_configs/*.json`, `schema_version: 1`) has a top-level `repo` name and a `components` object; each component entry carries `on`, `favorite`, `startup`, `sticky`, `uninstall`, `workspace`, and `config_value` flags. `--config NAME` loads `installation_configs/NAME` (give the full file name, such as `empty.json`; folders in the name are ignored); `default.json` and `empty.json` ship as the named baselines.

`hotkey-capture` converts and stores accelerator fields. Its commands are `accel`, `display`, `modifier`, `add-modifier`, `config-get`, and `config-set`. `hotkey-capture accel super+shift+s` prints `<Super><Shift>s`. Interactive press-to-capture remains the Python engine.

Component manifests may use a tenth `monitor` field (`1`-`9`, or `-` for none)
declaring the display monitor an application should open on. The shared submenu
shows `[m] monitor` for those rows and cycles the assignment `none → 1 → … → N`
over the detected monitors; the master installer serializes the result into the
per-application placement rules. The action is hidden when only one monitor is
detected, or when the layout cannot be read at all (no GNOME session bus).

Component manifests may use a ninth `configure_fn` field. The shared submenu
shows `[→] details` for those rows and invokes the repository-owned screen via
`--configure-component ID`; `--list-configurable-components` lets the aggregate
master menu discover the same nested screens without sourcing child internals.
| `component_loader.sh` | Resolves and activates the framework from a sibling checkout or by downloading it; exposes `isc_activate_components`. |
| `component_logging.sh` | Centralized, dependency-free leveled logging (`verbose`/`debug`/`info`/`warn`/`error`) written to a per-repository `.log/` file with timestamps and a context tag. Sourced automatically by the loader, runtime, and menu; degrades to silent no-ops when absent. |
| `installer_helpers.sh` | Shared install-time helpers (`run_as_target`, `msg`, `need_cmd`, `apt_install`, linked-repository auth gating, session-bus/root guards, and sudo-deferral reporting) loaded through `isc_load_helpers`; uses the same best-effort file logger. |
| `rust_build_helpers.sh` | Shared steps for a repository's `scripts/build_*.sh` Rust builder: cargo discovery, freshness check, container engine choice, and returning sudo-built output to the invoking user. The builder sets `REPO_ROOT`, `DIST_DIR`, `DIST_BIN` and a `log` function, then sources its own `.installer-support/rust_build_helpers.sh`. |
| `safe_system_action.sh` | Guarded reboot/poweroff entry point. Usage: `safe_system_action.sh reboot\|poweroff` (any other argument prints usage and exits 2). Plays an audible 10-to-1 countdown with an extended alert at 0; Ctrl+C/SIGTERM cancels before the action runs. Never call `systemctl reboot\|poweroff` or `loginctl` directly from installer code — always go through this wrapper. |
| `installation_config.sh` | Shell wrapper over `installation-config`/`installation_config.py`: reads and writes the shared installation JSON and tab-separated state file. |
| `hotkey_capture.sh` | Shell wrapper exposing `isc_hotkey_to_accelerator`, `isc_prompt_hotkey_field`, and `isc_prompt_modifier_field` (press-to-capture, active with `ISC_HOTKEY_INTERACTIVE=1`; conflicts reported via `ISC_HOTKEY_CONFLICTS_FN`). |
| `hotkey_text.sh` | Plain-Bash accelerator conversion and settings reads, sourced by `hotkey_capture.sh`. `isc_hotkey_field_values CONFIG KEY DEFAULT [KEY DEFAULT]...` resolves many fields with one file read and prints one value per line. |
| `logging_utils.py` | Centralized Python logging helper for repository maintenance scripts and tests; provides idempotent `.log/` file logging and the standard `log_call` tracing decorator. |
| `install.sh` | Component-based installer that deploys this framework as selectable modules (core always installed; menu/runtime/helpers optional, default-on). |
| `installer/components.sh` | This repository's optional-module manifest consumed by the shared runtime. |
| `lib/framework_install.sh` | The deploy functions (`isc_install_core` and one per optional module) invoked by `install.sh`. |


## Background terminal output preservation

The `tmux-background-output` command preserves background diagnostics without
unlimited tmux memory growth. Its commands are `record --file FILE`,
`start --target SESSION:WINDOW --archive-dir DIR [--cwd DIR] -- COMMAND`, and
`prune --archive-dir DIR`.
`record` appends gzip members from stdin. `start` bounds
the window history to 2000 lines and archives the previous pane output.
The Python module remains for callers that import the file directly.

```sh
python3 tmux_background_output.py start --target demo:monitor \
  --archive-dir "$HOME/.local/state/demo/scrollback" --cwd "$HOME/projects/demo" \
  -- bash monitor.sh
python3 tmux_background_output.py record --file output.gz < console-output.txt
python3 tmux_background_output.py prune --archive-dir "$HOME/.local/state/demo/scrollback"
gzip -cd "$HOME/.local/state/demo/scrollback/"*.gz | less -R
python3 -m unittest discover -s tests -p test_tmux_background_output.py
python3 -m unittest discover -s tests -p test_scrollback_retention.py
```

`start` requires an existing session and a dedicated single-pane background
window (created if missing). It snapshots existing scrollback, attaches a raw
output recorder, and starts the supplied command in a 2,000-line grid. A larger
old grid is replaced only after preservation; an already bounded pane keeps its
ID. Other windows and global history settings are untouched. `--cwd` is optional.
`record` appends stdin bytes as independently finalized gzip members, limiting
its working buffer to 64 KiB and keeping previous members readable after a
recorder interruption. Archive filenames are unique and files are private.
Snapshot/live archives may overlap. Previously discarded tmux rows cannot be recovered.

Recording rotates at 8 MiB of compressed data per file. Each archive directory
keeps the newest diagnostics within **256 MiB, 64 files and seven days**, pruning
older recorder-owned output/snapshot files on startup and while recording. These
are maximum bounds; a busy monitor can fill the budget sooner than seven days.
An oversized legacy archive keeps its newest complete gzip members from the last
8 MiB, dropping an incomplete final member. Migration reads only this bounded
tail, so multi-gigabyte files need no full decompression. Files outside the
recorder's timestamped naming pattern, directories and symlinks are untouched.

`prune` applies this policy immediately without restarting or altering tmux.
Writers and pruning share a directory lock; each write closes its file before
unlocking, preventing continued writes into deleted files. `record --file FILE`
can rotate into additional timestamped output archives in FILE's parent directory;
read the directory's gzip files in filename order to include those segments.
Use a dedicated diagnostic directory. An arbitrary initial FILE is rotated but
is not eligible for directory pruning unless it follows the recorder's naming
pattern. Retention changes only background diagnostic archives; other panes and
agent conversation history keep their existing limits.

Both the native `tmux-background-output` binary and the Python entrypoint use the
same recorder implementation. The native binary embeds that implementation and
requires `python3`; recording compresses in-process through Python's standard
library rather than starting a gzip subprocess for every chunk. The installed
framework includes the Python source for consumers that copy it directly.
The Python entrypoint prints function diagnostics; tmux redirects the recorder's
stdout. The native recorder keeps stdout empty and emits diagnostics on stderr.


## Installing this repository as modules

Like every other repository in the chain, this one ships a component-based
`install.sh` that deploys its features as selectable, installable modules. It
copies the framework into a stable, network-independent location (by default the
loader's offline download cache,
`${XDG_CACHE_HOME:-$HOME/.cache}/installation_scripts/components`; override with
`ISC_INSTALL_DIR`) so a consuming installer can resolve the framework even with
no source checkout present.

```bash
bash install.sh                  # interactive submenu on a TTY, else defaults
bash install.sh --default        # core + all default-on modules, no prompts
bash install.sh --all            # core + every module, no prompts
bash install.sh --select menu    # core + exactly these module ids
bash install.sh --list-components  # print: id<TAB>label<TAB>default[<TAB>section[<TAB>requires]]
```

**Core (always installed, never deselectable).** Installed unconditionally so
the framework core works no matter which optional modules are chosen:

| File | Why it is core |
|---|---|
| `component_loader.sh` | The bootstrap/resolver — without it nothing can locate the framework. |
| `component_logging.sh` | Shared Bash leveled file logger (logging is required). |
| `logging_utils.py` | Shared Python logging helper (logging is required). |
| `safe_system_action.sh` | Shared safety boundary for every reboot and poweroff request. |

**Optional modules (default-on, fully customizable).** Each is one selectable
component in `installer/components.sh`:

| Component id | File | Purpose |
|---|---|---|
| `menu` | `component_menu.sh` + `component_menu_*.sh` | Interactive two-level selection menu engine (facade plus its modules). |
| `runtime` | `component_runtime.sh` + `component_runtime_*.sh` | Per-repository `--list-components`/`--select`/`--default`/`--all` contract (facade plus its modules). |
| `installer_helpers` | `installer_helpers.sh` + `hotkey_capture.py` + `hotkey_*.py` | Shared install-time helpers (`run_as_target`, `apt_install`, …) and the hotkey-capture engine (facade plus its Python modules). |

Deselecting an optional module only means that file is not deployed locally; a
consuming installer still fetches it on demand through `component_loader.sh`, so
nothing breaks — the core always resolves and the rest downloads when needed.

Every entry file (`component_menu.sh`, `component_runtime.sh`, `hotkey_capture.py`)
is a thin facade that loads its sibling modules from its own directory, so the
flat layout produced by `scripts/export_support.py` into `.installer-support`
(and the loader's download cache) works unchanged: every `component_menu_*.sh`,
`component_runtime_*.sh` and `hotkey_*.py` module is listed in the export and
in the integrity manifest, and all sibling references are directory-relative.


