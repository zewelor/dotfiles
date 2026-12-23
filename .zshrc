# Skip all customizations if ZSHRC_SKIP_CUSTOMIZATIONS is set
# Useful for AI agents that need a minimal shell
[[ -n "${ZSHRC_SKIP_CUSTOMIZATIONS:-}" ]] && return

source "$HOME/.zsh/helpers.zsh"

# Load dotfiles profile (Desktop/Server)
if [ -f "$HOME/.zshrc.d/profile.zsh" ]; then
  source "$HOME/.zshrc.d/profile.zsh"
fi

if [[ "${DOTFILES_PROFILE:-server}" != "desktop" && "${DOTFILES_PROFILE:-server}" != "server" ]]; then
  print -u2 -- "zshrc: Invalid DOTFILES_PROFILE '${DOTFILES_PROFILE}'"
  return 1
fi

is_desktop() {
  [[ "${DOTFILES_PROFILE:-server}" == "desktop" ]]
}

is_interactive() {
  [[ -t 0 ]]
}

is_vscode_terminal() {
  [[ "${TERM_PROGRAM:-}" == "vscode" ]]
}

setopt globdots               # Include hidden files (those starting with a dot) in pathname expansion
setopt nullglob               # Allows filename patterns which match no files to expand to a null string, rather than themselves
setopt noflowcontrol          # Disable flow control (e.g., prevent Ctrl-S and Ctrl-Q from stopping output)
setopt ignore_eof             # Require explicit exit/logout instead of closing the shell with Ctrl+D
setopt interactivecomments    # Enable the use of comments in interactive shells
typeset -U path fpath

# Path manipulation
if [ -d "$HOME/bin" ]; then
  path+=("$HOME/bin")
fi

if [ -d "$HOME/.local/bin" ]; then
  path+=("$HOME/.local/bin")
fi

if [ -d "$HOME/.krew/bin" ]; then
  path+=("$HOME/.krew/bin")
fi

if [ -d "$HOME/.local/share/yabridge/" ]; then
  path+=("$HOME/.local/share/yabridge/")

  function update-yabridge () {
    wget "$(docker run --rm ghcr.io/dvershinin/lastversion:latest robbert-vdh/yabridge --assets --filter '^((?!ubuntu).)*$')" -O "/tmp/yabridge.tar.gz" && \
    cd "/tmp" && \
    tar zxvf "yabridge.tar.gz" && \
    rm -rf "$HOME/.local/share/yabridge/" && \
    mv -f "yabridge" "$HOME/.local/share" && \
    rm "/tmp/yabridge.tar.gz"
    yabridgectl sync
  }
fi

if [ -d "$HOME/go/bin" ]; then
  path+=("$HOME/go/bin")
fi

# For snap
if [ -f /etc/profile.d/apps-bin-path.sh ]; then
  source /etc/profile.d/apps-bin-path.sh
fi

# make it more responsive
export KEYTIMEOUT=1

#
# Zinit
#

### Added by zinit's installer
# Global zinit paths for current user
ZINIT_SCRIPT_REL=".zinit/bin/zinit.zsh"
ZINIT_SCRIPT="${HOME}/${ZINIT_SCRIPT_REL}"

source "${ZINIT_SCRIPT}"
# On first startup Zinit creates the shim directory after checking PATH.
(( ${path[(Ie)$ZPFX/bin]} )) || path=("$ZPFX/bin" "${path[@]}")
autoload -Uz _zinit
(( $+_comps )) && _comps[zinit]=_zinit
unalias zi 2>/dev/null  # Remove zinit's zi alias to preserve zoxide's zi
### End of zinit's installer chunk

if is_interactive; then
  stty susp undef             # Disable Ctrl+Z suspend (redundant with tmux zoom binding on C-z)
fi

# Url quotes magic
autoload -Uz bracketed-paste-url-magic
zle -N bracketed-paste bracketed-paste-url-magic
autoload -Uz url-quote-magic
zle -N self-insert url-quote-magic

#
# Completions
#

# zinit ice as"completion" mv"chezmoi* -> _chezmoi"; zinit snippet https://github.com/twpayne/chezmoi/blob/master/completions/chezmoi.zsh

# Register sbin before loading programs.
zinit light zdharma-continuum/zinit-annex-bin-gem-node

#
# Programs
#
##########################

