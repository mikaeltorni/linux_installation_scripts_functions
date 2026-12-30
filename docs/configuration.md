# Installer framework configuration and logging

[Back to the Linux Installation Scripts Functions README](../README.md)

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
| `MT_STACK_VERBOSE` | Set to `1` to print internal installer arguments and status codes on stderr. This does not change file logging. | `0` | Component loader, runtime, configuration export and menu |
| `ISC_LOG_DIR` / `ISC_LOG_NAME` / `ISC_LOG_LEVEL` / `ISC_LOG_TAG` | Log directory, file name, minimum level, context tag | `${SCRIPT_DIR:-$PWD}/.log` / `installer_components.log` / `debug` / `$ISC_REPO_NAME` else `framework` | `component_logging.sh` |
| `ISC_MENU_DEBUG` | `1` unlocks debug-only aggregate-menu actions (`[l] log state`) | unset | `component_menu_aggregate.sh` |
| `ISC_MONITOR_LIST` | Override monitor detection for headless runs and tests | auto-detected | `monitor_layout.sh` |
| `ISC_MENU_RAW_URL` | Override the pinned menu-engine download URL | pinned raw URL | `component_runtime.sh` |
| `ISC_CONFIG_NAME` / `ISC_CONFIG_REPO_ROOT` / `ISC_CONFIG_EXPLICIT` / `ISC_CONFIG_BASELINE_JSON` | Installation-config selection and provenance knobs | `default.json` / caller repo / `0` / unset | `installation_config.sh`, `component_runtime.sh` |
| `ISC_REPO_NAME` / `ISC_REPO_LABEL` / `ISC_CORE` / `ISC_PREFLIGHT` / `ISC_POSTFLIGHT` / `ISC_COMPONENTS` | Per-consumer runtime contract (name, label, hooks, component manifest) | `repo` / `installer` / unset / unset / unset / consumer-defined | `component_runtime*.sh` |
| `ISC_PREFLIGHT_REQUIRED` | Set to `1` to stop before installing components if preflight is missing or fails | `0` | `component_runtime_operations.sh` |
| `ISC_POSTFLIGHT_REQUIRED` | Set to `1` to fail installation if postflight is missing or fails after components run | `0` | `component_runtime_operations.sh` |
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


