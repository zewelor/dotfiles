# Skip the not really helping Ubuntu global compinit
skip_global_compinit=1

# Begin added by argcomplete
fpath=( /usr/lib/python3/dist-packages/argcomplete/bash_completion.d "${fpath[@]}" )
# End added by argcomplete

export DEFAULT_AI_AGENT="${DEFAULT_AI_AGENT:-codex}"

# Opt out of telemetry in tools that honor this variable (e.g. Claude Code).
export DISABLE_TELEMETRY=1

# Keep mise available without installing precmd/chpwd activation hooks.
path=(
  "$HOME/.local/bin"
  "$HOME/.local/share/mise/shims"
  $path
)
typeset -U path
