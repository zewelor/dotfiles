# Select vi before Atuin or fzf binds history search.
bindkey -v

# Keep familiar insert-mode editing and allow Backspace across an Esc/i boundary.
bindkey -M viins '^A' beginning-of-line '^E' end-of-line \
  '^B' backward-char '^F' forward-char '^K' kill-line '^Y' yank \
  '^_' undo '^P' up-line-or-history '^N' down-line-or-history '^W' backward-kill-word \
  '^R' history-incremental-search-backward '^S' history-incremental-search-forward \
  '^H' backward-delete-char '^?' backward-delete-char

() {
  local keymap key
  for keymap in viins vicmd; do
    bindkey -M "$keymap" '^[[H' beginning-of-line '^[OH' beginning-of-line \
      '^[[F' end-of-line '^[OF' end-of-line \
      '^[[1~' beginning-of-line '^[[4~' end-of-line '^[[3~' delete-char
  done

  # Zsh ships these widgets with its standard functions.
  autoload -Uz select-quoted select-bracketed
  zle -N select-quoted
  zle -N select-bracketed
  for keymap in visual viopp; do
    for key in {a,i}{\',\",\`}; do bindkey -M "$keymap" "$key" select-quoted; done
    for key in {a,i}${(s..)^:-'()[]{}<>bB'}; do bindkey -M "$keymap" "$key" select-bracketed; done
  done
}

# DECSCUSR selects a steady block in normal mode and a blinking bar in insert mode.
_vi_cursor() {
  if [[ $KEYMAP == vicmd ]]; then
    print -rn -- $'\e[2 q'
  else
    print -rn -- $'\e[5 q'
  fi
}
_vi_cursor_reset() {
  print -rn -- $'\e[0 q'
}
_vi_setup_cursor() {
  autoload -Uz add-zle-hook-widget
  add-zle-hook-widget line-init _vi_cursor
  add-zle-hook-widget keymap-select _vi_cursor
  add-zle-hook-widget line-finish _vi_cursor_reset
}

# Only explicit yanks go to Wayland. Leave p/P on Zsh's own cut buffer.
if [[ -n ${WAYLAND_DISPLAY:-} ]] && has wl-copy; then
  # A count can separate the register selection from the yank, as in "_2yw.
  _vi_digit() {
    if [[ -z ${NUMERIC-} || $LASTWIDGET == vi-set-buffer ]]; then
      typeset -g _vi_before_count=$LASTWIDGET
    fi
    zle ".$WIDGET"
  }
  zle -N digit-argument _vi_digit
  zle -N vi-digit-or-beginning-of-line _vi_digit
  _vi_copy() {
    local previous=$LASTWIDGET
    if [[ -n ${NUMERIC-} && $previous == (digit-argument|vi-digit-or-beginning-of-line) ]]; then
      previous=$_vi_before_count
    fi
    zle ".$WIDGET" || return
    # An explicit register (including the black hole) need not update CUTBUFFER.
    [[ $previous == vi-set-buffer ]] && return 0
    print -rn -- "$CUTBUFFER" | wl-copy --type text/plain
  }
  zle -N vi-yank _vi_copy
  zle -N vi-yank-whole-line _vi_copy
fi
if [[ -n ${WAYLAND_DISPLAY:-} ]] && has wl-paste; then
  _vi_paste() {
    # Keep trailing newlines and leave Zsh's linewise yank metadata intact.
    local text
    text=$(wl-paste -n --type text && print -rn .) || return
    text=${text%.}
    [[ -n $text ]] || return
    if [[ $KEYS == gp && -n $RBUFFER && $RBUFFER[1] != $'\n' ]]; then
      (( ++CURSOR ))
    fi
    LBUFFER+=$text
    (( CURSOR-- ))
  }
  zle -N _vi_paste
  bindkey -M vicmd 'gp' _vi_paste 'gP' _vi_paste
fi
