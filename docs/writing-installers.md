# Use the Bash installer framework in your repository

[Back to the Linux Installation Scripts Functions README](../README.md)

This page is for people writing an `install.sh` on top of the framework. It covers the component manifest, the commands your installer gains, the menu keys, linked repositories and how the framework files are found.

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

Set `ISC_PREFLIGHT_REQUIRED=1` for setup such as a build that must succeed before
components run. A missing or failing hook returns status 2 and skips all
components and postflight. By default a failing hook warns and installation
continues. Empty selections skip the hook in either mode.

Set `ISC_POSTFLIGHT_REQUIRED=1` when final work must succeed. After one or more
components run, a missing or failing postflight returns status 2. Completed
component actions remain in place. By default a failing postflight warns
and continues. Empty selections skip postflight.

* `detect_fn` returns 0 when the component is already installed on this machine.
  Return 1 for absence. A higher status stops detection and menu preparation,
  and fails any dependent installation that relies on the check. Check for an
  optional file before searching it with `grep` so a missing file means absence.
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
successful uninstall. If the receipt is the only way to detect installation,
a failed write fails the component. With a live detector, a failed write only
warns. A failed receipt removal always fails the uninstall, including when
clearing the receipt is the only action.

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

`--reconfigure` requires at least one ID. If any requested component is absent
or its detector fails, the installer stops before applying the core or any
component. Use `--select` for a first install or `--select ""` for the core alone.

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


## Linked repository authentication

The component runtime accepts `--auth`, which exports `INSTALLER_AUTH=1` for
the selected components. Shared helpers use that flag for linked private setup
repositories:

- `ensure_linked_repository <label> <dir> <url>` uses an existing sibling
  checkout as it is by default.
- With `--auth` / `INSTALLER_AUTH=1`, the helper may run a non-prompting
  `git clone` for a missing checkout.
- With `INSTALLER_UPDATE_REPOS=1`, the helper runs a non-prompting `git pull`
  in an existing checkout and logs the commit before and after.
- Both operations are refused when the repository URL is not covered by
  `ISC_REPO_URL_ALLOWLIST`.
- Without auth, a missing linked repository returns non-zero with a clear
  message instead of prompting for GitHub credentials.
