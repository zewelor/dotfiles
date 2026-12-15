# Shared by the installer, Zsh startup and maintenance scripts.
cached_completion_tools=(sourcetap gog opencode dockerfmt codex mise fabric just openshell)

# Check if a command exists
has() { command -v "${1:-}" >/dev/null 2>&1; }

# Set reply to the active mise shim directory and the stock dotfiles directory.
mise_shim_dirs() {
  local data_dir="${MISE_DATA_DIR:-${XDG_DATA_HOME:-$HOME/.local/share}/mise}"
  local active_shims="${data_dir:a}/shims" default_shims="${HOME:A}/.local/share/mise/shims"
  reply=("$default_shims")
  if [[ ${active_shims:A} != "${default_shims:A}" ]]; then
    reply=("$active_shims" "$default_shims")
  fi
}

# A symlink shim can run mise even when its executable is outside PATH.
run_mise_for_shim() {
  local shim_path="$1" mise_command=mise
  shift
  if [[ -L "$shim_path" ]]; then
    mise_command="${shim_path:A}"
  fi
  "$mise_command" "$@"
}

# Set REPLY to the executable path, or leave it empty for an unavailable tool.
resolve_optional_tool_with_mise_shims() {
  local tool="$1" shim_path mise_bin_dirs dir physical_dir
  local -a reply lookup_dirs
  local -i dangling=0
  mise_shim_dirs
  local -a shim_dirs=("${reply[@]:A}")

  REPLY=$(whence -p "$tool") || REPLY=''
  for dir in "${reply[@]}"; do
    shim_path="$dir/$tool"
    if [[ -L "$shim_path" && ! -e "$shim_path" ]]; then
      print -u2 -r -- "Warning: ignoring dangling mise shim at $shim_path."
      dangling=1
    fi
  done
  if [[ -z "$REPLY" ]]; then
    (( dangling )) || print -r -- "Skipping $tool: not found in PATH"
    return 0
  fi
  physical_dir="${REPLY:h:A}"
  (( ${shim_dirs[(Ie)$physical_dir]} )) || return 0

  shim_path="$REPLY"
  mise_bin_dirs=$(run_mise_for_shim "$shim_path" bin-paths) || return $?
  # Keep the shim for managed tools so mise still supplies their environment.
  # Unquoted splitting omits an empty result and avoids searching the current directory.
  if path=( ${(f)mise_bin_dirs} ) whence -p "$tool" >/dev/null; then
    return 0
  fi
  for dir in "${path[@]}"; do
    physical_dir="${dir:A}"
    (( ${shim_dirs[(Ie)$physical_dir]} )) || lookup_dirs+=("$dir")
  done
  if REPLY=$(path=("${lookup_dirs[@]}") whence -p "$tool"); then
    print -u2 -r -- "Warning: bypassing the stale mise shim at $shim_path and using $REPLY."
  else
    print -u2 -r -- "Warning: skipping $tool because the mise shim at $shim_path has no available executable."
  fi
}

# Fetch a Vault JSON response without exposing the token in process arguments.
vault_http_get() (
  local url="${1:-}"
  local token="${2:-}"
  local temp_root="${TMPDIR:-/tmp}"
  local temp_dir=""
  local header_file=""
  local -i curl_status=0
  local -i cleanup_status=0

  cleanup_vault_http_temp() {
    local -i cleanup_status=0
    if [[ -n "$header_file" && -e "$header_file" ]] && ! command rm -f -- "$header_file"; then
      cleanup_status=1
    fi
    if [[ -n "$temp_dir" && -d "$temp_dir" ]] && ! command rmdir -- "$temp_dir"; then
      cleanup_status=1
    fi
    if (( cleanup_status != 0 )); then
      print -u2 -- "vault_http_get: failed to remove temporary credential files"
    fi
    return "$cleanup_status"
  }

  if [[ -z "$url" || -z "$token" ]]; then
    print -u2 -- "vault_http_get: URL and token are required"
    return 1
  fi

  temp_dir=$(mktemp -d "$temp_root/dotfiles-vault.XXXXXX") || return 1
  header_file="$temp_dir/header"
  trap cleanup_vault_http_temp EXIT
  trap 'trap - EXIT; cleanup_vault_http_temp; exit 130' HUP INT TERM
  if ! (umask 077 && print -r -- "X-Vault-Token: $token" > "$header_file"); then
    return 1
  fi

  curl --fail --silent --show-error --request GET --header "@$header_file" "$url" || curl_status=$?

  trap - EXIT
  cleanup_vault_http_temp || cleanup_status=$?
  trap - HUP INT TERM

  if (( curl_status != 0 )); then
    return "$curl_status"
  fi
  return "$cleanup_status"
)

