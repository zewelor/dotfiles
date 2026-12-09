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
  _ai_fabric_youtube() {
    setopt localoptions pipefail
    local pattern="$1" url="${2:-}" option track
    if [[ -z "$url" ]]; then
      print -u2 -r -- "Expected a YouTube URL."
      return 2
    fi
    shift 2

    local -a args=(--stream)
    if [[ -n "$pattern" ]]; then
      args+=(--pattern "$pattern")
    fi
    if [[ "$pattern" == youtube_summary ]]; then
      args+=(--transcript-with-timestamps)
    fi
    args+=(--youtube "$url" "$@")

    case "$url" in
      -h|--help|--version) command fabric "$url" "$@"; return ;;
      *[?\&]v=*|*youtu.be/*|*/(live|shorts|embed|v|e)/*) ;;
      *[?\&]list=*) command fabric "${args[@]}"; return ;;
    esac
    for option in "$@"; do
      case "$option" in
        --yt-dlp-args|--yt-dlp-args=*|-g*|--language|--language=*|--config|--config=*|--playlist|--comments|--metadata|--visual|-h|--help|--version)
          command fabric "${args[@]}"
          return
          ;;
      esac
    done

    # yt-dlp marks original audio formats with preference 10. Its inferred language
    # can come from the first dubbed caption when YouTube offers several -orig tracks.
    track=$(command yt-dlp --simulate --no-playlist --no-warnings --ignore-no-formats-error --dump-single-json -- "$url" |
      command jq -r '
        def tracks: (. // {}) | keys_unsorted | map(select(test("\\A[A-Za-z0-9]+(-[A-Za-z0-9]+)*\\z")));
        (.subtitles | tracks) as $manual
        | (.automatic_captions | tracks) as $automatic
        | ($automatic | map(select(endswith("-orig")))) as $original
        | (first(.formats[]? | select(.language_preference == 10) | .language)
            // (if ($original | length) < 2 then .language else null end)
            // "") as $audio
        | [
            ($manual[] | select(. == $audio)),
            ($original[] | select(. == ($audio + "-orig"))),
            ($automatic[] | select(. == $audio)),
            (if ($original | length) == 1 then $original[0] else empty end),
            $manual[],
            ($original[] | select(. == "en-orig")),
            $original[],
            $automatic[]
          ][0] // empty
      ') || {
      print -u2 -r -- "Could not inspect YouTube subtitles for $url"
      return 1
    }
    if [[ -z "$track" ]]; then
      print -u2 -r -- "No YouTube subtitles found for $url"
      return 1
    fi

    command fabric "${args[@]}" "--yt-dlp-args=--sub-langs ^${track}$ --write-subs --ignore-no-formats-error"
  }

  alias yt_summarize='_ai_fabric_youtube youtube_summary'
  alias yt_extract="_ai_fabric_youtube ''"
  alias yt_wisdom='_ai_fabric_youtube extract_wisdom'
fi
