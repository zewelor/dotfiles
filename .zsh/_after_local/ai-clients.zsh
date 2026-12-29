# Expose shortcuts for clients available in the current shell.
# Keep the shell and session files in the workspace after the client exits.
_ai_create_tmp_workspace() {
  local workspace_root="${TMPDIR:-$1}"
  local workspace
  workspace=$(mktemp -d "${workspace_root:a}/ai-workspace.XXXXXXXXXX") || return 1
  if ! builtin cd -- "$workspace"; then
    command rmdir -- "$workspace"
    return 1
  fi
}

_ai_run_with_tmpdir() {
  if [[ -n "${TMPDIR:-}" ]]; then
    TMPDIR="$TMPDIR" command "$@"
    return $?
  fi

  local tmpdir fs_type result=1
  tmpdir=$(mktemp -d "/var/tmp/${1}.XXXXXXXXXX") || return 1
  if ! fs_type=$(command stat -f -c %T -- "$tmpdir") ||
     [[ -z "$fs_type" || "${fs_type:l}" == unknown* ]]; then
    print -u2 -r -- "Error: Could not determine filesystem for $1 TMPDIR: $tmpdir"
  else
    case "$fs_type" in
      tmpfs|ramfs|hugetlbfs)
        print -u2 -r -- "Error: $1 TMPDIR is on a RAM-backed filesystem ($fs_type): $tmpdir"
        ;;
      *)
        result=0
        # Run directly in this shell function so Zsh can manage the foreground job.
        # Let cleanup run when Ctrl+C interrupts the foreground job.
        setopt localoptions localtraps
        trap ':' INT
        TMPDIR="$tmpdir" command "$@" || result=$?
        ;;
    esac
  fi
  command rm -rf -- "$tmpdir" ||
    print -u2 -r -- "Warning: Could not remove $1 TMPDIR: $tmpdir"
  return "$result"
}

if has codex; then
  if (( ! ${+aliases[codex]} && ! ${+functions[codex]} )); then
    function codex {
      # Give Codex a light background in interactive Herdr 2 panes.
      if [[ -n ${HC_TERMINAL_ID:-} && -t 0 && -t 1 ]]; then
        printf '\033]11;#ffffff\007'
      fi

      _ai_run_with_tmpdir codex "$@"
    }
  fi

  has cdxc || alias cdxc='codex'
  has cdxrl || alias cdxrl='codex resume --last'
  has codexrl || alias codexrl='codex resume --last'

  if ! has cdxtmp; then
    function cdxtmp {
      _ai_create_tmp_workspace /var/tmp || return 1
      codex "$@"
    }
  fi

  if ! has codexgo; then
    function codexgo {
      # Keep the ChatGPT Go subscription credentials and sessions separate.
      local codex_home="${CODEX_GO_HOME:-$HOME/.codex-go}"

      mkdir -p "$codex_home" || return 1
      CODEX_HOME="$codex_home" _ai_run_with_tmpdir codex "$@"
    }
  fi
fi

if has opencode; then
  has oc || alias oc='opencode'
  has occ || alias occ='opencode -c'
  # Alias for running opencode with server port (for nvim integration)
  has ocp || alias ocp='opencode --port'

  if ! has octmp; then
    function octmp {
      _ai_create_tmp_workspace /tmp || return 1
      opencode "$PWD" "$@"
    }
  fi
fi

if has agy; then
  if (( ! ${+aliases[agy]} && ! ${+functions[agy]} )); then
    function agy {
      _ai_run_with_tmpdir agy "$@"
    }
  fi

  has agyp || alias agyp='agy -p'
  has agyc || alias agyc='agy -c'
  has agyi || alias agyi='agy -i'

  if ! has agytmp; then
    function agytmp {
      _ai_create_tmp_workspace /var/tmp || return 1
      agy "$@"
    }
  fi
fi