# Session helper for tmux.
if has "tmux"; then
  tat() {
    emulate -L zsh

    if (( $# > 1 )); then
      print -u2 -- "tat: too many arguments (expected 0 or 1 path)"
      return 1
    fi

    local target="${1:-$PWD}"
    if [[ -z "$target" ]]; then
      print -u2 -- "tat: empty path"
      return 1
    fi

    target="${target:A}"
    if [[ ! -e "$target" ]]; then
      print -u2 -- "tat: path does not exist: $target"
      return 1
    fi
    if [[ ! -d "$target" ]]; then
      print -u2 -- "tat: not a directory: $target"
      return 1
    fi

    local session="${target##*/}"

    # Start new sessions in the requested directory so "everything happens there";
    # existing sessions keep their cwd to avoid surprising shared users.
    if [[ -n "$TMUX" ]]; then
      tmux has-session -t "$session" 2>/dev/null || tmux new-session -ds "$session" -c "$target"
      tmux switch-client -t "$session"
    else
      tmux attach -t "$session" 2>/dev/null || tmux new -s "$session" -c "$target"
    fi
  }
fi

export ZSH_FZF_HISTORY_SEARCH_FZF_EXTRA_ARGS="--height 40% --reverse"

# Catppuccin Latte theme for fzf (transparent background)
# Source: https://github.com/catppuccin/fzf/blob/main/themes/catppuccin-fzf-latte.sh
export FZF_DEFAULT_OPTS=" \
--color=bg+:#CCD0DA,spinner:#DC8A78,hl:#D20F39 \
--color=fg:#4C4F69,header:#D20F39,info:#8839EF,pointer:#DC8A78 \
--color=marker:#7287FD,fg+:#4C4F69,prompt:#8839EF,hl+:#D20F39 \
--color=selected-bg:#BCC0CC \
--color=border:#9CA0B0,label:#4C4F69"

# Persistent sbin wrappers are available before deferred plugins load.
zinit light-mode wait"1" lucid from"gh-r" for \
  sbin"fzf" @junegunn/fzf \
  sbin"bat" mv"bat-*/bat -> bat" @sharkdp/bat \
  sbin"delta" mv"delta-*/delta -> delta" @dandavison/delta \
  sbin"eza" @eza-community/eza
alias l='ls -1a'
alias ll='ls -lh'
alias la='ls -lah'
alias lt='ls -T'  # tree view

# Run the plugin binary directly to avoid starting a second Zsh via sbin.
zinit light-mode from"gh-r" sbin"zoxide" \
  atload'eval "$(./zoxide init zsh)"' for @ajeetdsouza/zoxide

if (( $+functions[__zoxide_z] )); then
  function cd() {
    __zoxide_z "$@"
  }
fi

# Interactive directory selection with fzf and zoxide
# Securely change to a directory chosen from zoxide's database
function cdls() {
  if ! has "fzf"; then
    echo "cdls: fzf is not installed" >&2
    return 1
  fi

  if ! has "zoxide"; then
    echo "cdls: zoxide is not installed" >&2
    return 1
  fi

  local dir
  dir=$(zoxide query --list | fzf --header "Choose directory:") || return $?

  if [[ -z "$dir" ]]; then
    echo "cdls: no directory selected" >&2
    return 1
  fi

  cd -- "$dir"
}

##########################

zinit wait"1" lucid for \
  light-mode \
  atinit"
    # Hash holding paths that shouldn't be grepped (globbed) – blacklist for slow disks, mounts, etc.
    # https://github.com/zdharma-continuum/fast-syntax-highlighting/blob/cf318e06a9b7c9f2219d78f41b46fae6e06011fd9/CHANGELOG.md?plain=1#L104
    typeset -gA FAST_BLIST_PATTERNS; FAST_BLIST_PATTERNS[/mnt/*]=1
  " \
    zdharma-continuum/fast-syntax-highlighting \
  light-mode atinit"ZSH_AUTOSUGGEST_BUFFER_MAX_SIZE=80" \
  atload'ZSH_AUTOSUGGEST_CLEAR_WIDGETS+=(expand-or-complete); _zsh_autosuggest_start' \
    zsh-users/zsh-autosuggestions

#
# Aliases
#

# Guardrails for global package installs when mise is available.
if is_interactive; then
  is_using_mise() {
    [[ -f "${MISE_CONFIG_DIR:-$HOME/.config/mise}/config.toml" ]] || has "mise"
  }

  mise_global_guard_enabled() {
    is_using_mise && [[ "${MISE_ALLOW_GLOBAL_INSTALL:-0}" != "1" ]]
  }

  # Extract likely package names from npm install/add arguments.
  _npm_guard_packages() {
    local -a pkgs
    local arg=""
    local skip_next=0
    local npm_subcommand="${1:-}"
    shift || true

    for arg in "$@"; do
      if (( skip_next )); then
        skip_next=0
        continue
      fi

      case "$arg" in
        # Common npm flags with a separate value.
        -C|--prefix|--cache|--registry|--tag|--userconfig|--workspace|-w)
          skip_next=1
          continue
          ;;
        install|i|add)
          # Ignore repeated subcommands in unusual invocations.
          continue
          ;;
        -*)
          continue
          ;;
      esac

      pkgs+=("$arg")
    done

    printf '%s\n' "${pkgs[@]}"
  }

  # Normalize npm spec to a package name that can be used with @latest.
  _npm_guard_pkg_name() {
    local spec="$1"
    local scope=""
    local name_and_version=""

    # Scoped package with version tag, e.g. @scope/pkg@1.2.3.
    if [[ "$spec" == @*/*@* ]]; then
      scope="${spec%%/*}"
      name_and_version="${spec#*/}"
      printf '%s/%s\n' "$scope" "${name_and_version%@*}"
      return
    fi

    # Scoped package without explicit version, e.g. @scope/pkg.
    if [[ "$spec" == @*/* ]]; then
      printf '%s\n' "$spec"
      return
    fi

    # Unscoped package with version/tag, e.g. pkg@1.2.3.
    if [[ "$spec" == *@* ]]; then
      printf '%s\n' "${spec%@*}"
      return
    fi

    printf '%s\n' "$spec"
  }

  # Extract first likely gem package from gem install arguments.
  _gem_guard_package() {
    local arg=""
    local skip_next=0

    for arg in "$@"; do
      if (( skip_next )); then
        skip_next=0
        continue
      fi

      case "$arg" in
        # Common gem flags with a separate value.
        -v|--version|-i|--install-dir|-n|--bindir|-P|--trust-policy|--source)
          skip_next=1
          continue
          ;;
        install)
          continue
          ;;
        -*)
          continue
          ;;
      esac

      printf '%s\n' "$arg"
      return
    done
  }

  npm() {
    if mise_global_guard_enabled; then
      local arg
      local is_global_install=0
      local -a npm_guard_pkgs
      local pkg=""
      local normalized_pkg=""

      if [[ "$1" == "install" || "$1" == "i" || "$1" == "add" ]]; then
        for arg in "$@"; do
          if [[ "$arg" == "-g" || "$arg" == "--global" || "$arg" == "--location=global" ]]; then
            is_global_install=1
            break
          fi
        done
      fi

      if (( is_global_install )); then
        echo "[guard] Avoid npm global installs when using mise."
        npm_guard_pkgs=(${(@f)$(_npm_guard_packages "$@")})
        if (( ${#npm_guard_pkgs[@]} > 0 )); then
          for pkg in "${npm_guard_pkgs[@]}"; do
            normalized_pkg="$(_npm_guard_pkg_name "$pkg")"
            [[ -n "$normalized_pkg" ]] && echo "[guard] Use: mise-local npm:${normalized_pkg}@latest"
          done
        else
          echo "[guard] Use: mise-local npm:<package>@latest"
        fi
        echo "[guard] Bypass once: MISE_ALLOW_GLOBAL_INSTALL=1 npm $*"
        return 1
      fi
    fi

    command npm "$@"
  }

  gem() {
    if mise_global_guard_enabled && [[ "$1" == "install" ]]; then
      local gem_pkg=""

      echo "[guard] Avoid gem install when using mise."
      gem_pkg="$(_gem_guard_package "$@")"
      if [[ -n "$gem_pkg" ]]; then
        echo "[guard] Use: mise-local gem:${gem_pkg}@latest"
      else
        echo "[guard] Use: mise-local gem:<package>@latest"
      fi
      echo "[guard] Bypass once: MISE_ALLOW_GLOBAL_INSTALL=1 gem $*"
      return 1
    fi

    command gem "$@"
  }
fi

if is_desktop; then
  alias gearlever='flatpak run it.mijorus.gearlever'
fi

# Apt
# Use sudo without aliases
alias instaluj="\sudo apt install -y"
alias szukaj="\sudo apt-cache search"
alias czysc_dpkg="\sudo apt autoremove -y --purge ; \sudo apt autoclean ; dpkg --list |grep \"^rc\" | cut -d \" \" -f 3 | xargs --no-run-if-empty \sudo dpkg --purge"
alias duze_pakiety="dpkg-query -Wf '\${Installed-Size}\t\${Package}\n' | sort -rn | head -30 | awk '{printf \"%.1f MB\t%s\n\", \$1/1024, \$2}'"
alias apt_obsolete="aptitude search '~o'"

# Pipx nees to be updated as user
function update () {
  sudo sh -c 'apt autoremove -y --purge && apt update && apt full-upgrade -y && apt autoremove -y --purge'
}

function update-all () {
  local -a failures=()

  # Determine the non-root owner of user-scoped package state.
  local target_user
  if [[ -n "${SUDO_USER:-}" && "${SUDO_USER}" != "root" ]]; then
    target_user="${SUDO_USER}"
  elif (( EUID != 0 )); then
    target_user="$(id -un)"
  else
    target_user="$(id -nu 1000 2>/dev/null)"
    if [[ -z "${target_user}" ]]; then
      echo "Error: Cannot determine target user (SUDO_USER not set and no user with UID 1000 found)." >&2
      return 1
    fi
  fi

  # Resolve target user's home directory
  local target_home
  target_home="$(getent passwd "${target_user}" | cut -d: -f6)"
  if [[ -z "${target_home}" ]]; then
    echo "Error: Cannot resolve home directory for user '${target_user}'." >&2
    return 1
  fi

  # Build an explicit PATH and mise config path for target-user commands.
  local user_tool_env_path="${target_home}/.local/share/mise/shims:${target_home}/.local/bin:${target_home}/.zinit/polaris/bin:/usr/local/bin:/usr/bin:/bin"
  local target_mise_config_dir="${target_home}/.config/mise"
  local -a target_mise_policy=()
  local -a as_target=(sudo -H -u "$target_user")
  run_for_target_user () {
    # sudo -H sets HOME but keeps the caller's working directory, possibly /root.
    "${as_target[@]}" env -u MISE_GLOBAL_CONFIG_FILE -u MISE_CEILING_PATHS PATH="${user_tool_env_path}" MISE_CONFIG_DIR="${target_mise_config_dir}" "${target_mise_policy[@]}" sh -c "cd \"\$HOME\" || exit; ${1}"
  }

  run_quietly_on_success () {
    local output exit_code
    if output=$("$@" 2>&1); then
      return 0
    else
      exit_code=$?
      print -r -- "${output}"
      return "${exit_code}"
    fi
  }

  target_user_has () {
    run_for_target_user "command -v ${1} >/dev/null 2>&1"
  }

  target_user_profile () {
    local profile
    local profile_command
    profile_command="unset DOTFILES_PROFILE
if [[ -f \"\$HOME/.zshrc.d/profile.zsh\" ]]; then
  source \"\$HOME/.zshrc.d/profile.zsh\" || exit \$?
  print -r -- \"\${DOTFILES_PROFILE-}\"
else
  print -r -- server
fi"
    profile=$(run_for_target_user "zsh -f -c '${profile_command}'") || {
      echo "[mise] Failed to read profile for target user '${target_user}'." >&2
      return 1
    }

    case "${profile}" in
      desktop|server)
        print -r -- "${profile}"
        ;;
      *)
        echo "[mise] Invalid DOTFILES_PROFILE '${profile}' for target user '${target_user}' (expected desktop or server)." >&2
        return 1
        ;;
    esac
  }

  local target_profile
  target_profile=$(target_user_profile) || return 1

  if [[ "${target_profile}" == server ]]; then
    local config_dir
    for config_dir in "${target_home}/.config" "${target_mise_config_dir}"; do
      if [[ -L "$config_dir" || ( -e "$config_dir" && ! -d "$config_dir" ) ]]; then
        echo "[mise] Server config requires a real directory: $config_dir" >&2
        return 1
      fi
    done
    local config_file="${target_mise_config_dir}/config.toml"
    if [[ -L "$config_file" || ( -e "$config_file" && ! -f "$config_file" ) ]]; then
      echo "[mise] Server config must be a regular file: $config_file" >&2
      return 1
    fi
    # A TOML path below /dev/null cannot exist, so no system config can be loaded.
    target_mise_policy=(
      "MISE_GLOBAL_CONFIG_FILE=${target_mise_config_dir}/config.toml"
      "MISE_SYSTEM_CONFIG_FILE=/dev/null/mise.toml"
      "MISE_CEILING_PATHS=${target_home}"
      "MISE_SELF_UPDATE_AUTO=false"
    )
  fi

  if [[ "${target_profile}" == desktop && ! -f "${target_mise_config_dir}/config.toml" ]]; then
    echo "[mise] Target config not found: ${target_mise_config_dir}/config.toml" >&2
    return 1
  fi

  echo "[apt] Running system package maintenance"
  if update; then
    echo "[apt] System package maintenance complete"
  else
    echo "[apt] System package maintenance failed"
    failures+=(apt)
  fi

  if has "flatpak"; then
    echo
    echo "[flatpak] Updating flatpak apps"
    if "${as_target[@]}" flatpak update -y; then
      echo "[flatpak] Removing unused dependencies"
      if ! "${as_target[@]}" flatpak uninstall --unused -y; then
        failures+=(flatpak-cleanup)
      fi

      local runtimes runtime
      if runtimes=$("${as_target[@]}" flatpak list --runtime --all --columns=ref,options); then
        for runtime in "${(@f)runtimes}"; do
          if [[ "$runtime" == *,eol=* ]]; then
            echo "[flatpak] Unsupported runtime: $runtime" >&2
          fi
        done
      else
        failures+=(flatpak-list)
      fi
    else
      echo "[flatpak] Update failed"
      failures+=(flatpak)
    fi

    if [[ "${target_profile}" == desktop ]]; then
      echo "[gearlever] Updating AppImages"
      # flatpak run requires a login shell when invoked through sudo.
      if ! sudo -iu "${target_user}" flatpak run it.mijorus.gearlever --update --all --yes; then
        failures+=(gearlever)
      fi
    fi
  fi

  if has "snap"; then
    echo
    echo "[snap] Refreshing snaps"
    if sudo snap refresh; then
      echo "[snap] Refresh complete"
    else
      echo "[snap] Refresh failed"
      failures+=(snap)
    fi
  fi

  # Update zinit-managed plugins for the target user with concise messaging
  local zinit_script="${target_home}/${ZINIT_SCRIPT_REL}"
  if [[ -f "${zinit_script}" ]]; then
    local zinit_command="source \"${zinit_script}\"; zinit update -q --all"
    echo
    echo "[zinit] Updating plugins"
    run_quietly_on_success "${as_target[@]}" zsh -lc "${zinit_command}"
    local _ec=$?
    if (( _ec == 0 )); then
      echo "[zinit] Update complete"
    else
      echo "[zinit] Update failed (exit ${_ec}) try running: 'sudo -H -u ${target_user} zsh -lc \"${zinit_command}\"' to see details."
      failures+=(zinit)
    fi
  else
    echo
    echo "[zinit] Skipping zinit update: '${zinit_script}' not found for user '${target_user}'."
  fi

  if has "pipx"; then
    echo
    echo "[pipx] Upgrading pipx packages"
    if "${as_target[@]}" pipx upgrade-all --include-injected; then
      echo "[pipx] Upgrade complete"
    else
      echo "[pipx] Upgrade failed"
      failures+=(pipx)
    fi
  fi

  local target_zshrc_path="${target_home}/.zshrc"
  local resolved_target_zshrc
  resolved_target_zshrc=$(readlink -f "$target_zshrc_path") || {
    echo "[mise] Cannot resolve target dotfiles repository from $target_zshrc_path."
    return 1
  }
  # Respect declared tool versions; Ansible owns the server mise binary and config.
  local mise_command='mise upgrade'
  if [[ "${target_profile}" == server ]]; then
    mise_command+=' --global --no-prune'
  fi
  echo
  if target_user_has "mise"; then
    if [[ "${target_profile}" == server && ! -f "${target_mise_config_dir}/config.toml" ]]; then
      echo "[mise] Skipping tool updates: server config not found at ${target_mise_config_dir}/config.toml."
    else
      if [[ "${target_profile}" == desktop ]]; then
        echo "[mise] Updating mise"
        if run_quietly_on_success run_for_target_user 'mise self-update -y --no-plugins'; then
          echo "[mise] Self-update complete"
        else
          local _mise_self_ec=$?
          echo "[mise] Self-update failed (exit ${_mise_self_ec})"
          failures+=(mise-self-update)
        fi
      fi

      echo "[mise] Upgrading mise tools"
      if run_quietly_on_success run_for_target_user "${mise_command}"; then
        echo "[mise] Update complete"
        if [[ "${target_profile}" == desktop ]]; then
          echo "[mise] Pruning old tool versions"
          if ! run_quietly_on_success run_for_target_user 'mise prune -y'; then
            echo "[mise] Prune failed"
            failures+=(mise-prune)
          fi
        fi
      else
        local _mise_ec=$?
        echo "[mise] Update failed (exit ${_mise_ec}); retry update-all for '${target_user}'."
        failures+=(mise)
      fi
    fi
  else
    echo "[mise] Skipping mise update: mise not found for user '${target_user}'."
    [[ "${target_profile}" == desktop ]] && failures+=(mise-missing)
  fi

  echo
  echo "[completions] Refreshing static shell completions"
  local -a completion_cache_env=()
  if [[ "$target_home" == "$HOME" ]]; then
    completion_cache_env=("ZSH_CACHE_DIR=${ZSH_CACHE_DIR:-${XDG_CACHE_HOME:-$HOME/.cache}/zinit}")
  fi
  if ! "${as_target[@]}" env -u MISE_GLOBAL_CONFIG_FILE -u MISE_CEILING_PATHS PATH="${user_tool_env_path}" \
    MISE_CONFIG_DIR="${target_mise_config_dir}" "${target_mise_policy[@]}" "${completion_cache_env[@]}" \
    "${resolved_target_zshrc:h}/bin/update-shell-completions"; then
    failures+=(completions)
  fi

  # Update Neovim plugins via Lazy.nvim
  if target_user_has "nvim"; then
    echo
    echo "[nvim] Updating Lazy.nvim plugins"
    local nvim_helper="${resolved_target_zshrc:h}/bin/maintain-neovim"
    local nvim_command="env DOTFILES_PROFILE=${target_profile} ${(q)nvim_helper} plugins update"
    if run_quietly_on_success run_for_target_user "${nvim_command}"; then
      echo "[nvim] Plugin update complete"
    else
      local _nvim_ec=$?
      echo "[nvim] Plugin update failed (exit ${_nvim_ec}) try running: '${nvim_command}' to see details."
      failures+=(nvim)
    fi
  else
    echo
    echo "[nvim] Skipping Neovim plugin update: nvim not found for user '${target_user}'."
  fi

  if target_user_has "npx"; then
    echo
    echo "[skills] Updating skills via npx"
    if run_for_target_user 'npx --yes skills update --global'; then
      echo "[skills] Update complete"
    else
      local _skills_ec=$?
      echo "[skills] Update failed (exit ${_skills_ec}); retry as '${target_user}' from '${target_home}': npx --yes skills update --global"
      failures+=(skills)
    fi
  else
    echo
    echo "[skills] Skipping skills update: npx not found for user '${target_user}'."
  fi

  if (( ${#failures[@]} )); then
    echo
    echo "update-all completed with failures: ${(j:, :)failures}" >&2
    return 1
  fi

  echo
  echo "update-all completed successfully."
}

# Git
if has "git"; then
  # https://github.com/sorin-ionescu/prezto/blob/master/modules/git/alias.zsh

  alias gst='git status'
  alias ga='git add'
  alias gan='git add -N'
  alias gd='git diff'
  alias grbm='git rebase `git_main_branch`'
  alias gco='git checkout'
  alias gpo="git push -u origin"
  alias gcmm="git commit -m"
  alias gds='git diff --staged'
    # Stash (s)
  alias gs='git stash'
  alias gsp='git stash pop'
  alias gpl='git pull'
  alias git-delete-merged='git branch --merged | grep -v "\*" | xargs -n 1 git branch -d && git fetch -p'
  alias gpf='git push --force-with-lease'
  alias grbi='git rebase -i `git merge-base ${1:-master} HEAD`'
  alias grh='git reset HEAD'
  alias grhh='git reset HEAD --hard'
  alias git-undo-commit='git reset --soft HEAD~;'
  alias glp="git log -p"

  # Git push and go home.
  function gpogh() {
    git push "$@" && exit
  }

  # Native git-based replacement for external git-fixup tool.
  # Usage:
  #   git-fixup                # fixup against HEAD
  #   git-fixup <commit-ish>   # fixup against selected commit
  #   git-fixup <commit> <base-branch>  # optional explicit rebase base
  function git-fixup () {
    local target="${1:-HEAD}"
    local base_branch="${2:-}"
    local target_commit=""
    local rebase_base=""
    local should_push=0

    if ! git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
      echo "git-fixup: not inside a git repository" >&2
      return 1
    fi

    target_commit=$(git rev-parse --verify "$target^{commit}" 2>/dev/null) || {
      echo "git-fixup: target commit '$target' not found" >&2
      return 1
    }

    git add .
    git commit --fixup="$target_commit" || return 1

    if [[ -n "$base_branch" ]]; then
      rebase_base=$(git merge-base "$base_branch" HEAD 2>/dev/null)
    fi

    if [[ -z "$rebase_base" ]]; then
      rebase_base=$(git rev-parse --verify "${target_commit}^" 2>/dev/null)
    fi

    if [[ -t 0 ]]; then
      read -q "should_push?git-fixup: force-push after autosquash rebase? [y/N] "
      echo
    fi

    if [[ -n "$rebase_base" ]]; then
      GIT_SEQUENCE_EDITOR=: git rebase -i --autosquash "$rebase_base" || return 1
    else
      GIT_SEQUENCE_EDITOR=: git rebase -i --autosquash --root || return 1
    fi

    if [[ "$should_push" == "y" ]]; then
      git push --force-with-lease
    fi
  }

  function grhco () {
    git reset HEAD $1 && git checkout -- $1
  }

  function gcb () {
    git switch $1 2>/dev/null || git switch -c $1;
  }

  function gcmmpoa () {
    git commit -m "$1" "$@[2,-1]" -a -u && git pull && git push -u origin
  }
fi

#
# Utils
#
alias dotfiles_update='cd ~/dotfiles && gpl && git submodule update --init --recursive && ./install && cd -'
alias t='tail -f'
alias tailf='tail -f'
alias ..='cd ..'
alias export_dotenv='export $(grep -v "^#" .env | xargs -d "\n")'


# Global
alias -g C='| wc -l'
alias -g G='| grep -e'  # egrep is deprecated
alias -g L='| less'
alias -g WLC='| wl-copy -t text/plain'
alias -g RNS='| sort -nr'
alias -g S='| sort'
alias -g T='| tail'
alias -g X='| xargs'
alias -g J='| jq'
alias -g JL='| jq -C | less -R'

# Directory listing
unalias ls 2>/dev/null
alias ls='eza --icons --group-directories-first'
alias lr='ll -R'         # Lists human readable sizes, recursively.
alias lm='la | "$PAGER"' # Lists human readable sizes, hidden files through pager.
alias lk='ll -Sr'        # Lists sorted by size, largest last.
alias lc='ll -tr -c'     # Lists sorted by date, most recent last, shows change time.
alias lu='ll -tr -u'     # Lists sorted by date, most recent last, shows access time.

# Disable globbing.
alias fc='noglob fc'
alias find='noglob find'
alias ftp='noglob ftp'
alias history='noglob history'
alias locate='noglob locate'
alias scp='noglob scp'
alias sftp='noglob sftp'

# Secure double check
alias rm='rm -I'

# Editor configuration is handled by ~/.zshrc.d/editor.zsh (generated by install script)

#
# Cli improvements
#
if has "rsync"; then
  alias rsync='noglob rsync'
  alias cpx='rsync -avz --info=progress2 --human-readable'
fi


if has "bat" && is_interactive ; then
  alias cat='bat --theme="Catppuccin Latte" -p'
fi

if has "rg"; then
  alias rg='rg -i'
fi



function du_sorted () {
  if [ -z "$@" ]; then
    ARGS='.'
  else
    ARGS="$@"
  fi

  du -h --max-depth=1 $ARGS | sort -h
}

if has "ledfx"; then
  # Start ledfx in while loop for auto restart
  function start-ledfx () {
    # Check if docker is running

    while true; do
      ledfx --offline --host 0.0.0.0
    done
  }

  function start-ledfx-full-setup () {
    function __ledfx_cleanup () {
      trap - EXIT
      trap '' INT TERM

      echo "Enabling bluetooth"
      sudo rfkill unblock bluetooth

      echo "Turn on docker"
      sudo systemctl start docker
      sudo systemctl start docker.socket

      trap - INT TERM
      unset -f __ledfx_cleanup
    }

    # Ensure bluetooth and docker get restored even if interrupted.
    trap '__ledfx_cleanup' EXIT
    trap '__ledfx_cleanup; return 130' INT
    trap '__ledfx_cleanup; return 143' TERM

    echo "Disabling bluetooth"
    sudo rfkill block bluetooth

    echo "Turn off docker"
    sudo systemctl stop docker
    sudo systemctl stop docker.socket

    echo "Starting ledfx"
    start-ledfx
    local exit_code=$?

    trap - EXIT INT TERM
    __ledfx_cleanup

    return $exit_code
  }
fi

#
# Zinit options overrides
#

# https://martinheinz.dev/blog/110
unsetopt SHARE_HISTORY
# Store history in XDG compliant location
export HISTFILE="${XDG_STATE_HOME:-$HOME/.local/state}/zsh/history"
[[ ! -d ${HISTFILE:h} ]] && mkdir -p "${HISTFILE:h}"
# Ignore trivial commands in history (note: Atuin does not read HISTORY_IGNORE; see history_filter in ~/.config/atuin/config.toml)
export HISTORY_IGNORE="(ls|pwd|exit|curl)*"
# Don't record commands that start with a space (zsh option)
setopt HIST_IGNORE_SPACE
# setopt  NO_NOMATCH
# unset PAGER


#
# Functions
#

if has "ruby"; then
  function ruby-app-root {
    local root_dir="$PWD"

    while [[ "$root_dir" != '/' ]]; do
      if [[ -f "$root_dir/Gemfile" ]]; then
        print "$root_dir"
        break
      fi
      root_dir="$root_dir:h"
    done

    return 1
  }

  function loadrails() {
    alias be='bundle exec'
    alias rubocop="bundle exec rubocop"
    alias ror='bundle exec rails'
    alias rails='bundle exec rails'
    alias rorc='bundle exec rails console'
    alias rordc='bundle exec rails dbconsole'
    alias rordm='bundle exec rake db:migrate'
    alias rordM='bundle exec rake db:migrate db:test:clone'
    alias rordr='bundle exec rake db:rollback'
    alias rake='noglob bundle exec rake'
    alias rorg='bundle exec rails generate'
    alias rorl='tail -f "$(ruby-app-root)/log/development.log"'
    alias rorlc='bundle exec rake log:clear'
    alias rorr='bundle exec rails runner'
    alias rors='bundle exec rails server'
  }
fi

function cpu_performance {
  powerprofilesctl set performance
}

function cpu_powersave {
  powerprofilesctl set balanced
}

export_on_demand_env() {
  local ENV_NAME VAULT_URL response value

  # Check if environment variable name is provided
  if [[ -z "$1" ]]; then
    echo "Usage: export_on_demand_env <ENV_NAME>"
    return 1
  fi

  ENV_NAME="$1"

  # Check if VAULT_TOKEN is already set, else prompt for it
  if [[ -z "${VAULT_TOKEN:-}" ]]; then
    read -rs "VAULT_TOKEN?Please enter your Vault token: "
    echo
  fi
  typeset -g +x VAULT_TOKEN

  # Define Vault URL for the specific on-demand secret
  VAULT_URL="https://vault.8567153.xyz/v1/shell_envs/data/on_demand"

  # Fetch the secret from Vault
  response=$(vault_http_get "$VAULT_URL" "$VAULT_TOKEN") || {
    echo "Failed to fetch secret for '$ENV_NAME' from Vault." >&2
    return 1
  }

  # Extract the value of the specified environment variable using jq
  value=$(print -r -- "$response" | jq -er --arg env_name "$ENV_NAME" '.data.data[$env_name] // empty') || {
    echo "Failed to parse the secret data for '$ENV_NAME'." >&2
    return 1
  }

  # Export the environment variable in the current shell session
  export "$ENV_NAME"="$value"

  echo "Environment variable '$ENV_NAME' has been exported."
}

# Load shared modules, including vi keymaps, before Atuin binds Ctrl+R.
for file in $HOME/.zsh/*.zsh; do
  [[ $file == "$HOME/.zsh/helpers.zsh" ]] || source "$file"
done

# Keep the larger native history limit unless Atuin search starts successfully.
export HISTSIZE=100000
if is_desktop && glibc_version=$(getconf GNU_LIBC_VERSION) &&
  is-at-least '2.32' "${glibc_version##* }"; then
  case $MACHTYPE in
    aarch64|arm64) atuin_arch=aarch64 ;;
    *)             atuin_arch=x86_64 ;;
  esac
  # Cached init binds search even if 'atuin uuid' fails. Run uuid once
  # before sourcing init and preserve the current session on shell reload.
  zinit light-mode as"program" from"gh-r" \
    bpick"atuin-${atuin_arch}-unknown-linux-gnu.tar.gz" \
    mv"atuin*/atuin -> atuin" \
    atclone"./atuin init zsh --disable-up-arrow > init.zsh; ./atuin gen-completions --shell zsh > _atuin" \
    atpull"%atclone" atload'
      local session
      if [[ -s ./init.zsh ]] && session=$(./atuin uuid) && [[ -n $session ]]; then
        if [[ -z ${ATUIN_SESSION:-} || ${ATUIN_SHLVL:-} != $SHLVL ]]; then
          export ATUIN_SESSION=$session ATUIN_SHLVL=$SHLVL
        fi
        # A partial init can register widgets before binding the search keys.
        if source ./init.zsh && (( $+widgets[atuin-search-viins] && $+widgets[atuin-search] )) &&
          [[ $(bindkey -M viins "^R") == *" atuin-search-viins" &&
             $(bindkey -M vicmd "/") == *" atuin-search" ]]; then
          HISTSIZE=10000
        fi
      fi
    ' for @atuinsh/atuin
  if (( HISTSIZE != 10000 )); then
    print -u2 -- "Warning: Atuin search setup incomplete. Keeping the Zsh history limit at $HISTSIZE."
  fi
else
  zinit light-mode for joshskidmore/zsh-fzf-history-search
fi

unset glibc_version atuin_arch
export SAVEHIST=$HISTSIZE

# Local includes
if [[ -d "$HOME/.zshrc.d" ]]; then
  for file in "$HOME"/.zshrc.d/*.zsh(N); do
    source "$file"
  done
fi

# Load modules that need local settings such as PATH.
for file in "$HOME"/.zsh/_after_local/*.zsh(N); do
  source "$file"
done

if has "mise"; then
  # Helper function to target config.local.toml for machine-specific tools
  mise-local() {
    if ! is_desktop; then
      echo "[mise-local] Server tools are managed in Ansible inventory." >&2
      return 1
    fi
    local target_cfg="${MISE_CONFIG_DIR:-$HOME/.config/mise}/config.local.toml"

    # If inside a project directory (contains project-specific mise or tool configs), print a friendly reminder
    if [[ -f "mise.toml" || -f ".mise.toml" || -f ".tool-versions" || -f ".mise.local.toml" ]]; then
      echo "[mise-local] Note: Updating machine-global config (${target_cfg#$HOME/})"
      echo "[mise-local] If you meant project-local config, use: mise use --env local <pkg>"
      echo ""
    fi

    local args=()
    for arg in "$@"; do
      if [[ "$arg" == "use" && ${#args[@]} -eq 0 ]]; then
        continue
      fi
      if [[ "$arg" == "-g" || "$arg" == "--global" ]]; then
        continue
      fi
      args+=("$arg")
    done
    mise use -p "$target_cfg" "${args[@]}"
  }
fi

agent_browser_skills_dir="${HOME}/.local/share/mise/installs/npm-agent-browser/latest/lib/node_modules/agent-browser/skill-data"
if [[ -d "$agent_browser_skills_dir" ]]; then
  export AGENT_BROWSER_SKILLS_DIR="$agent_browser_skills_dir"
fi
unset agent_browser_skills_dir

# Auto-select starship config based on REMOTE_FS environment variable
# REMOTE_FS=1 indicates a slow/network filesystem mount (e.g., SSHFS)
if [[ -n "${REMOTE_FS:-}" ]]; then
  export STARSHIP_CONFIG="${HOME}/.config/starship-network-fs.toml"
  # A Zinit refresh can persist the remote Git override in the dump.
  ZINIT[ZCOMPDUMP_PATH]="${ZDOTDIR:-$HOME}/.zcompdump-remote"
else
  export STARSHIP_CONFIG="${HOME}/.config/starship.toml"
fi

# Preserve Starship's prompt on reload.
if is_interactive && [[ "${TERM:-dumb}" != dumb && -z "${STARSHIP_INITIALIZED:-}" && -z "${MC_SID:-}" ]]; then
  zinit ice as"command" from"gh-r" \
            atclone"./starship init zsh > init.zsh; ./starship completions zsh > _starship" \
            atpull"%atclone" src"init.zsh"
  zinit light starship/starship && STARSHIP_INITIALIZED=1
fi

# Cached init can overwrite both prompts before the continuation command fails.
if [[ -z ${STARSHIP_INITIALIZED:-} ]]; then
  PROMPT='%F{208}%n%f%F{240}@%f%F{blue}%m%f %F{cyan}%~%f %(?.%F{green}❯%f.%F{red}❯%f) '
  RPROMPT=''
  PROMPT2='%_> '
fi

# Register after Starship so re-sourcing keeps its keymap widget in the chain.
if is_interactive && [[ ${TERM:-dumb} != dumb ]]; then
  _vi_setup_cursor
fi

# Prefer the system-provided GCR ssh-agent on desktop.
# This avoids spawning ad-hoc ssh-agent processes (which can pile up over time).
if is_desktop && [[ -z "${SSH_AUTH_SOCK:-}" ]]; then
  runtime_dir="${XDG_RUNTIME_DIR:-/run/user/$UID}"
  gcr_sock="$runtime_dir/gcr/ssh"
  if [[ -S "$gcr_sock" ]]; then
    export SSH_AUTH_SOCK="$gcr_sock"
  fi
  unset runtime_dir gcr_sock
fi

# Fix SSH agent forwarding for tmux (creates symlink that .tmux.conf expects)
if [[ -n "$SSH_AUTH_SOCK" && "$SSH_AUTH_SOCK" != "$HOME/.ssh/ssh_auth_sock" ]]; then
  ensure_symlink_target "$SSH_AUTH_SOCK" "$HOME/.ssh/ssh_auth_sock"
fi

_setup_completions() {
  # Make plugin completions available to the first compinit on a fresh install.
  zinit light-mode blockf atpull'zinit creinstall -q .' \
    for zsh-users/zsh-completions

  register_cached_completions

  # Discover loaders installed by mise completion zsh --tool ... --install.
  if is_desktop; then
    fpath+=("${XDG_DATA_HOME:-$HOME/.local/share}/zsh/site-functions")
  fi
  zicompinit || return 1
  zicdreplay || return 1
  if [[ ${_comps[just]-} == _just ]] && has jq; then
    autoload -Uz "$HOME/.zsh/lib/_just_recipe"
    compdef _just_recipe just
  fi
  if (( $+functions[__zoxide_z_complete] )); then
    compdef __zoxide_z_complete z cd
  fi

  # Avoid expensive Git completion on remote filesystems.
  if [[ -n "${REMOTE_FS:-}" ]]; then
    compdef _files git
  fi
}

_lazy_completion() {
  # Load the optional menu before compinit so it can register menu-select.
  if zmodload -i zsh/complist; then
    bindkey -M menuselect '^[ ' send-break '^[' send-break
  fi
  _setup_completions || return 1
  # compinit replaces the widgets already wrapped by deferred autosuggestions.
  if (( $+functions[_zsh_autosuggest_start] )); then
    _zsh_autosuggest_start
  fi
  _main_complete "$@"
}
if is_interactive; then
  zle -C expand-or-complete .expand-or-complete _lazy_completion
  zle -C list-choices .list-choices _lazy_completion
else
  _setup_completions || return 1
fi
