# Zinit replays these registrations after compinit. Keep this path stable for
# installations where Stow links each module separately.
register_cached_completions() {
  local tool
  for tool in "${cached_completion_tools[@]}"; do
    [[ -s "$ZSH_CACHE_DIR/completions/_$tool" ]] || continue
    has "$tool" || continue
    zpcompdef -an "_$tool" "$tool"

    # Zsh expands aliases automatically, but codexgo is a function.
    if [[ $tool == codex ]]; then
      zpcompdef -n _codex codexgo
    fi
  done
}
