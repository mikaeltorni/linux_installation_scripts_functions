# Linux Installation Scripts Functions — Bash installer component framework

This repository is part of [Mt_stack](https://github.com/mikaeltorni/mt_stack), a collection of independent Linux setup projects.

[![Last commit](https://img.shields.io/github/last-commit/mikaeltorni/linux_installation_scripts_functions)](https://github.com/mikaeltorni/linux_installation_scripts_functions/commits/master)
[![Commit activity](https://img.shields.io/github/commit-activity/m/mikaeltorni/linux_installation_scripts_functions)](https://github.com/mikaeltorni/linux_installation_scripts_functions/graphs/commit-activity)
[![Issues](https://img.shields.io/github/issues/mikaeltorni/linux_installation_scripts_functions)](https://github.com/mikaeltorni/linux_installation_scripts_functions/issues)

Linux Installation Scripts Functions is a Bash installer component framework for building terminal menus, selecting setup modules, and packaging offline support.

It gives your `install.sh` a selection menu, a common set of command-line options and checksum-verified downloads, so you only write the functions that install your own components. It is for people writing installers for Ubuntu and similar Linux systems. If you only want to install software, start from [MT Stack](https://github.com/mikaeltorni/mt_stack) instead.

[Quickstart](#bash-installer-component-framework-quickstart) · [Installation](#install-the-bash-framework-modules) · [Use it in your installer](#use-the-framework-in-your-own-bash-installer) · [Configuration](#configure-the-installer-framework) · [FAQ](#bash-installer-component-framework-faq) · [MT Stack project guide](https://github.com/mikaeltorni/mt_stack#related-linux-setup-projects) · [MIT License](LICENSE.md)

![Terminal output from the installer query, showing component IDs, labels and default states.](docs/component-catalog.png)

## What the Bash installer framework gives you

- **A terminal menu** for choosing components, with no extra packages.
- **One command-line contract** for every installer: list, select, reconfigure, detect and uninstall.
- **Install detection** through your own check or an automatic receipt, a small file recording that a component was installed.
- **Shared helpers** for running commands as the desktop user, installing apt packages, capturing hotkeys and choosing monitors.
- **Verified downloads**: files fetched on demand are pinned to a commit and checked against SHA-256 hashes before they run.
- **Offline support copies** that you can ship inside your own repository.

It is a library for installers. It is not a package manager, and it does not install desktop applications by itself.

## Requirements

- **Tested on:** Ubuntu 24.04.5 LTS (x86_64), as part of the MT Stack installers.
- Linux with `bash`, `python3` and `git`.
- `curl` or `wget` when framework files must be downloaded.
- No root access for the framework's own modules.
- Cargo (Rust) is optional. With it, `--default` also builds small helper commands into `~/.local/bin/`.

This repository depends on no other setup repository.

## Bash installer component framework quickstart

Look at the available modules without installing anything:

```bash
git clone https://github.com/mikaeltorni/linux_installation_scripts_functions.git
cd linux_installation_scripts_functions
bash install.sh --list-components
bash install.sh --export-selection
```

The first command lists module IDs, labels and defaults. The second prints the resolved selection as JSON.

## Install the Bash framework modules

Installers find the framework in a neighbouring checkout or download it when needed, so this step is optional. Installing puts the files in a fixed location for offline use:

```bash
bash install.sh --default
```

The default location is `${XDG_CACHE_HOME:-$HOME/.cache}/installation_scripts/components`. The loader, the logging helpers and the safe reboot wrapper are always installed. These modules are optional and on by default:

| Module | What it adds |
| --- | --- |
| `menu` | Interactive selection menu |
| `runtime` | The shared command-line contract |
| `installer_helpers` | Install-time helpers and hotkey capture |

- **Choose modules:** `bash install.sh --select menu,runtime`, or run `bash install.sh` for the menu.
- **Verify:** `bash install.sh --detect` prints `installed` or `absent` for each module. If a detector fails, the command reports the component on stderr and exits unsuccessfully. Discard any partial listing.
- **Update:** run `git pull`, then `bash install.sh --default` again.
- **Uninstall:** `bash install.sh --uninstall menu,runtime,installer_helpers` only clears the install receipts. To remove the files as well, delete the install directory shown above. Installers that need them will download them again. If Cargo was available, also delete `repeatable-fields`, `installation-config`, `monitor-layout`, `tmux-background-output` and `hotkey-capture` from `~/.local/bin/`.

If a required receipt cannot be written or removed, the command fails even if the component action already ran. Check permissions on the receipt directory before retrying.

You can also install it through [MT Stack](https://github.com/mikaeltorni/mt_stack), which offers this repository alongside the other setup projects.

## Use the framework in your own Bash installer

Describe your components in `installer/components.sh`:

```bash
ISC_REPO_NAME="example_repo"
ISC_REPO_LABEL="Example"
ISC_COMPONENTS=(
  "feature_a|Human label for A|on|install_feature_a|detect_feature_a|uninstall_feature_a"
)
```

Each entry is an ID, a label, a default (`on` or `off`) and the names of your install, detect and uninstall functions. Then load the framework from your `install.sh`, after defining `SCRIPT_DIR` and those functions:

```bash
ISC_FN_DIR="${ISC_FUNCTIONS_DIR:-$SCRIPT_DIR/../linux_installation_scripts_functions}"
ISC_FUNCTIONS_REF="${ISC_FUNCTIONS_REF:-33d7d1306ec15a46ac11523c540008efc132af08}"
if [ -f "$ISC_FN_DIR/component_loader.sh" ]; then
  source "$ISC_FN_DIR/component_loader.sh"
else
  source <(curl -fsSL "https://raw.githubusercontent.com/mikaeltorni/linux_installation_scripts_functions/${ISC_FUNCTIONS_REF}/component_loader.sh")
fi
isc_activate_components
source "$SCRIPT_DIR/installer/components.sh"
component_main "$@"
```

Keep the full commit SHA. A branch name such as `master` can change what your users run.

Your installer now accepts these options:

| Option | Result |
| --- | --- |
| none | Open the menu in a terminal and stop if it cannot load. Without a terminal, use the configured selection or defaults. |
| `--default`, `--all`, `--select a,b` | Install the defaults, everything, or the named components |
| `--reconfigure a,b`, `--uninstall a,b` | Reconfigure one or more installed components, or remove the named components |
| `--list-components`, `--detect` | Show components or their install state |
| `--config NAME.json`, `--export-selection` | Load a saved selection or print it as JSON |
| `--list-configurable-components`, `--list-select-configure-components`, `--list-component-config-values`, `--configure-component ID` | List or open component settings |
| `--auth` | Allow authenticated Git access for linked repositories |
| `--help` | Show the usage text |

Set `ISC_PREFLIGHT_REQUIRED=1` in your installer when components depend on successful setup. A missing or failed setup hook stops the install before any component runs.
Set `ISC_POSTFLIGHT_REQUIRED=1` when installation also needs a successful final step.

The [guide to writing installers](docs/writing-installers.md) covers hooks, sections, dependencies, settings and menu keys. To ship the framework with your project, see [generated standalone installer support](docs/standalone-support.md).

## Configure the installer framework

Every variable is optional.

| Variable | Default | What it does |
| --- | --- | --- |
| `ISC_INSTALL_DIR` | `${XDG_CACHE_HOME:-$HOME/.cache}/installation_scripts/components` | Where this installer puts the modules |
| `ISC_FUNCTIONS_DIR` | unset | Use this framework checkout |
| `ISC_FUNCTIONS_REF` | pinned commit SHA | Commit used for downloads |
| `ISC_FUNCTIONS_REFRESH` | `0` | `1` downloads cached files again |
| `ISC_RECEIPT_DIR` | `${XDG_STATE_HOME:-~/.local/state}/isc/receipts/<repo>` | Where install receipts are stored |
| `ISC_CONFIG_NAME` | `default.json` | File name of the saved selection to load from `installation_configs/`, including `.json` |
| `MT_STACK_VERBOSE` | `0` | Set to `1` to show framework diagnostics on stderr. Errors and prompts remain visible by default. |
| `ISC_LOG_DIR` | `.log/` beside the running installer | Log directory |
| `ISC_LOG_LEVEL` | `debug` | Lowest level logged: `verbose`, `debug`, `info`, `warn` or `error` |
| `INSTALLER_AUTH` | `0` | `1` allows cloning missing linked repositories |
| `INSTALLER_UPDATE_REPOS` | `0` | `1` allows `git pull` in existing linked repositories |

The [configuration and logging reference](docs/configuration.md) lists the remaining variables, including those for installer authors and tests.

## Bash installer component framework FAQ

### How do I see what modules the framework installer can deploy?

Run `bash install.sh --list-components`. It prints the module IDs, labels and whether each is on by default.

### How do I get the selected modules as JSON?

Run `bash install.sh --export-selection` from the checkout to print the manifest defaults as JSON. Add `--config NAME.json` to apply a saved selection before printing. Export skips installed-state and configuration status checks. It fails if the configuration module is unavailable.

### Where does a framework install put its files?

They go to `${XDG_CACHE_HOME:-$HOME/.cache}/installation_scripts/components`. Set `ISC_INSTALL_DIR` to use another directory.

### Why is the curl|bash download pinned to a commit SHA?

A branch such as `master` can change after you publish your installer. A full commit SHA always names the same code. The loader also checks each framework file against `.installer-support/manifest.json` before using it, and stops on a mismatch.

### Can an owner discover installer components offline?

Yes. Ship the generated support package in your repository and source its `.installer-support/bootstrap.sh`. No network or framework checkout is needed.

### How do I check whether a packaged support copy matches this source?

Run `python3 scripts/export_support.py --output /path/to/owner/.installer-support --check`. It verifies the files, manifest, license and execute permissions on `safe_system_action.sh` without changing the copy. Discovery leaves permissions unchanged. If verification reports stale permissions, run the same export command without `--check` to restore them.

### Why does the installer say it could not resolve the framework?

It found no local copy and could not download one. Clone this repository beside yours, set `ISC_FUNCTIONS_DIR` to a checkout, or restore network access. A SHA-256 error means a file did not match its expected hash, so nothing from that download was run.

## Development and related Linux setup projects

- [Framework files and modules](docs/framework-files.md) describes each source file, the command-line helpers and terminal output recording.
- [Development and tests](docs/development.md) explains how to run the test suite.
- [Linux Installation Setup](https://github.com/mikaeltorni/linux_installations_setup) and [Linux Programming Setup](https://github.com/mikaeltorni/linux_programming_setup) are installers built on this framework.

## License

Released under the [MIT License](LICENSE.md). The software comes without warranty; read the [disclaimer](DISCLAIMER.md) before relying on it.
