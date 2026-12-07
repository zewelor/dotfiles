# Expose shortcuts and cached completions for clients available in the current shell.
# Keep the shell and session files in the workspace after the client exits.
_ai_create_tmp_workspace() {
  local workspace_root="${TMPDIR:-/tmp}"
  local workspace
  workspace=$(mktemp -d "${workspace_root:a}/ai-workspace.XXXXXXXXXX") || return 1
  if ! builtin cd -- "$workspace"; then
    command rmdir -- "$workspace"
    return 1
  fi
}

if has codex; then
  if (( ! ${+aliases[codex]} && ! ${+functions[codex]} )); then
    function codex {
      # Give Codex a light background in interactive Herdr 2 panes.
      if [[ -n ${HC_TERMINAL_ID:-} && -t 0 && -t 1 ]]; then
        printf '\033]11;#ffffff\007'
      fi

      if [[ -n "${TMPDIR:-}" ]]; then
        TMPDIR="$TMPDIR" command codex "$@"
        return $?
      fi

      local tmpdir fs_type result=1
      tmpdir=$(mktemp -d /var/tmp/codex.XXXXXXXXXX) || return 1
      if ! fs_type=$(command stat -f -c %T -- "$tmpdir") ||
         [[ -z "$fs_type" || "${fs_type:l}" == unknown* ]]; then
        print -u2 -r -- "Error: Could not determine filesystem for Codex TMPDIR: $tmpdir"
      else
        case "$fs_type" in
          tmpfs|ramfs|hugetlbfs)
            print -u2 -r -- "Error: Codex TMPDIR is on a RAM-backed filesystem ($fs_type): $tmpdir"
            ;;
          *)
            result=0
            # Run directly in this shell function so Zsh can manage the foreground job.
            # Let cleanup run when Ctrl+C interrupts the foreground job.
            setopt localoptions localtraps
            trap ':' INT
            TMPDIR="$tmpdir" command codex "$@" || result=$?
            ;;
        esac
      fi
      command rm -rf -- "$tmpdir" ||
        print -u2 -r -- "Warning: Could not remove Codex TMPDIR: $tmpdir"
      return "$result"
    }
  fi

  has cdxc || alias cdxc='codex'
  has cdxrl || alias cdxrl='codex resume --last'
  has codexrl || alias codexrl='codex resume --last'

  if ! has cdxtmp; then
    function cdxtmp {
      _ai_create_tmp_workspace || return 1
      codex "$@"
    }
  fi

  if ! has codexgo; then
    function codexgo {
      # Keep the ChatGPT Go subscription credentials and sessions separate.
      local codex_home="${CODEX_GO_HOME:-$HOME/.codex-go}"

      mkdir -p "$codex_home" || return 1
      CODEX_HOME="$codex_home" command codex "$@"
    }
  fi

  if [[ -s "$ZSH_CACHE_DIR/completions/_codex" ]]; then
    autoload -Uz _codex
    zpcompdef _codex codex codexgo
  fi
fi

if has opencode; then
  has oc || alias oc='opencode'
  has occ || alias occ='opencode -c'
  # Alias for running opencode with server port (for nvim integration)
  has ocp || alias ocp='opencode --port'

  if ! has octmp; then
    function octmp {
      _ai_create_tmp_workspace || return 1
      opencode "$PWD" "$@"
    }
  fi

  if [[ -s "$ZSH_CACHE_DIR/completions/_opencode" ]]; then
    autoload -Uz _opencode
    zpcompdef _opencode opencode oc
  fi
fi

if has agy; then
  has agyp || alias agyp='agy -p'
  has agyc || alias agyc='agy -c'
  has agyi || alias agyi='agy -i'
fi

if has fabric; then
  alias yt_summarize='fabric --stream --pattern youtube_summary --transcript-with-timestamps --youtube'
  alias yt_wisdom='fabric --stream --pattern extract_wisdom --youtube'
fi
