# Dotfiles

Zsh, terminal and editor settings for Linux desktops and servers.

- **`server`** uses prebuilt command-line tools and a lightweight Neovim setup.
  It doesn't require mise or a compiler toolchain.
- **`desktop`** adds development tools, desktop services and private settings.
  You need access to the `prv` submodule. Choose which
  [AppImages](#desktop-appimages) to integrate on each machine.

## Installation

```bash
git clone https://github.com/zewelor/dotfiles && cd dotfiles && make install
```

Choose a profile. At the prompt to apply dotfiles to your home directory,
press Enter to proceed or `n` to cancel. The installer checks for link
conflicts before applying each Stow package.

Zsh must be your login shell. If installation stops at this check, run
`chsh -s "$(command -v zsh)"`, log out and back in, then retry `make install`.
To keep another login shell, `DOTFILES_ALLOW_NON_ZSH_SHELL=1 ./install`
bypasses the check. Other shells won't load the Zsh settings.

For unattended server setup after `make base`, use `make setup` to initialize
the tmux theme before running the installer. Confirm linking explicitly.

```bash
DOTFILES_PROFILE=server DOTFILES_STOW_CONFIRM_APPLY=1 make setup
```

### Run part of the installer

Use `make install-help` to list sections and their prerequisites. Run a
section with `make install-<name>` from the repository root.

- Sections use the profile saved in `~/.zshrc.d/profile.zsh`. To set it
  immediately, run `./install --section profile`. A full install saves it
  after the shell check and confirmation. Switching profiles leaves existing
  links and tools in place.
- `make install-base` links the shared configuration. It assumes the
  dependencies from `make base` are already installed.
- On desktop, run `make install-private` (also `make skills`) after the base
  section and before `make install-ai` or `make install-desktop`. It updates
  the private submodule to the revision recorded in this checkout.
- `make install-vault` reruns the optional desktop prompts in an interactive
  terminal. It needs the rclone template from the private submodule.

### Existing installations

Keep `~/.config` and its managed subdirectories as real directories, including
for root. The installer and shell helpers assume this location even if you set
`XDG_CONFIG_HOME`. If a directory points into the checkout, preserve local
data, replace the link with a real directory and link only managed files.
The same applies to desktop app directories under `~/.var/app`.

Older desktop installs may have linked all of `~/.local` or `~/.local/share`
into `prv/`. Konsole needs real directories down to `~/.local/share/konsole`
so new profiles stay outside the checkout. If installation stops at a link:

1. Use `ls -ld` and `readlink -f` on the reported path. Continue only if it
   points to the corresponding directory in this checkout's `prv/`.
2. Back up the target outside the checkout and the linked path. Include hidden
   and ignored files. Move local-only data out of the checkout before retrying,
   or Stow may link it back.
3. Remove only the verified symlink, leave its target intact, and recreate
   the path as a real directory. Restore local data there. Keep conflicting
   copies of `Shell.profile` and `Catppuccin-Latte.colorscheme` in the backup
   until you have compared them with the managed files.
4. Retry the interrupted installer step. Run `make install-private` to link
   the managed files if you only ran the base step.

**Neovim is the exception.** The installer links the entire `~/.config/nvim`
directory. If another file, directory or link occupies that path, follow the
[Neovim migration guide](docs/config-directory-links.md#neovim-directory-link-migration).

When moving Atuin, Foot or desktop user services from the old public setup,
inspect and remove only obsolete managed links before `make install-private`.
Stow stops on conflicts and leaves existing files in place.

### Desktop AppImages

Desktop setup reuses existing user or system installations of Gear Lever and
Sane Break. It adds Flathub and installs missing apps for the current user.
Only installing Flatpak itself via APT requires sudo.

Full desktop installs and `make install-desktop-assets` leave AppImage
update sources unchanged. To integrate an AppImage and configure updates,
run these commands from the repository root in a new Zsh session.

**Warning:** The second command replaces custom update sources with stable
GitHub releases for **all** supported AppImages already integrated in Gear
Lever on this machine. Skip it to keep your own sources. Configure other
apps manually in Gear Lever.

```zsh
gearlever --integrate /path/to/app.AppImage
make install-appimage-sources
```

## Updates and checks

Run `update-all` in Zsh for system packages, shell tools and editor plugins.
It also updates Flatpaks and, on desktop, integrated AppImages. Check the
failure summary before retrying.

- **Desktop** uses mise for [shared tools](.config/mise/config.toml).
  Run `mise-local <tool>` to add a tool on this machine. By default, it writes
  to `~/.config/mise/config.local.toml`. If you set `MISE_CONFIG_DIR`,
  `mise-local` writes to `config.local.toml` there, but `update-all` still
  uses `~/.config/mise`.
- **Server** tools belong in Ansible inventory. When mise is available,
  `update-all` uses only the target user's `~/.config/mise/config.toml`.
  Keep it as a regular file. Updates respect version pins and leave the
  mise installation and old tool versions in place.

### Health checks and testing

| Command | When to use it |
| --- | --- |
| `make test` | Run offline regression tests, including private tests when available. |
| `make doctor` | Check syntax, tools and Stow conflicts offline without applying links. |
| `make verify` | Run the doctor checks plus interactive shell and local environment checks. |

`make doctor` and `make verify` require system Python 3.11+ to check that
each mise `gem:*` entry has an HTTPS `source`, including local overrides.
Here is an example entry for `[tools]`.

```toml
"gem:example" = { version = "latest", source = "https://rubygems.org/" }
```

## Shell completions

Installation and `update-all` refresh [cached completions](.zsh/helpers.zsh).
After manually installing or upgrading a tool, run `make -C ~/dotfiles completions`
and open a new shell. A failed refresh keeps the previous file. If a renamed
completion is still missing, run `zinit compinit` and reopen Zsh.

### Just recipe arguments

With `just` completions and `jq` installed, use `complete` metadata in a
justfile to suggest argument values on Tab. This convention is specific to
[the Zsh completer](.zsh/lib/_just_recipe).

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

Put machine-specific settings, including local `PATH` additions, in
`~/.zshrc.d/*.zsh`. Zsh loads them after shared modules in `~/.zsh/` and
before `~/.zsh/_after_local/`. Use the latter for shared modules that need
locally installed commands. Keep `~/.zshrc.d` as a real directory and the
generated `profile.zsh` and `editor.zsh` as regular local files.

### History and editing

Both profiles use vi mode. Press `Esc` for normal mode and `i` for insert mode.

- Search history with `Ctrl+R` in insert mode or `/` in normal mode. If Atuin
  fails on desktop, Zsh falls back to native history. Open a new shell after
  fixing Atuin to avoid stale key bindings.
- Use `y`, `yy` or `Y` to copy and `p` or `P` to paste. On Wayland, copying
  without choosing a register also updates the system clipboard with `wl-copy`.
  With `wl-paste`, `gp` and `gP` paste from it after or before the cursor.
- Use `ci"` or `ci(` to change text inside quotes or parentheses.

**Back up `${XDG_STATE_HOME:-$HOME/.local/state}/zsh/history` before switching
to Atuin.** When Atuin search is active, the native history limit drops from
100,000 to 10,000 entries. Zsh can trim the file on exit. Atuin stores its
own history separately.

The first Tab can take longer on a fresh install. Use `zinit times` for plugin
timings or `make shell-profile` for [startup and completion measurements](docs/shell-startup-profile.md).

## Local customizations

### Codex and Antigravity

On desktop, `make install-ai` installs missing plugins for available clients
and preserves existing versions and enabled states. Codex also gets
[SourceTap](https://github.com/zewelor/sourcetap#local-codex-setup) and
[hbox](https://github.com/zewelor/hbox#setup) from their own marketplaces.
Adding a missing SourceTap marketplace requires GitHub SSH access and uses
the release pinned in `install`. Existing marketplaces keep their source and
revision. Configure the hbox CLI separately using the linked instructions.

For an enabled SourceTap plugin, the installer adds a missing MCP connection
in the active Codex home and disables the bundled connection to avoid duplicate
tools. It preserves existing servers and explicit choices to use the bundled
connection. Start a new Codex process with `SOURCETAP_MCP_TOKEN` set. Only the
variable name is saved. Check the connection with `codex mcp get sourcetap`.

Plugin setup needs `jq` and Codex setup needs system Python 3.11+. If a catalog is
stale, run `codex plugin marketplace upgrade <name>` with the affected
marketplace name (`zewelor`, `sourcetap` or `hbox`) and retry. To update an
Antigravity plugin, run `agy plugin install` with its GitHub folder URL.

`make install-ai` links the entire [Codex rules directory](.codex/rules).
If `~/.codex/rules` or `$CODEX_HOME/rules` is an existing real directory,
move it aside first. Review any saved approvals before restoring them to
`rules/default.rules`. Git ignores this file, but all Codex homes linked to
the same checkout share its approvals.

Restart Codex after installing or changing [the keyring rule](.codex/rules/keyctl.rules).
It blocks direct `keyctl pipe`, `keyctl print` and `keyctl read` requests outside
the sandbox.

- In Zsh, `codex`, `codexgo` and `agy` keep the working directory. Each uses
  a private `TMPDIR` under `/var/tmp` by default and tries to remove it on
  exit. If the filesystem is RAM-backed or unrecognized, set `TMPDIR`
  explicitly to choose a location you manage.
- `cdxtmp` starts Codex in a separate workspace under `/var/tmp` or your
  explicit `TMPDIR`. Your shell stays there after exit. Remove the workspace
  yourself when finished.

### Vault environment variables

The optional desktop setup writes `~/.zshrc.d/envs.zsh`. Your Vault token
needs read access to `shell_envs/envs.zsh` and both paths below.

| Vault path | Field | Environment variable |
| --- | --- | --- |
| `secret/auth/feedway` | `api_token` | `FEEDWAY_API_TOKEN` |
| `secret/auth/sourcetap` | `MCP_AUTH_TOKEN` | `SOURCETAP_MCP_TOKEN` |

Open a new shell to pick up refreshed values. If a read fails, a field is
missing or a variable is duplicated, the existing file stays intact.

## Terminal and fonts

Foot is the KDE default. Desktop setup offers to install it with its terminfo
files. Edit `~/.config/foot/` for terminal settings. Desktop fonts live in
`~/.local/share/fonts/`. Run `make update-fonts` to refresh the tracked
JetBrains Mono Nerd Font files in the checkout.

## rclone NAS mount (desktop only)

The WebDAV mount at `/mnt/nas` uses a local cache for access over VPN.
Enable `user_allow_other` in `/etc/fuse.conf` and create the mount point
if missing.

```bash
sudo mkdir -p /mnt/nas && sudo chown "$USER:$USER" /mnt/nas
```

Store the output of `rclone obscure` in the `nas_pass` field of
`secret/configs/rclone` in Vault, then accept the rclone prompt during
installation. Keep `~/.config/rclone/rclone.conf` private (mode `0600`) and
outside Git. Neither the file nor its parent directories may be symlinks.

Desktop setup enables the service at login. After changing the configuration,
restart it and check access.

```bash
systemctl --user restart rclone-nas.service
systemctl --user status rclone-nas.service
rclone lsd nas:/
journalctl --user -u rclone-nas.service -f
```

## Storage Box media SMB automount (desktop only)

Storage Box mounts separately at `/mnt/storagebox/media` over CIFS. Install
`cifs-utils` and connect to the management VPN so `storage-media.svc.lan`
resolves through the private relay.

Accept the Storage Box prompt during installation. The helper uses `curl` and
`jq` to read `storagebox_media_username` and `storagebox_media_password` from
`secret/auth/hetzner` in Vault. It writes `~/.config/storagebox/media.credentials`
and prints the remaining manual steps. It never edits `/etc/fstab` or mounts
the share. Keep the credentials file private (mode `0600`) and outside Git.
After the private installation, rerun `~/bin/setup-storagebox-media-mount`
to rotate credentials or see what remains.

### Activate and verify

Use `sudoedit /etc/fstab` to add the entry printed for this account.
If an entry already exists for the mount point, resolve any mismatch before
continuing. After adding or changing the entry, activate the automount.
Reloading systemd alone won't start it.

```bash
sudo install -d -m 0755 /mnt/storagebox/media
sudo systemctl daemon-reload
sudo systemctl restart mnt-storagebox-media.automount
systemctl is-active mnt-storagebox-media.automount
ls /mnt/storagebox/media >/dev/null
findmnt --mountpoint /mnt/storagebox/media --output SOURCE,TARGET,FSTYPE
```

Confirm the expected CIFS share is mounted before testing writes. Otherwise
you might write to the local directory.

```bash
canary=$(mktemp -p /mnt/storagebox/media .dotfiles-canary.XXXXXX) &&
  printf 'storagebox canary\n' > "$canary" &&
  grep -qx 'storagebox canary' "$canary" && rm -- "$canary"
```

To test reconnection when the share is idle, run `sudo umount /mnt/storagebox/media`.
Repeat the last three activation checks. Accessing the directory should mount
the share again.

### Roll back

Stop the automount and remove only the Storage Box entry. Leave `/mnt/nas` alone.

```bash
sudo systemctl stop mnt-storagebox-media.automount
sudo umount /mnt/storagebox/media  # Only if still mounted
sudoedit /etc/fstab
sudo systemctl daemon-reload
```

## User services and scheduled jobs

Run `make install-desktop` in an interactive desktop session after
`make install-private`. Manage server jobs through Ansible.

- **Codex history** is optional. Accept the prompt to enable local search and
  resume at login with `Ctrl+G` in Zsh insert mode. If Atuin is missing, open
  Zsh to install it, then run `systemctl --user start atuin-ai.service`.
- **Docker cleanup** runs monthly when desktop setup finds `/usr/bin/docker`
  and a user systemd manager. `docker-prune.timer` removes unused images,
  networks, build cache and stopped containers. The two-week age limit uses
  creation time. **An old container stopped today can lose its writable layer.**

## Shell tools

| Task | Command |
| --- | --- |
| List files with eza | `ll` for details, `la` to include hidden files, `lt` for a tree |
| Jump to a known directory with zoxide | `cd project` for the best match, `zi project` for an interactive picker |
| Clone and enter the default branch | `gwtclone <repo-url> [target-dir]` creates `<target-dir>/<default-branch>/` |
| Create and enter a sibling worktree | `gwta feature-x` |
| Enter an existing worktree | `gwtcd feature-x` with Tab completion |
| Create or attach to a tmux session for the current directory | `tat` |

With SSH agent forwarding, a new login can update `~/.ssh/ssh_auth_sock` for
existing tmux panes. If Zsh reports a conflict, inspect the path before
moving any local file or directory aside.

### btop configuration

With btop 1.4.6 or newer, `~/.config/btop/btop.conf` links to the shared
configuration. Enabling save on exit can write into this checkout. Older
versions use a local copy that won't receive repository updates.

The installer won't switch between a copy and a link automatically. Back up
and migrate your settings before crossing that version boundary, especially
before starting an older btop after a downgrade.

### Catppuccin theme accents

To change the Latte accent, edit the theme settings for
[lazygit](.config/lazygit/config.yml) or [lazydocker](.config/jesseduffield/lazydocker/config.yml).
For Atuin on desktop, select a matching theme file in `prv/.config/atuin/`.

### Herdr — agent workspaces

After editing [Herdr settings](.config/herdr/config.toml), run
`herdr server reload-config`. Press `Ctrl+A`, then `a` to return to the last
pane or `n` to switch tabs. Pressing `Ctrl+A` twice sends a literal `Ctrl+A`.

Install Herdr Plus separately for the project picker and quick actions.

```sh
herdr plugin install cloudmanic/herdr-plus --ref v0.1.24
herdr plugin config-dir cloudmanic.herdr-plus
```

On desktop, `make install-private` links private plugin settings under
`~/.config/herdr/plugins/config/`. Press `Ctrl+A`, then `Shift+O` to choose
a project or `Shift+A` for quick actions.

### Sheprd

If Sheprd is installed, desktop setup creates missing settings and reports
differences without overwriting an existing `~/.config/sheprd/config-gpui.local.toml`.
To apply the [shared settings](bin/sheprd-settings.py), run
`make install-sheprd` with the Sheprd CLI and system Python 3.11+ installed.
Check the result with `sheprd config check`. Font sizes and layout stay local.
Sheprd project roots are independent of Herdr Plus.

## Neovim config (lazy.nvim)

The full installer prepares missing plugins with Neovim 0.11.3+ and falls
back to Vim on older hosts. To repeat setup after `make install-base`, run
`make install-neovim`. Desktop also needs mise. See the
[Neovim guide](.config/nvim/README.md) for prerequisites, keymaps,
formatting and plugin management.