# Read the target into reply[1] without spawning readlink on every shell start.
_read_symlink_target() {
  zmodload -F zsh/stat b:zstat &&
    zstat -L -A reply +link -- "$1" && [[ -n $reply[1] ]]
}

# Return 1 for a mismatch, 2 if the target could not be read.
symlink_points_to() {
  local -a reply
  [[ -L $1 ]] || return 1
  _read_symlink_target "$1" || return 2
  [[ $reply[1] == "$2" ]]
}

# Recreate a symlink only when the current target does not match.
ensure_symlink_target() {
  local target_path="${1:-}"
  local link_path="${2:-}"

  [[ -n "$target_path" && -n "$link_path" ]] || return 1
  if [[ ! -L "$link_path" ]]; then
    mkdir -p -- "${link_path:h}" || return 1
    ln -sT -- "$target_path" "$link_path"
    return
  fi

  local -a reply
  if ! _read_symlink_target "$link_path"; then
    print -ru2 -- "Error: cannot read symlink $link_path."
    return 1
  fi
  [[ $reply[1] == "$target_path" ]] && return 0

  # Verify what we actually moved before removing anything. A concurrent
  # writer can replace the old link between the initial check and the move.
  local tmp
  tmp=$(mktemp -d -- "${link_path:h}/.${link_path:t}.XXXXXXXX") || return 1
  {
    mv -T -- "$link_path" "$tmp/previous" || return 1
    if ! symlink_points_to "$tmp/previous" "$reply[1]"; then
      print -ru2 -- "Error: $link_path changed while updating the symlink."
      return 1
    fi
    ln -sT -- "$target_path" "$link_path" || return 1
    rm -- "$tmp/previous"
  } always {
    if [[ -e "$tmp/previous" || -L "$tmp/previous" ]]; then
      if ! mv -nT -- "$tmp/previous" "$link_path" || [[ -e "$tmp/previous" || -L "$tmp/previous" ]]; then
        print -ru2 -- "Error: could not restore $link_path. Previous entry saved at $tmp/previous."
        return 1
      fi
    fi
    rmdir -- "$tmp"
  }
}

# Resolve browser command from XDG settings or fallback list
# Returns the browser command or empty string if not found
resolve_browser_cmd() {
  local detected="${BROWSER:-}"

  if [[ -z "$detected" ]]; then
    # Try XDG default browser
    local default_desktop
    default_desktop=$(xdg-settings get default-web-browser 2>/dev/null || true)

    if [[ -n "$default_desktop" ]]; then
      local desktop_path=""
      for dir in "/usr/share/applications" "$HOME/.local/share/applications"; do
        if [[ -f "$dir/$default_desktop" ]]; then
          desktop_path="$dir/$default_desktop"
          break
        fi
      done

      if [[ -n "$desktop_path" ]]; then
        local exec_line
        exec_line=$(grep -m1 '^Exec=' "$desktop_path" || true)
        if [[ -n "$exec_line" ]]; then
          # Strip Exec= prefix and remove placeholders like %u, %U, %f, %F
          detected=$(print -r -- "${exec_line#Exec=}" | sed -E 's/ ?%[a-zA-Z]//g')
        fi
      fi
    fi

    # Fallback to known browser commands
    if [[ -z "$detected" ]]; then
      local browser_candidates=(
        "brave-origin-stable"
        "brave-origin"
        "brave-browser-stable"
        "brave-browser"
        "google-chrome-stable"
        "google-chrome"
        "chromium"
        "chromium-browser"
        "brave"
        "firefox"
      )
      for candidate in "${browser_candidates[@]}"; do
        if has "$candidate"; then
          detected="$candidate"
          break
        fi
      done
    fi

    detected="${detected:-xdg-open}"
  fi

  # Validate that command exists (check first word only to allow flags/paths)
  local first_word="${detected%% *}"
  if has "$first_word"; then
    echo "$detected"
  else
    echo ""
  fi
}

# GitHub Releases platform suffix for zinit bpick (Linux only)
_ghr_linux() {
  local arch
  case "$(uname -m)" in
    x86_64)        arch="x64" ;;
    aarch64|arm64) arch="arm64" ;;
    *)             arch="x64" ;;
  esac
  print -r -- "linux-${arch}"
}
