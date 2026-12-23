# Dotfiles

Some examples here:
[https://github.com/zdharma-continuum/zinit-configs](https://github.com/zdharma-continuum/zinit-configs)

## Installation

The `server` profile uses prebuilt CLI binaries and does not require
`build-essential` or `autoconf`.
Its Neovim configuration uses standard syntax highlighting and the default
Telescope sorter, without compiling Tree-sitter parsers or `fzf-native`.

The `desktop` profile includes [Gear Lever for AppImages](#desktop-appimages).
Choose which AppImages to install on each machine.

```bash
git clone https://github.com/zewelor/dotfiles && cd dotfiles && make install
```

`make base` installs the core packages and Zinit, but does not install `mise`.
The desktop profile bootstraps the official standalone `mise` into
`~/.local/bin/mise` via `make mise`, using a versioned release installer whose
SHA-256 is pinned in `Makefile`. Server installs do not require `mise`; Ansible
manages it and its configuration on opted-in hosts. When both mise and that
configuration exist, `update-all` upgrades server tools within their declared
versions: `latest` advances, while exact pins stay pinned. It does not self-update
mise, prune server tools, or rewrite configuration. The installer and
`update-all` always use `~/.config/mise` for the target user, independently of
the calling shell's `MISE_CONFIG_DIR`. Server updates read only the managed
`~/.config/mise/config.toml` from the target user's home, ignoring home-level
and system overrides. Linked server config files or directories must be repaired
manually before updating. Desktop updates include `config.local.toml`. The server `mise-local`
helper refuses changes because server tools are declared in Ansible inventory.
Zinit, mise and Neovim updates in `update-all` keep their command output quiet on
success. On any nonzero exit code, the failed command's combined stdout/stderr
is printed alongside its failure status; no persistent log files are created.
The base Stow package ignores `.config/mise`;
only the desktop installer creates the local override and links both mise
config files into `~/.config/mise`. Renovate
checks the bootstrap monthly and updates the release version together with the
installer's SHA-256. `.zshenv` exposes mise and its shims through a static
`PATH` without prompt or directory-change hooks. Zinit only manages shell
plugins and the small intentional CLI exceptions. In an interactive install,
press Enter to apply the dotfiles or type `n` to cancel. Each Stow package still
has to pass its dry run before linking. For automation, set both values explicitly:

```bash
DOTFILES_PROFILE=server DOTFILES_STOW_CONFIRM_APPLY=1 ./install
```

Run `./install --help` or `make install-help` to list individual sections.
For example, `make install-vault` runs the interactive Vault prompts and
requires the rclone template from the private submodule. Individual sections
read the saved profile from `~/.zshrc.d/profile.zsh`; set it first with
`./install --section profile`. Desktop-only sections refuse the server profile.
Stow sections retain their dry-run and apply confirmation. Run `make install-ai`
after the `private` section. The AI setup installs the missing
`engineering`, `infra`, `planning-and-writing`, `media`, and `memory` plugins from
`zewelor/agents-skills` for each available Codex or Antigravity CLI and keeps
existing plugin versions and enabled states. Plugin setup requires `jq`.
Reading an existing Codex `config.toml` requires system Python 3.11 or newer.
Client configuration also runs when either CLI is absent. To refresh an older
Codex marketplace catalog, run `codex plugin marketplace upgrade zewelor`
before retrying. To update an Antigravity package, run `agy plugin install` with
its GitHub plugin folder URL.
The `tools` section refreshes shell completions after installing tools.
Both installation profiles prepare missing Neovim plugins when Neovim >= 0.11.3
is available. Desktop also prepares declared tools through mise; server installs
only its lightweight plugin set without mise or parser compilation. Older hosts keep
the Vim fallback and continue the remaining installation stages.
`make install-neovim` runs the setup separately with a saved desktop or server
profile, base configuration and Neovim >= 0.11.3. Desktop also requires mise.
`update-all` upgrades declared mise tools through its regular mise stage and
updates Neovim plugins separately. Stow links the global dprint configuration
from `.config/dprint/dprint.jsonc`; settings and plugin versions are managed in
this repository. Desktop installation prepares the declared formatter plugins
without changing their pins. `update-all` updates those pins to the latest
published versions, then prepares the cache. The config changes remain in the
checkout for review and commit. Ordinary editor startup does not install or
update tools. Mise owns the maintained tools; Mason is not loaded, and existing
Mason packages are not automatically removed. See the
[Neovim tool ownership and prerequisites](.config/nvim/README.md#instalacja-i-utrzymanie).
`make skills` runs the same private section, including its saved desktop profile,
base-directory prerequisites, submodule update, Stow confirmation and Herdr setup.
Full installation selects a profile in memory and saves it only after the login
shell check and Stow confirmation. Cancelling before that point leaves the saved
profile unchanged. `./install --section profile` deliberately saves the selection
immediately. A profile change selects future behavior; it does not remove existing
desktop tools or links, and a saved profile is not proof of a completed install.
When present, generated `~/.zshrc.d/profile.zsh` and `editor.zsh` must be
regular local files; other shell includes may be symlinks.

These dotfiles assume configuration under `~/.config`; relocating it through
`XDG_CONFIG_HOME` is not supported by the installer or shell helpers.
`~/.config` must be a real directory for every account, including root. Linking
the entire directory into this repository redirects application runtime writes
into the checkout. The installer rejects an existing directory symlink; repair
it before installing, preserving individual managed config links and keeping
runtime files in the account's own configuration directory.

The base Stow package uses `--no-folding` to create real directories and link
managed files individually. Before linking, the installer rejects directory
symlinks at paths corresponding to directories in the repository's `.config`
tree, including mise. The explicit exception is `~/.config/nvim`: the base
installer links that entire static directory to the repository, independently
of Stow. New Neovim modules are then visible without reinstalling links. Plugins,
lockfiles, undo and other maintained Neovim state live under the data/state
directories instead. An existing link to this checkout is accepted; any other
existing Neovim path is preserved and stops installation until manually migrated.
See [Neovim directory link migration](docs/config-directory-links.md#neovim-directory-link-migration)
and the [rationale and other candidates](docs/config-directory-links.md).
Existing directory links elsewhere are not automatically
migrated. For an older installation, preserve local runtime files, replace the
directory links with real directories, and link only repository-managed files
before retrying. Adding an ignore rule does not stop writes through an existing
link. On servers, keep mise configuration local and let Ansible manage it; the
base package still excludes mise and does not create its directory.

Atuin configuration and its theme live in `prv/.config/atuin/` and are stowed
only for the desktop profile. The theme directory remains a real directory.
The private section also links Foot configuration and desktop user units; run it
before `make install-desktop`.
When upgrading from the old public locations, inspect and remove the old managed
file links before running the private section. Stow stops on those stale links;
it does not replace them automatically.

### Desktop AppImages

The full `desktop` installation and `make install-desktop-assets` both reuse
an existing user or system installation of Gear Lever. If needed, the installer
installs Flatpak via APT, adds Flathub and installs Gear Lever system-wide.

To add an application such as Music Assistant to the desktop menu, download
its AppImage and use the `gearlever` Zsh alias in a new shell.

```zsh
gearlever --integrate /path/to/app.AppImage
gearlever --list-installed --json
gearlever --list-updates
```

`update-all` updates Flatpaks first, then runs Gear Lever to update integrated
AppImages. After a successful Flatpak update, it removes unused dependencies
and warns about remaining unsupported runtimes. Cleanup and listing errors
appear in the final failure summary.

If the installed list shows `"manager": null`, open `gearlever` and
configure the application's update source.

On desktop, Flatpak directories under `~/.var/app` that match the private
configuration must be real directories. The installer creates missing ones and
rejects links so application runtime files stay outside the checkout; managed
files remain links to the repository.

## Shell completions

`./install` and `update-all` run `bin/update-shell-completions` after installing
or updating tools. It caches Zsh completions for installed commands listed
in [`cached_completion_tools`](.zsh/helpers.zsh). For Fabric, it downloads the
completion script from the matching release tag. Shell startup only
registers cached files. A failed refresh leaves the previous completion file
intact and returns an error.

Refresh stops mise project discovery before the caller's directory, so invoking
it from the dotfiles checkout does not load the checkout's desktop tool
declarations. It uses `~/.config/mise`, including
`config.local.toml`, while preserving explicit global/system config overrides
passed by the caller.

After a manual tool install or upgrade (including direct `mise install` or
`mise upgrade`), run `make -C ~/dotfiles completions`, then open a new shell.
Missing tools are skipped; missing cache is not generated during shell startup.

### Just recipe arguments

With cached `just` completion and `jq`, Tab reads recipe options and optional
`complete` metadata from `just --no-dotenv --json`. This is a convention of
[the Zsh completer](.zsh/lib/_just_recipe). For example,

```just
[metadata("complete", "name", "dirs", "themes", "info.yaml")]
[metadata("complete", "variant", "yaml-keys", "name", "variants")]
[arg("variant", long="variant")]
preview name variant="":
    @echo Preview
```

- `dirs` suggests direct subdirectories of `themes/` beside the justfile.
  Omit `"info.yaml"` to include directories without a marker file.
- `yaml-keys` uses the selected positional argument `name` to suggest keys
  from the `variants` mapping in `themes/<name>/info.yaml` for `--variant`.
  It requires a marker file and Mike Farah’s `yq`.

For recipes that forward Ansible arguments, add
`[metadata("complete", "-l", "ansible-hosts", "inventory", "openwrt_firmware")]`.
Tab after `-l `, `--limit ` or `--limit=` reads `inventory/hosts` with Mike Farah’s
`yq`. It suggests hosts from `all.children.openwrt_firmware` and its direct
child groups, including references to sibling groups. This reads static YAML
only and does not resolve dynamic inventories or deeper groups.

Use single path components. Tab skips symlinks and never invokes a recipe.

## Shell startup

Interactive Zsh loads the shell configuration in this order.

| Order | File or pattern | Purpose |
| --- | --- | --- |
| 1 | `~/.zshenv` | Adds `~/.local/bin` and mise shims to `PATH`, including in non-interactive shells. |
| 2 | `~/.zshrc` | Loads `~/.zsh/helpers.zsh` and the saved profile from `~/.zshrc.d/profile.zsh` if present. |
| 3 | `~/.zsh/*.zsh` | Loads shared modules directly in this directory, skipping subdirectories. |
| 4 | `~/.zshrc.d/*.zsh` | Put machine-specific settings here, including local additions to `PATH`. |
| 5 | `~/.zsh/_after_local/*.zsh` | Loads shared modules that depend on local settings. |

Use `_after_local` when a module checks for a command as it loads. For example,
if a local file adds `yt-dlp` to `PATH`, the YouTube module can then find it
and define `yt_search`.

Terminal titles expand Zsh prompt escapes and resolve the remote hostname using
shell parameters. Existing completion-cache directories and matching SSH-agent
symlinks are reused without running `mkdir`. The desktop glibc compatibility
check uses shell string expansion; unsupported libc checks retain the existing
fzf history fallback.

On desktop, Zsh limits native history to 10,000 entries for Up and vi navigation
only after Atuin starts a session and binds both `Ctrl-R` and `/` to search.
This startup check does not query the Atuin database.
If Atuin cannot start a session in a new shell,
`Ctrl-R`, `/` and autosuggestions use native history. Open a new shell after
an Atuin failure. Sourcing `~/.zshrc` can leave its old bindings in memory.

Servers and desktops without a working Atuin setup use a limit of 100,000 entries.
To keep older entries, back up `${XDG_STATE_HOME:-$HOME/.local/state}/zsh/history`
before switching. Zsh can trim it on exit. Atuin stores its own history
separately and supplies autosuggestions on supported desktops.

The first completion request (Tab, Ctrl+D or `=` in normal mode) initializes
completion and handles that same keypress. This may take longer on a fresh
install or when Zsh rebuilds its completion dump. Scripts that source `.zshrc`
without a terminal still get completions immediately. Syntax highlighting and
autosuggestions load in the background. If a completion is renamed without
changing the file count, run `zinit compinit` and open a new shell.

Both profiles use Zsh’s native vi mode. Open a new shell after migrating from
`zsh-vi-mode`. A blinking bar marks insert mode and a block marks normal mode
in terminals that support cursor shapes. Use `Esc` and `i` to switch modes.
Atuin keeps `Ctrl-R` in insert mode and `/` in normal mode when available.

- Use `y`, `yy` or `Y` to copy and `p` or `P` to paste from Zsh’s cut buffer.
  On Wayland, yanks without a register also copy through `wl-copy`. Deleting
  or changing text leaves the system clipboard alone. With `wl-paste`, use
  `gp` or `gP` in normal mode to paste system text after or before the cursor.
- Use `ci"` or `ci(` to change text inside quotes or parentheses.

See [the startup profiling report](docs/shell-startup-profile.md) for measurements
and verification limits.

## Health Checks & Testing

Use the built-in health checks and regression test suite before or after bigger changes:

```bash
make test    # run offline regression tests
make doctor  # fast offline checks, including required gem sources
make verify  # deeper environment drift checks for the current machine
```

- `make test` automatically discovers `*_test.zsh` and `*_test.py` files in
  `tests/`, as well as `prv/tests/` when the private submodule is available.
  Some Stow integration tests create real links in temporary test directories;
  they do not apply the configuration to your home directory.
- `make doctor` is meant to stay fast and offline; it runs syntax checks, stow dry-runs, tool availability, mise gem source validation, and the offline Vault helper suite.
- `make verify` runs all `make doctor` checks plus interactive shell startup and local workstation state verification.

Every `gem:*` entry in `.config/mise/config.toml` and the optional
`config.local.toml` must declare an explicit HTTPS `source`, for example:

```toml
"gem:example" = { version = "latest", source = "https://rubygems.org/" }
```

This avoids automatic `gem sources` discovery during version resolution.
Validation uses `/usr/bin/python3` with Python 3.11+ (`tomllib`), without
starting mise or Ruby. It runs when you invoke `make doctor` or `make verify`;
it does not intercept direct mise commands.

### Shell requirement (zsh)

The `./install` script aborts if your **login shell** is not `zsh` to avoid the common “installed but nothing changed” confusion when the user stays in `bash` (e.g. on Raspberry Pi OS).

Switch your login shell to zsh:

```bash
chsh -s "$(command -v zsh)"
```

Then log out and log back in (or reboot).

**Override (not recommended):**

```bash
DOTFILES_ALLOW_NON_ZSH_SHELL=1 ./install
```

**Font locations**:

- **Current user** (default): `~/.local/share/fonts/`
- The tracked JetBrains Mono Nerd Font set contains only `Regular`, `Bold`,
  `Italic`, and `BoldItalic`. `make update-fonts` preserves that four-style set.

## Local customizations

In interactive Zsh, `codex` keeps the current working directory and gives the
CLI a private temporary directory under `/var/tmp` by default. The wrapper
checks the directory's filesystem type before starting Codex and refuses
`tmpfs`, `ramfs`, and `hugetlbfs` or a filesystem type it cannot determine.
The wrapper attempts to remove the directory when the client returns. An
uninterrupted run passes through the client's exit status. The host's
temporary-file cleanup policy can remove leftovers after an interruption or
a cleanup failure. An explicit `TMPDIR` stays under the caller's control.

`cdxtmp` creates a temporary directory, changes the current shell into it, and
starts Codex. After Codex exits, the shell stays there and session files remain
available; remove the directory manually when it is no longer needed.

On interactive desktop installs, the optional Vault step generates
`~/.zshrc.d/envs.zsh` from all variables in `shell_envs/envs.zsh` and these
additional fields:

| Vault path | Field | Environment variable |
| --- | --- | --- |
| `secret/auth/feedway` | `api_token` | `FEEDWAY_API_TOKEN` |
| `secret/auth/sourcetap` | `MCP_AUTH_TOKEN` | `SOURCETAP_MCP_TOKEN` |

The file identifies each source path in a comment. The supplied Vault token
needs read access to all three paths. Missing fields, duplicate variable names,
or failed reads leave the previous file unchanged. The local `~/.zshrc.d`
directory must be a real directory, not a symlink. A new shell reads the
refreshed values; already running processes retain their existing environment.

## Terminal emulators

- Foot is the only managed terminal emulator and the KDE default.
- Its configuration is stowed from `prv/.config/foot/` to `~/.config/foot/` and uses the transparent Catppuccin Latte theme.
- On desktop installs, `./install` offers to install `foot` with `foot-terminfo` when it is missing.

## rclone NAS mount (desktop only)

The install script can configure rclone to mount a NAS via WebDAV with local caching. This is useful for remote access over VPN where NFS/SMB performance suffers from latency.

### Setup

During `./install`, answer **Y** to "Would you like to setup rclone with password from Vault?"

The password is fetched from Vault at `secret/configs/rclone` (key: `nas_pass`).

**Requirements**: Mount point `/mnt/nas` must exist. The install script does not
create it; create it manually if needed:

```bash
sudo mkdir -p /mnt/nas && sudo chown $USER:$USER /mnt/nas
```

Also ensure `user_allow_other` is enabled in `/etc/fuse.conf` for the `--allow-other` mount option.

### Files

| File | Description |
|------|-------------|
| `prv/.config/rclone/rclone.conf.template` | Template in git (without password) |
| `prv/.config/systemd/user/rclone-nas.service` | Desktop systemd service (stow symlinks it) |
| `~/.config/rclone/rclone.conf` | Generated config (with password, not in git) |

The generated configuration has mode `0600`. Its parent directories must be real
directories, and an existing configuration must be a regular local file.
Failed reads, rendering, or publication preserve the previous configuration and
remove the temporary file. A directory at the final file path is rejected.

### Testing

```bash
# List NAS root
rclone lsd nas:/

# List specific folder
rclone ls nas:/Multimedia/Music

# Check mount status
systemctl --user status rclone-nas.service

# Manual mount (if service not running)
rclone mount nas:/ /mnt/nas --vfs-cache-mode full --vfs-cache-max-size 5G
```

### Systemd service

The service auto-starts on login and mounts NAS to `/mnt/nas`:

```bash
# Enable (done by install script)
systemctl --user enable --now rclone-nas.service

# Restart after config changes
systemctl --user restart rclone-nas.service

# View logs
journalctl --user -u rclone-nas.service -f
```

### Vault secret

Password is stored in Vault at `secret/configs/rclone` (key: `nas_pass`, obscured format).

Generate obscured password: `rclone obscure "your_plaintext_password"`

## Storage Box media SMB automount (desktop only)

The Storage Box media share is mounted independently from the existing rclone
NAS mount. It uses native kernel CIFS through the private HAProxy relay and does
not require rclone:

```text
//storage-media.svc.lan/<storagebox_media_username> -> /mnt/storagebox/media
```

The setup reads `storagebox_media_username` and `storagebox_media_password`
from `secret/auth/hetzner` in Vault. It manages only the generated user secret:
`~/.config/storagebox/media.credentials`, with directory mode `0700` and file
mode `0600`. The credentials are never stored in Git or printed.

Requirements:

- `curl` and `jq` for reading Vault;
- `cifs-utils` for the eventual CIFS mount;
- the management VPN/relay when testing DNS and the mount.

During `./install`, answer **Y** to:

```text
Would you like to setup Storage Box media? [y/N]
```

Answering **N** or pressing Enter skips the feature completely: no helper,
DNS, Vault, file, or `sudo` operation is attempted. Answering **Y** reuses an
existing `VAULT_TOKEN` or prompts for it, refreshes the credentials, and prints
only the missing manual actions. The helper never runs `sudo`, edits
`/etc/fstab`, creates the mountpoint, or mounts the share.

Initial setup stays under `./install`. To rerun only this setup or rotate its
credentials later, call the stowed helper directly:

```bash
~/bin/setup-storagebox-media-mount
```

If private Stow has not completed yet, rerun `./install` instead.

Add the canonical line below with `sudoedit /etc/fstab`, replacing `<username>`
with `storagebox_media_username` from Vault if the helper has not printed the
concrete line yet:

```fstab
//storage-media.svc.lan/<username> /mnt/storagebox/media cifs credentials=/home/omen/.config/storagebox/media.credentials,uid=1000,gid=1000,forceuid,forcegid,file_mode=0644,dir_mode=0755,iocharset=utf8,vers=3.1.1,seal,rw,nosuid,nodev,_netdev,x-systemd.automount,x-systemd.idle-timeout=15min,x-systemd.mount-timeout=30s,nofail 0 0
```

Use the numeric UID and GID printed by `id -u` and `id -g` if they differ from
`1000`. `x-systemd.automount` makes systemd generate the mount and automount
units from `fstab`; `x-systemd.idle-timeout=15min` attempts to unmount the share
after 15 idle minutes, while `x-systemd.mount-timeout=30s` bounds a failed mount
attempt. `_netdev` treats it as a network mount and `nofail` keeps an unavailable
relay from blocking boot.

After adding or changing the line, activate the generated automount and trigger
it before running the read/write canary. `daemon-reload` regenerates the units
but does not start a newly added automount in the current boot:

```bash
sudo install -d -m 0755 /mnt/storagebox/media
sudo systemctl daemon-reload
sudo systemctl restart mnt-storagebox-media.automount
systemctl is-active mnt-storagebox-media.automount
ls /mnt/storagebox/media >/dev/null
findmnt --mountpoint /mnt/storagebox/media --output SOURCE,TARGET,FSTYPE,OPTIONS
canary=$(mktemp -p /mnt/storagebox/media .dotfiles-canary.XXXXXX)
printf 'storagebox canary\n' > "$canary" && grep -qx 'storagebox canary' "$canary" && rm -- "$canary"
```

Then verify that the still-active automount reconnects after the CIFS mount is
disconnected:

```bash
sudo umount /mnt/storagebox/media
systemctl is-active mnt-storagebox-media.automount
ls /mnt/storagebox/media >/dev/null
findmnt --mountpoint /mnt/storagebox/media --output SOURCE,TARGET,FSTYPE,OPTIONS
```

If DNS does not resolve, start the VPN/relay before the mount and canary. The
helper still writes the credentials and prints the pending instructions.

Rollback is limited to the manual system change: remove the Storage Box line
with `sudoedit /etc/fstab`, reload systemd, and unmount it. The old `/mnt/nas`
rclone/WebDAV mount remains unchanged throughout:

```bash
sudo systemctl stop mnt-storagebox-media.automount
sudo umount /mnt/storagebox/media  # only if it is still mounted
sudoedit /etc/fstab
sudo systemctl daemon-reload
```

## User services and scheduled jobs

- Desktop user units live in `prv/.config/systemd/user/` and are stowed to `~/.config/systemd/user/`.
- Manage server jobs separately through Ansible.
- Interactive desktop installation and `make install-desktop` offer local search and resume for Codex conversations (`Ctrl+G` in Zsh insert mode). Accept to start `atuin-ai.service` and enable it at login. If Atuin is missing, open Zsh to install it, then run `systemctl --user start atuin-ai.service`. Declining leaves the service unchanged. Already enabled services skip the prompt.
- Use `Persistent=true` in timers when a missed run should fire on the next login/resume instead of being skipped.
- `docker-prune.timer` / `docker-prune.service`: Runs monthly (`*-*-01 03:00:00`) to prune unused Docker images, stopped containers, unused networks, and build cache. The `until=336h` filter uses creation time for images, containers, and networks, so an old container stopped recently can be removed with its writable layer. Enabled by the desktop installer when `/usr/bin/docker` and the user systemd manager are available.

## Benchmarking / Profiling

```zsh
zinit times
```

## Shell Tools

### Git worktrees — normal clone bootstrap

- **Purpose**: bootstrap a repository into a worktree-friendly layout with a normal clone (no bare repo)
- **Bootstrap command**: `gwtclone <repo-url> [target-dir]`
- **Resulting layout**:

```text
my-project/
└── main/          ← normal clone, default branch checked out
```

- **Behavior**:
  - detects the remote default branch via `git ls-remote`
  - clones normally into `<target-dir>/<default-branch>/`
  - changes the current shell into the clone directory
- **Follow-up commands**:
  - `gwta feature-x` — create a new sibling worktree and cd into it
  - `gwtcd feature-x` — cd into an existing worktree by branch name (Tab completion suggests only worktree branches)
  - `git worktree list` — inspect worktrees

### eza — Modern ls replacement

- **Repo**: [eza-community/eza](https://github.com/eza-community/eza)
- **Purpose**: A modern replacement for `ls` with icons, colors, and git integration
- **Installation**: Automatic via zinit (downloaded from GitHub releases)
- **Theme**: Catppuccin Latte (eza uses default terminal colors)

**Aliases**:

| Alias | Command | Description |
|-------|---------|-------------|
| `ls` | `eza --icons --group-directories-first` | Default listing with icons |
| `l` | `eza -1a --icons ...` | One file per line, including hidden |
| `ll` | `eza -lh --icons ...` | Long format with human-readable sizes |
| `la` | `eza -lah --icons ...` | Long format including hidden files |
| `lt` | `eza -T --icons ...` | Tree view |
| `lr` | `ll -R` | Recursive listing |
| `lk` | `ll -Sr` | Sorted by size (largest last) |

**Useful flags** (can be combined with aliases):

```bash
ll --git          # Show git status for each file
ll -s modified    # Sort by modification time
ll -s size        # Sort by file size
lt -L 2           # Tree view, 2 levels deep
ls --no-icons     # Disable icons (faster on slow terminals)
```


---

### zoxide — Smarter cd with frecency

- **Repo**: [ajeetdsouza/zoxide](https://github.com/ajeetdsouza/zoxide)
- **Purpose**: A smarter `cd` command that learns your most-used directories
- **Installation**: Automatic via zinit (downloaded from GitHub releases)

**How it works**: zoxide tracks the directories you visit and ranks them by "frecency" (frequency + recency). When you type `z foo`, it jumps to the most likely directory matching "foo".

**Commands**:

| Command | Description |
|---------|-------------|
| `z foo` | Jump to the best match for "foo" |
| `z foo bar` | Jump to directory matching both "foo" and "bar" |
| `z -` | Jump to the previous directory |
| `zi foo` | Interactive selection (requires fzf) |
| `zoxide query foo` | Show what zoxide would match |
| `zoxide query -l` | List all tracked directories |

**Examples**:

```bash
# After visiting ~/projects/my-awesome-app a few times:
z awesome        # Jumps to ~/projects/my-awesome-app
z my app         # Also works (multiple keywords)
z proj           # Jumps to most frecent directory containing "proj"

# Interactive mode (with fzf)
zi               # Browse all tracked directories
zi proj          # Browse directories matching "proj"
```

**Tips**:

- `cd` is aliased to `z`, so your muscle memory works
- zoxide learns as you navigate; it gets better over time
- Use `zi` when you're not sure which directory you want
- Database stored at `~/.local/share/zoxide/db.zo`

---

### btop — Resource monitor

- **Repo**: [aristocratos/btop](https://github.com/aristocratos/btop)
- **Purpose**: A resource monitor that shows CPU, memory, disk, and network usage in a beautiful and interactive way
- **Installation**: Automatic via `Makefile` (`APT_PACKAGES_CORE`)
- **Theme**: Catppuccin Latte (via `~/.config/btop/themes/`)

**Config**:

- `~/.config/btop/btop.conf` — for btop 1.4.6 and later, a link to the shared
  configuration with `save_config_on_exit = false`. Changing that option in
  btop's menu can still write through the link into the checkout.
- For older btop versions, the installer creates a local copy once and preserves
  later local changes. Repository updates do not automatically update that copy.
  Before btop 1.3.0, `Auto` CPU graph settings are replaced with `total` in the
  initial copy for compatibility.
- `~/.config/btop/themes/catppuccin_latte.theme` — default theme

To change flavor, replace the theme file in `~/.config/btop/themes/` and update `color_theme` in `~/.config/btop/btop.conf`.

The installer refuses to replace an existing local config with a link, or a link
with a local copy. Preserve and migrate the config explicitly when changing
btop versions. A downgrade can write through an existing link before the next
installer run; migrate it before starting the older btop.

---

### Catppuccin theme accents

Most tools in this repo use Catppuccin **Latte** as the base flavor. Some tools (lazygit, lazydocker, atuin) also allow picking an **accent color** within that flavor:

- **Available accents**: `blue` (default), `flamingo`, `green`, `lavender`, `maroon`, `mauve`, `peach`, `pink`, `red`, `rosewater`, `sapphire`, `sky`, `teal`, `yellow`
- **Tools that support accents**:
  - `lazygit` — `.config/lazygit/config.yml`
  - `lazydocker` — `.config/jesseduffield/lazydocker/config.yml`
  - `atuin` — `prv/.config/atuin/config.toml` + theme file in `prv/.config/atuin/themes/`

To switch the accent, replace the theme file/config reference with the desired accent name. For example, for `atuin` change `catppuccin-latte-blue` → `catppuccin-latte-mauve` (and ensure the matching theme file exists).

---

### Herdr — agent workspaces

`~/.config/herdr/config.toml` is managed by Stow from
`.config/herdr/config.toml`. The installer keeps `~/.config/herdr` as a real
directory so logs, sockets, and session snapshots stay outside the repository.

- Prefix: `Ctrl+A`.
- Return to the last focused pane, including across tabs and workspaces:
  `Ctrl+A`, then plain `a`. Pressing `Ctrl+A` twice sends a literal `Ctrl+A`
  to the terminal and cannot be used for this binding.
- Window title: `Herdr | {terminal_title}`. The active pane supplies
  the terminal title, so agents that set their conversation title expose it here.
  See the [Herdr title reference](https://herdr.dev/docs/configuration/#outer-terminal-window-title).
- Codex sound notifications are disabled in `[ui.sound.agents]` to avoid noisy
  alerts based on inferred agent state.

After editing the config, run `herdr server reload-config`.

**Herdr Plus plugin**: [herdr-plus](https://github.com/cloudmanic/herdr-plus)
provides a project picker and quick actions. Install it separately from the
dotfiles installer; Herdr manages the plugin checkout and build outside this repo:

```sh
herdr plugin install cloudmanic/herdr-plus --ref v0.1.24
herdr plugin config-dir cloudmanic.herdr-plus
```

For the `desktop` profile, `setup_herdr()` in `./install` stows
`prv/.config/herdr/plugins/config/` into `~/.config/herdr/plugins/config/`.
This is the home for private plugin settings, including the GitOps project at
`cloudmanic.herdr-plus/projects/gitops.toml`. The package uses `--no-folding`
and prepares real target directories so only individual files become symlinks;
new files generated by plugins stay outside the repository. Conflicting files
or symlinked runtime directories stop installation instead of being overwritten.
The private Herdr directory is excluded from the main private Stow pass.
Shared UI settings and keys remain in the public `.config/herdr/config.toml`;
plugin checkouts and runtime state remain outside Git. The `server` profile
does not link private plugin settings.

On desktops with Sheprd installed, the full installer and `make install-private`
initialize a missing `~/.config/sheprd/config-gpui.local.toml`. When the file
already exists, they list differing shared keys and leave the file untouched.
Stow skips the Sheprd directory.

Run `make install-sheprd` to apply shared settings from
`prv/.config/sheprd/config-gpui.local.toml` to this machine. This also works
if you installed Sheprd later. Sync requires the Sheprd CLI and system Python
3.11+. It uses `sheprd config set` in a temporary profile, then publishes
the result only after all changes succeed. Check it with `sheprd config check`.

Shared keys are `theme`, `agent_skill.install`, `palette.project_roots`,
`status_bar.usage` and the font family for the terminal, sidebar, tabs and UI.
Sheprd’s Projects picker uses `palette.project_roots` independently of Herdr
Plus. Font sizes, layout, contrast and keys absent from the source stay local.

Press `Ctrl+A`, then `Shift+O` to choose a project, or `Ctrl+A`, then
`Shift+A` for Quick Actions.
Press `Ctrl+A`, then `Space`, `Ctrl+Space` or `n` to switch to the next tab.
Opening the GitOps project creates a workspace with `agent` and `shell` tabs.
The empty `quick-actions` directory prevents the plugin from adding example
actions on first use; add your own actions there when needed.

---

### tmux sessions

Use `tat` to attach to or create a tmux session named after the current directory.

For SSH sessions with agent forwarding, tmux uses `~/.ssh/ssh_auth_sock` as
a stable link to the current agent socket. A new login can update this link
for existing panes. If a regular file or directory occupies that path, Zsh
reports the conflict and leaves it in place.

---

## Neovim config (lazy.nvim)

The configuration requires Neovim 0.11.3+. Plugin revisions are machine-local;
lazy.nvim stores its runtime lockfile under Neovim's state directory instead of
the Stow-managed configuration. The canonical Neovim structure, plugin list,
keymaps and workflows live in
[`.config/nvim/README.md`](./.config/nvim/README.md).
