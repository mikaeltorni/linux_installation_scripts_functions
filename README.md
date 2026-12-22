# Linux Installation Scripts Functions — Bash installer component framework

This repository is part of [Mt_stack](https://github.com/mikaeltorni/mt_stack), a collection of independent Linux setup projects.

[![Last commit](https://img.shields.io/github/last-commit/mikaeltorni/linux_installation_scripts_functions)](https://github.com/mikaeltorni/linux_installation_scripts_functions/commits/master)
[![Commit activity](https://img.shields.io/github/commit-activity/m/mikaeltorni/linux_installation_scripts_functions)](https://github.com/mikaeltorni/linux_installation_scripts_functions/graphs/commit-activity)
[![Issues](https://img.shields.io/github/issues/mikaeltorni/linux_installation_scripts_functions)](https://github.com/mikaeltorni/linux_installation_scripts_functions/issues)

Linux Installation Scripts Functions is a Bash installer component framework for building terminal menus, selecting setup modules, and packaging offline support.

Use the framework when several Bash installers need the same component menu, installation detection, and offline bootstrap.

[Installation guide](#bash-installer-component-framework-quickstart) · [MT Stack project guide](https://github.com/mikaeltorni/mt_stack#related-linux-setup-projects) · [MIT License](LICENSE.md)

## Inspect the installer components

On Ubuntu, list the installer components and their defaults before choosing what to install.

```bash
git clone https://github.com/mikaeltorni/linux_installation_scripts_functions.git
cd linux_installation_scripts_functions
bash install.sh --list-components
```

The catalog gives the component ID, label, and default state for each selection.

![Terminal output from the installer query, showing component IDs, labels and default states.](docs/component-catalog.png)

[Module installation](#installing-this-repository-as-modules) · [Consumer setup](#how-a-repository-uses-it) · [Generated support](#generated-standalone-installer-support) · [Tests](#tests) · [MIT license](#license)

## Bash installer component framework quickstart

From the framework checkout, list the optional modules and export the resolved
selection as JSON:

```bash
bash install.sh --list-components
bash install.sh --export-selection
```

The list includes the terminal menu, component runtime, and installer helpers.
Both queries preserve the deployment cache.

The framework is the source for shared tooling used by the
`installation_scripts`
setup chain. Standalone owners can ship the generated MIT-licensed library
subset in `.installer-support/` for offline discovery. Maintainers can also
override the framework checkout during development.

## Requirements

- **Tested on:** Ubuntu 24.04.5 LTS (x86_64). as part of the Mt_stack installer stack.
- Linux with bash, git, and curl — the loader downloads files over HTTPS and verifies each one against a pinned SHA-256 manifest before sourcing it; no root needed for user-level modules

## Repository dependencies

This repository **is** the shared installer component framework, so it depends
on no other setup repository. Every component-aware installer in the chain
depends on *it* — loaded from a sibling checkout when present, otherwise
downloaded on demand — so a missing checkout never blocks an installation.

See the [public MT Stack project guide](https://github.com/mikaeltorni/mt_stack#related-linux-setup-projects) for standalone installation options.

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

The installation JSON document (`installation_configs/*.json`, `schema_version: 1`) has a top-level `repo` name and a `components` object; each component entry carries `on`, `favorite`, `startup`, `sticky`, `uninstall`, `workspace`, and `config_value` flags. `--config NAME` loads `installation_configs/NAME.json` (or a direct path); `default.json` and `empty.json` ship as the named baselines.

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

## Linked repository authentication

The component runtime accepts `--auth`, which exports `INSTALLER_AUTH=1` for
the selected components. Shared helpers use that flag for linked private setup
repositories:

- `ensure_linked_repository <label> <dir> <url>` uses an existing sibling
  checkout as-is by default.
- With `--auth` / `INSTALLER_AUTH=1`, the helper may run non-prompting
  `git pull` for an existing checkout or non-prompting `git clone` for a
  missing checkout.
- Without auth, a missing linked repository returns non-zero with a clear
  message instead of prompting for GitHub credentials.

## How a repository uses it

A consuming repository declares a small component manifest
(`installer/components.sh`) and, from its `install.sh`, loads this framework and
hands control to it:

```bash
# Load the shared installer component framework (single source of truth).
ISC_FN_DIR="${ISC_FUNCTIONS_DIR:-$SCRIPT_DIR/../linux_installation_scripts_functions}"
# Pin the exact framework commit: the full SHA recorded as source_revision in
# .installer-support/manifest.json. Never curl|bash a mutable branch such as
# master — the loader verifies every downloaded file against that manifest's
# sha256 entries before sourcing it and aborts on any mismatch.
ISC_FUNCTIONS_REF="${ISC_FUNCTIONS_REF:-33d7d1306ec15a46ac11523c540008efc132af08}"
if [ -f "$ISC_FN_DIR/component_loader.sh" ]; then
  source "$ISC_FN_DIR/component_loader.sh"
else
  source <(curl -fsSL "https://raw.githubusercontent.com/mikaeltorni/linux_installation_scripts_functions/${ISC_FUNCTIONS_REF}/component_loader.sh")
fi
isc_activate_components
source "$SCRIPT_DIR/installer/components.sh"   # repo-specific manifest
component_main "$@"
```

The manifest maps component ids to the installer's own step functions. Each
entry is
`id|label|default|install_fn[|detect_fn[|uninstall_fn[|section[|requires[|configure_fn[|config_status_fn]]]]]]`;
the trailing fields are optional:

```bash
ISC_REPO_NAME="example_repo"
ISC_REPO_LABEL="Example repository"
ISC_CORE="install_example_core"        # optional, ALWAYS runs first (see below)
ISC_PREFLIGHT="ensure_session_bus"     # optional, runs once before components
ISC_POSTFLIGHT="report_sudo_required"  # optional, runs once after components
ISC_COMPONENTS=(
  "feature_a|Human label for A|on|install_feature_a|detect_feature_a|uninstall_feature_a"
  "feature_b|Human label for B|off|install_feature_b|||Models"
  "feature_b_status|B status bar|on|install_b_status|||Models|feature_b"
)
```

### Core vs. optional components

Only genuinely optional features belong in `ISC_COMPONENTS`. A `default` of `on`
means *pre-selected*, not *mandatory* — the user can always deselect it, and
`--select ''` selects nothing at all. Whatever a repository must install to be
useful at all (its CLI, its extension, its service) therefore has to live
outside the manifest:

```bash
ISC_CORE="install_example_core"   # always runs, even for --select ''
```

`ISC_CORE` runs once, first, before the preflight and before any component, and
its failure is fatal (`component_main` returns 2 and installs no components, so
nothing is layered on top of a broken core). It must be idempotent: every
install, re-run, and reconfigure invokes it. Calling the core function directly
from the repository's own `main()` before `component_main "$@"` is equally
valid.

Do **not** express the core as `ISC_PREFLIGHT`. The preflight deliberately fires
only in front of the first component that actually runs, so that a no-op run
stays a no-op — which means a blank selection skips it and the core would never
be installed. Keep `ISC_PREFLIGHT` for per-run environment setup (session bus,
device selection) and `ISC_POSTFLIGHT` for end-of-run summaries.

* `detect_fn` returns 0 when the component is already installed on this machine.
  When omitted, detection falls back to an **install receipt** — a marker file
  the runtime writes automatically after the install function succeeds (under
  `${XDG_STATE_HOME:-~/.local/state}/isc/receipts/<repo>/<id>`), so detection
  works for every component with no extra code. Installers that load
  `run_as_target` write and remove default receipts as the desktop user.
  An explicit `ISC_RECEIPT_DIR` uses the installer's own identity.
* `uninstall_fn` reverses the installation. When omitted, the component cannot be
  reversed from the menu; its `[u]` action only clears the receipt (a safe,
  non-destructive fallback for components whose reversal would be ambiguous).
* `section` is a visual heading only. Components remain selectable rows and
  execute in manifest order; repositories can put a `Models` section first
  without introducing pseudo-components.
* `requires` is a comma-separated list of component ids. A dependent row can be
  selected only when every requirement is selected in the same run or detected
  as already installed. Requirements must precede dependents in manifest order.
* `configure_fn` opens a repository-owned typed/details screen when the user
  presses RIGHT. `config_status_fn` is side-effect free and prints the current
  friendly value shown in brackets, such as `[Super+W]`; the menu labels the
  action `(→ rebind)`.

For hotkeys, `isc_prompt_hotkey_field` accepts multiple modifiers plus exactly
one key, while `isc_prompt_modifier_field` accepts exactly one modifier. Both
persist validated values for standalone and aggregate master installers.

The runtime writes a receipt after each successful install and clears it after a
successful uninstall, so install state stays accurate across runs.

### Resulting command-line contract

```bash
bash install.sh                  # interactive submenu on a TTY, else defaults
bash install.sh --default        # install all default-on components, no prompts
bash install.sh --all            # install every component, no prompts
bash install.sh --select a,b     # install exactly these component ids
bash install.sh --reconfigure a  # re-apply (idempotent re-run) of these ids
bash install.sh --uninstall a,b  # uninstall exactly these component ids
bash install.sh --list-components  # print: id<TAB>label<TAB>default[<TAB>section[<TAB>requires]]
bash install.sh --list-configurable-components
bash install.sh --list-component-config-values  # id<TAB>friendly current value
bash install.sh --configure-component a         # open a nested field/details screen
bash install.sh --detect         # print: id<TAB>installed|absent
```

In the interactive submenu, already-installed components show a `✓`; `space`
selects an installed component for **reconfigure** (`~`), `[u]` marks it for
**uninstall** (`✗`), `[r]` marks every installed component for reconfigure,
`[f]` toggles GNOME dock favourite selection, and `[s]` toggles launch at
desktop login for app components that expose the corresponding metadata. Rows
show `F`, `S`, or `FS` when either or both app actions are selected. Editable
rows show their current value in brackets; RIGHT opens the rebind/details field.
The footer is derived from loaded component metadata: navigation and toggle
remain universal, while RIGHT, favourite, startup, workspace, all-workspaces,
and uninstall hints appear only when at least one row supports that action.
This keeps application actions out of non-application repositories without
hardcoding repository names in the menu engine.

In the aggregate master menu, setting `ISC_MENU_DEBUG=1` exposes `[l] log state`.
That action writes a quiet snapshot of every repository and component state
(selected, installed, pending reconfigure, pending uninstall, or absent) to the
framework log file without printing the dump into the TUI.

### Menu key bindings

| Key | Action |
| --- | --- |
| Up/Down arrows | Move the selection |
| Space | Toggle the highlighted repository/component |
| Enter | Apply the current selection |
| `q` / Escape | Cancel (no install or removal) |
| `a` / `n` | Select all / none |
| `u` | Mark an installed component for uninstall (`✗`) |
| `r` | Mark every installed component for reconfigure |
| `f` | Toggle GNOME dock favourite for app rows (master menu) |
| `s` | Toggle launch-at-login for app rows (master menu) |
| `m` | Cycle the display monitor assignment for rows with a `monitor` field |
| `1`–`9` | Assign workspace number (master menu) |
| Right arrow (`→`) | Open a row's details/configure screen when it has one |
| `l` | Log state snapshot (only with `ISC_MENU_DEBUG=1`) |

## Resolution order

`isc_activate_components` looks for the framework in this order:

1. `$ISC_COMPONENT_LIB_DIR` (explicit override)
2. `$ISC_FUNCTIONS_DIR` (explicit path to this repo)
3. `$SCRIPT_DIR/../linux_installation_scripts_functions` (sibling checkout)
4. `$HOME/projects/linux_installation_scripts_functions` (default checkout)
5. download into `$XDG_CACHE_HOME/installation_scripts/components`

In the `installation_scripts` clean-install chain this repository is cloned as a
sibling, so installers resolve it locally with no network call. Standalone, a
single repository downloads the framework on demand into the cache (step 5).

Downloads are pinned and hash-verified. The default `ISC_FUNCTIONS_REF` is the
full commit SHA recorded as `source_revision` in
`.installer-support/manifest.json` — not a mutable branch — and after each
framework file is downloaded, its sha256 is checked against the corresponding
manifest entry **before** anything is sourced. A hash mismatch, a missing
manifest, or a missing manifest entry aborts the whole load (fail closed); the
manifest used is the repo-local one at `.installer-support/manifest.json`
under the framework root or vendored copy. `ISC_FUNCTIONS_REF`,
`ISC_FUNCTIONS_RAW` and `ISC_FUNCTIONS_REPO` remain available to select a
different ref or a private mirror, but they only choose where files are fetched
from — verification against the manifest still applies. The menu engine that
`component_runtime.sh` downloads when no local `component_menu.sh` exists
(`_isc_load_menu`) is pinned and verified the same way.

## Environment variables

`ISC_` is the sanctioned environment-variable prefix of this framework. It is
already the established in-use prefix, vendored into every consumer's
`.installer-support` support package, so framework-owned variables keep the
`ISC_` prefix (they are not renamed). This repository owns the support package
source (`installer_helpers.sh`, `safe_system_action.sh`, …); consumers receive
changes when they regenerate `.installer-support` via
`scripts/export_support.py`.

The framework's own environment knobs (all read with a default, so every one is
optional):

| Variable | Meaning | Default | Read in |
| --- | --- | --- | --- |
| `ISC_INSTALL_DIR` | Deployment target for framework modules | `${XDG_CACHE_HOME:-$HOME/.cache}/installation_scripts/components` | `install.sh`, `lib/framework_install.sh` |
| `ISC_RECEIPT_DIR` | Install-receipt root (one subdirectory per repository) | `${XDG_STATE_HOME:-~/.local/state}/isc/receipts/` | `component_runtime_receipts.sh` |
| `ISC_COMPONENT_LIB_DIR` | Explicit override for the framework support directory | `$ISC_FUNCTIONS_DIR` | `component_loader.sh`, `installer_helpers.sh`, `component_runtime*.sh` |
| `ISC_FUNCTIONS_DIR` | Explicit path to this framework checkout | repo of the caller | `component_loader.sh`, `standalone_bootstrap.sh` |
| `ISC_FUNCTIONS_REPO` / `ISC_FUNCTIONS_RAW` / `ISC_FUNCTIONS_REF` / `ISC_FUNCTIONS_REFRESH` | Download source, raw base URL, pinned ref, and refresh flag for the hash-verified fallback | owner repo / `raw.githubusercontent.com` / pinned commit SHA / `0` | `component_loader.sh`, `component_runtime.sh` |
| `ISC_FUNCTIONS_PINNED_REF` | Pinned full commit SHA downloads are verified against | `33d7d1306ec15a46ac11523c540008efc132af08` | `component_loader.sh`, `component_runtime.sh` |
| `ISC_LOG_DIR` / `ISC_LOG_NAME` / `ISC_LOG_LEVEL` / `ISC_LOG_TAG` | Log directory, file name, minimum level, context tag | `${SCRIPT_DIR:-$PWD}/.log` / `installer_components.log` / `debug` / `$ISC_REPO_NAME` else `framework` | `component_logging.sh` |
| `ISC_MENU_DEBUG` | `1` unlocks debug-only aggregate-menu actions (`[l] log state`) | unset | `component_menu_aggregate.sh` |
| `ISC_MONITOR_LIST` | Override monitor detection for headless runs and tests | auto-detected | `monitor_layout.sh` |
| `ISC_MENU_RAW_URL` | Override the pinned menu-engine download URL | pinned raw URL | `component_runtime.sh` |
| `ISC_CONFIG_NAME` / `ISC_CONFIG_REPO_ROOT` / `ISC_CONFIG_EXPLICIT` / `ISC_CONFIG_BASELINE_JSON` | Installation-config selection and provenance knobs | `default.json` / caller repo / `0` / unset | `installation_config.sh`, `component_runtime.sh` |
| `ISC_REPO_NAME` / `ISC_REPO_LABEL` / `ISC_CORE` / `ISC_PREFLIGHT` / `ISC_POSTFLIGHT` / `ISC_COMPONENTS` | Per-consumer runtime contract (name, label, hooks, component manifest) | `repo` / `installer` / unset / unset / unset / consumer-defined | `component_runtime*.sh` |
| `ISC_EXPORT_MANIFEST_DEFAULTS` | Export manifest defaults instead of prompting | `0` | `component_runtime_state.sh`, `scripts/generate_installation_configs.sh` |
| `ISC_REPO_URL_ALLOWLIST` | URL prefixes `ensure_linked_repository` may clone (fail closed) | `https://github.com/mikaeltorni/` | `installer_helpers.sh` |
| `ISC_HOTKEY_INTERACTIVE` / `ISC_HOTKEY_CONFLICTS_FN` | Enable press-to-capture hotkey prompts; conflict-check callback | `0` / unset | `hotkey_capture.sh` |
| `ISC_CAPTURE_TRANSCRIPT` | Transcript file for headless hotkey-capture tests | unset | `hotkey_tty.py` |
| `ISC_SAFE_SYSTEM_ACTION_BEEP_FILE` | Beep sound file for the guarded reboot/poweroff countdown | built-in `sounds/command.mp3` candidates | `safe_system_action.sh` (renamed from `SAFE_SYSTEM_ACTION_BEEP_FILE`, which is still honored as a legacy fallback) |

Shared cross-repo installer-framework variables (used together with the master
installer in `installation_scripts` and the per-repo `lib/` helpers, so they are
intentionally NOT renamed to a per-repo prefix):

| Variable | Meaning | Default | Read in |
| --- | --- | --- | --- |
| `INSTALLER_AUTH` | `1` permits non-prompting authenticated git clone (`--auth`) | `0` | `installer_helpers.sh` |
| `INSTALLER_UPDATE_REPOS` | `1` allows `git pull` of existing linked checkouts | `0` | `installer_helpers.sh` |
| `TARGET_USER` / `TARGET_HOME` | Desktop user whose session the installer targets | `${SUDO_USER:-$USER}` / passwd home | `install.sh`, `installer_helpers.sh` |
| `RUNTIME_DIR` / `USER_BUS` / `DISPLAY_VAL` | Session runtime dir, D-Bus address, display for `run_as_target` | `/run/user/<uid>` / `unix:path=…/bus` / `${DISPLAY:-:0}` | `install.sh`, `installer_helpers.sh` |
| `PROJECTS_DIR` / `SCRIPT_DIR` | Projects root and script directory conventions | `$HOME/projects` / script location | `scripts/generate_installation_configs.sh`, all entry points |

Generic system variables (`PATH`, `HOME`, `USER`, `DISPLAY`, `XDG_*`, `LANG`, …)
and third-party tool variables (e.g. `RUSTUP_HOME`, `CARGO_HOME`) are out of
scope and unchanged.

### "Variable already exists" notification

`installer_helpers.sh` (and the generated `.installer-support` copy) provides
`isc_env_var_notice VAR [overwrite|keep]`, which checks the current environment,
`~/.bashrc`, `~/.profile`, `~/.zshrc`, `/etc/environment`,
`systemctl --user show-environment`, and `~/.config/environment.d/*.conf`, and
prints a `Notice: <VAR> already exists in <where> (current value: …) - the
installer will overwrite/keep it` line for each existing definition. This
repository's `install.sh` calls it for the framework knobs above before applying
its own defaults, so consumers get the same helper when they regenerate their
support package.

## Logging

Every framework entry point records leveled, timestamped diagnostics through
`component_logging.sh`. Logs are written to a file (never the terminal, so the
TUI is never corrupted) and the directory is created on demand:

| Variable | Default | Purpose |
|---|---|---|
| `ISC_LOG_DIR` | `${SCRIPT_DIR:-$PWD}/.log` | Directory for log files (the consuming repo's `.log/`). |
| `ISC_LOG_NAME` | `installer_components.log` | Log file name within `ISC_LOG_DIR`. |
| `ISC_LOG_LEVEL` | `debug` | Minimum level recorded (`verbose` < `debug` < `info` < `warn` < `error`). |
| `ISC_LOG_TAG` | `$ISC_REPO_NAME`, else `framework` | Context tag added to each line. |
| `ISC_MENU_DEBUG` | unset | Set to `1` to unlock debug-only aggregate-menu actions such as `[l] log state`. |

Related framework variables used across loader, runtime, menu, and helpers:

| Variable | Purpose |
| --- | --- |
| `ISC_COMPONENT_LIB_DIR` / `ISC_FUNCTIONS_DIR` / `ISC_FUNCTIONS_REPO` / `ISC_FUNCTIONS_REF` / `ISC_FUNCTIONS_RAW` / `ISC_FUNCTIONS_REFRESH` | Explicit framework checkout/pin overrides for development and the old setup chain; downloads are verified against the pinned `source_revision` and sha256 manifest. |
| `ISC_INSTALL_DIR` | Deployment target for framework modules (default `${XDG_CACHE_HOME:-$HOME/.cache}/installation_scripts/components`). |
| `ISC_RECEIPT_DIR` | Install-receipt root (default `${XDG_STATE_HOME:-~/.local/state}/isc/receipts/`; one subdirectory per repository). |
| `ISC_MONITOR_LIST` | Override monitor detection for headless runs and tests. |
| `ISC_REPO_URL_ALLOWLIST` | Restricts which repository URLs `ensure_linked_repository` may clone; `--auth` / `INSTALLER_AUTH=1` gates authenticated actions. |
| `ISC_HOTKEY_INTERACTIVE` / `ISC_HOTKEY_CONFLICTS_FN` | Enable press-to-capture hotkey prompts and supply the conflict-check callback. |

Log files are runtime artifacts and are git-ignored via `.log/`. Logging is
best-effort: a read-only filesystem or missing `date` never aborts an installer.

## Tests

```bash
bash tests/run_tests.sh
```

The tests are simulation-only: they exercise the contract, the menu count
helpers, and loader resolution with a synthetic manifest in isolated Bash
subprocesses. No packages are installed and no desktop settings change.

## License

See [`LICENSE.md`](LICENSE.md).

## Disclaimer

This software is provided under the MIT License on an **“as is”** basis, without warranties of any kind. To the maximum extent permitted by applicable law, the authors and copyright holders shall not be liable for any claims, damages, losses, or other liability arising from the use of this software.

You are solely responsible for determining whether this software is suitable, safe, lawful, and appropriate for your intended use. Unless explicitly stated otherwise, this project is general-purpose software and is not designed, tested, certified, or approved for safety-critical, medical, automotive, aviation, industrial-control, life-support, cybersecurity-critical, financial-critical, or other high-risk use cases.

The authors and copyright holders make no guarantees regarding security, reliability, availability, correctness, compliance, non-infringement, or fitness for any particular purpose.

This notice is intended to clarify the nature of the project and does not impose additional restrictions beyond the MIT License.

## Bash installer component framework FAQ

### How do I see what modules the framework installer can deploy?

Run `bash install.sh --list-components`. It prints the module IDs, labels,
and default enablement.

### How do I get the selected modules as JSON?

Use `bash install.sh --export-selection` from the framework checkout.
The export reports the resolved standalone selection while leaving the
deployment cache untouched.

### Where does a framework install put its files?

The default path is `${XDG_CACHE_HOME:-$HOME/.cache}/installation_scripts/components`.
Set `ISC_INSTALL_DIR` to use a separate deployment directory.

### Why is the curl|bash download pinned to a commit SHA?

A mutable ref such as `master` lets any pushed change alter what `curl | bash`
executes. The documented command therefore pins the full commit SHA from
`.installer-support/manifest.json` (`source_revision`), and the loader verifies
each downloaded framework file's sha256 against that manifest before sourcing
it — a mismatch aborts the install instead of running unverified code.

### Can an owner discover installer components offline?

An owner can ship the generated support package and source
`.installer-support/bootstrap.sh` in its installer. The packaged loader
resolves the framework from that checkout.

### How do I check whether a packaged support copy matches this source?

Run the documented `scripts/export_support.py` command with the package's
`--output` directory and add `--check`. The check compares the explicit
library subset, manifest, license, and file contents.

## Generated standalone installer support

`python3 scripts/export_support.py --output /path/to/owner/.installer-support`
creates the explicit MIT library subset used by standalone owner installers.
`--check` verifies exact packaged files and content; `--help` shows usage.
The package contains LICENSE.md, bootstrap.sh and a manifest with source
provenance, a content-addressed source fingerprint and SHA-256 file hashes.
Regenerate consumers from this owner; do not hand-edit generated copies.
Recognized real runtime cache/log directories are retained; symlinks and unknown
package entries are rejected. Keep application source outside these packages.

```bash
python3 scripts/export_support.py --output /path/to/owner/.installer-support
python3 scripts/export_support.py --output /path/to/owner/.installer-support --check
```

Owners source `.installer-support/bootstrap.sh`, activate components and declare
their manifest. Explicit `ISC_COMPONENT_LIB_DIR` / `ISC_FUNCTIONS_DIR` overrides
remain supported; ordinary bootstrap needs neither network access nor a sibling
checkout. Bash and Python 3 provide the packaged configuration/menu helpers.

The shared `component_main` entrypoint accepts raw arguments once and routes
converted modes/config/auth and ready ID arrays to operations. Its interface is
`--help`/`-h`, `--list-components`, `--default`, `--all`, `--select IDs`,
`--reconfigure IDs`, `--uninstall IDs`, `--detect`, `--export-selection`,
`--config NAME`, `--auth`, `--list-configurable-components`,
`--list-select-configure-components`, `--list-component-config-values` and
`--configure-component ID`. Value flags also accept `--option=value`.
No arguments open the common menu on a terminal or apply the active config
without one. Explicit empty install selections retain owner core/preflight
behavior; empty removal does nothing. Detection reports installed/absent.
Missing/extra operands, conflicting modes and unknown/duplicate component IDs
reject before core/component mutations. Queries do not install anything.

Terminal plans and explicit CLI selections share converted ID validation and
installation/removal operations. Owners whose cores need bare-call Bash error
semantics can call `isc_route_readonly_args` for complete early parsing, then
`isc_plan_install` before their core. `ISC_PLAN_ACTION` is install/remove/cancel;
`ISC_PLAN_APPLY_IDS` and `ISC_PLAN_UNINSTALL_IDS` are ready arrays. Run the core
only for install and apply the accepted plan through `_isc_apply_plan` with
`ISC_ARGUMENT_ORIGIN`; do not parse the raw command or menu output again.
Plan before piping output to a log so the terminal stays available.

Removal runs callbacks in reverse manifest order. A missing removal callback
clears only its receipt; actual resources/settings remain and live detection
can still report them installed. Keep detector diagnostics on stderr; query
stdout carries metadata/JSON only. Configuration-status callbacks must not build
or install helpers. Reboot/poweroff helpers must never execute in verification.

Focused regressions: `python3 tests/check_lifecycle_contract.py`,
`python3 tests/check_menu_lifecycle.py`, `python3 tests/check_export_stream.py`,
and `python3 tests/check_support_export.py`; retained tests: `python3 -m pytest -q`.
