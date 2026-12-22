#!/usr/bin/python3
"""Offline regression checks for shell startup helpers and terminal titles."""
import errno
import os
from pathlib import Path
import pty
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


def osc_title(text):
    prefix = "# " if os.geteuid() == 0 else ""
    return f"\x1b]2;{prefix}{text}\x07"


class ShellStartupTests(unittest.TestCase):
    @unittest.skipUnless(all(shutil.which(tool) for tool in ("just", "jq", "yq")), "just, jq and yq required")
    def test_just_recipe_tab_reads_metadata_without_running_project_commands(self):
        with tempfile.TemporaryDirectory() as temp:
            (Path(temp) / "outside/forbidden").mkdir(parents=True)
            project = Path(temp) / "app"
            project.mkdir()
            (project / "justfile").write_text("""probe := `touch executed`
[metadata("complete", "name", "dirs", "themes", "info.yaml")]
[metadata("complete", "lang", "yaml-keys", "name", "variants")]
[arg("lang", long="lang", help="Theme language")]
[arg("force", long="force", value="yes", help="Draft with available files")]
print name force="" lang="":
    @touch executed

[metadata("complete", "target", "dirs", "targets")]
plan target:
    @touch executed

[metadata("complete", "target", "unknown")]
unknown target:
    @touch executed

[metadata("complete", "target", "dirs", "../outside")]
escape target:
    @touch executed

[metadata("complete", "typo", "dirs", "targets")]
wrong target:
    @touch executed

[metadata("complete", "-l", "ansible-hosts", "inventory", "routers")]
upgrade *args:
    @touch executed

_complete-print-name:
    @touch executed
""")
            (project / "inventory").mkdir()
            (project / "inventory/hosts").write_text("""
all:
  children:
    routers:
      hosts: {gateway: null}
      children:
        aps: null
        switches: {}
        bridges:
          hosts: {bridge-east: null}
          children:
            nested:
              hosts: {bridge-excluded: null}
    aps:
      hosts: {ap-office: null}
    switches:
      hosts: {switch-main: null}
    bridges:
      hosts: {bridge-west: null}
    other:
      hosts: {ap-outside: null}
""")
            target = project / "targets/office"
            target.mkdir(parents=True)
            (target.parent / "bad '$(touch executed)'").mkdir()
            (target.parent / "linked").symlink_to(target)
            theme = project / "themes/forest"
            theme.mkdir(parents=True)
            (theme / "info.yaml").write_text("variants: {pt-PT: Floresta, en: Forest}")
            second = theme.parent / "desert"
            second.mkdir()
            (second / "info.yaml").write_text("variants: {de: Sand}")
            linked = theme.parent / "mirror"
            linked.mkdir()
            (linked / "info.yaml").symlink_to(theme / "info.yaml")
            (theme.parent / "other").symlink_to(theme)
            result = self.run_zsh(r'''
cd "$2" || exit 1
autoload -Uz compinit add-zle-hook-widget "$1/.zsh/lib/_just_recipe"
compinit -u -D
_just() { compadd -- fallback; }
compdef _just_recipe just
compcontext=just
feed_keys() { zle -U "$input"$'\t\r'; }
add-zle-hook-widget line-init feed_keys
setopt autolist listambiguous
for input in \
    'just print forest --' 'just print fo' 'just print forest --f' \
    'just print forest --force --lang pt' 'just print forest --lang=e' 'just print desert --lang d' \
    'just print mir' 'just print oth' 'just plan off' 'just plan bad' 'just plan lin' \
    'just upgrade -CD -l ga' 'just upgrade --limit ap-o' 'just upgrade --limit=ga' \
    'just upgrade -l sw' 'just upgrade -l bridge-e' 'just upgrade -l bridge-w' \
    'just unknown fa' 'just escape f' 'just wrong fa'; do
    buffer=''
    vared buffer || exit 1
    print -ru2 -- "$buffer"
done
''', project, tty=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stderr.splitlines(), [
                "just print forest --", "just print forest", "just print forest --force",
                "just print forest --force --lang pt-PT", "just print forest --lang=en",
                "just print desert --lang de", "just print mir", "just print oth",
                "just plan office", "just plan bad", "just plan lin",
                "just upgrade -CD -l gateway", "just upgrade --limit ap-office", "just upgrade --limit=gateway",
                "just upgrade -l switch-main", "just upgrade -l bridge-east", "just upgrade -l bridge-west",
                "just unknown fallback", "just escape fallback", "just wrong fallback"])
            self.assertIn("Theme language", result.stdout)
            self.assertIn("Draft with available files", result.stdout)
            self.assertFalse((project / "executed").exists())

    def run_zsh(self, script, *args, tty=False):
        env = dict(os.environ, TERM="xterm-256color")
        for name in ("TMUX", "SSH_CONNECTION", "SSH_CLIENT"):
            env.pop(name, None)
        command = ["/usr/bin/zsh", "-f", "-c", script, "test", str(ROOT), *map(str, args)]
        if not tty:
            return subprocess.run(command, env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True)
        master, slave = pty.openpty()
        try:
            result = subprocess.run(command, env=env, stdin=slave, stdout=slave,
                                    stderr=subprocess.PIPE, text=True, timeout=5)
            os.close(slave)
            slave = None
            output = b""
            while True:
                try:
                    chunk = os.read(master, 65536)
                except OSError as error:
                    if error.errno != errno.EIO:
                        raise
                    break
                if not chunk:
                    break
                output += chunk
            result.stdout = output.decode()
            return result
        finally:
            os.close(master)
            if slave is not None:
                os.close(slave)

    def title(self, setup, value, max_length=0):
        result = self.run_zsh('''source "$1/.zsh/terminal_title.zsh" >/dev/null
ZSH_TITLE_MAX=$3
''' + setup + '\n_title_terminal "$2"', value, max_length, tty=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout

    def test_title_expands_prompt_escapes(self):
        result = self.title('', '%d %%')
        self.assertEqual(result, osc_title(f"{Path.cwd()} %"))

    def test_remote_title_works_without_external_hostname(self):
        result = self.title('''unset HOSTNAME
SSH_CLIENT=remote; HOST=remote.example; LOGNAME=alice
hostname() { return 127; }''', 'work')
        self.assertEqual(result, osc_title("alice@remote: work"))

    def test_title_skips_tmux_and_nonterminal(self):
        for setup, tty in [('TMUX=session', True), ('', False)]:
            result = self.run_zsh('''source "$1/.zsh/terminal_title.zsh" >/dev/null
''' + setup + '\n_title_terminal work', tty=tty)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stdout, "")

    def test_symlink_helper_handles_dangling_and_changed_targets(self):
        with tempfile.TemporaryDirectory() as temp:
            link = Path(temp) / "nested" / "link"
            result = self.run_zsh('''source "$1/.zsh/helpers.zsh"
set -e
ensure_symlink_target missing "$2"
readlink() { return 1; }
symlink_points_to "$2" missing
ensure_symlink_target missing "$2"
ensure_symlink_target changed "$2"
''', link)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(os.readlink(link), "changed")

    def test_unreadable_link_is_not_replaced(self):
        with tempfile.TemporaryDirectory() as temp:
            link = Path(temp) / "link"
            link.symlink_to("original")
            result = self.run_zsh('''source "$1/.zsh/helpers.zsh"
zstat() { return 1; }
ensure_symlink_target changed "$2"
''', link)
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(os.readlink(link), "original")

    def test_symlink_helper_stops_when_parent_creation_fails(self):
        with tempfile.TemporaryDirectory() as temp:
            link = Path(temp) / "link"
            result = self.run_zsh('''source "$1/.zsh/helpers.zsh"
mkdir() { return 42; }
ensure_symlink_target missing "$2"
''', link)
            self.assertNotEqual(result.returncode, 0)
            self.assertFalse(link.is_symlink())

    def test_symlink_helper_preserves_conflicting_paths(self):
        for conflict in ("file", "directory", "during-create", "during-rotation"):
            with self.subTest(conflict=conflict), tempfile.TemporaryDirectory() as temp:
                link = Path(temp) / "link"
                if conflict == "file":
                    link.write_text("mine")
                elif conflict == "directory":
                    link.mkdir()
                elif conflict == "during-rotation":
                    link.symlink_to("old")
                result = self.run_zsh('''source "$1/.zsh/helpers.zsh"
link=$2
case $3 in
    during-create) mkdir() { command mkdir "$@" && print -rn mine > "$link"; } ;;
    during-rotation) mv() {
        unfunction mv
        command rm -- "$link" && print -rn mine > "$link" && command mv "$@"
    } ;;
esac
ensure_symlink_target new "$link"
''', link, conflict)
                self.assertNotEqual(result.returncode, 0)
                self.assertTrue(result.stderr)
                if conflict == "directory":
                    self.assertEqual(list(link.iterdir()), [])
                else:
                    self.assertFalse(link.is_symlink())
                    self.assertEqual(link.read_text(), "mine")

    def test_native_vi_editing_and_cursor(self):
        result = self.run_zsh(r'''
unset WAYLAND_DISPLAY
bindkey -e
source "$1/.zsh/vim_mode.zsh" || exit 1
_vi_setup_cursor
bindkey -M viins '^R'
# Change a word and two text objects, then use tmux Home and End.
feed_keys() { zle -U $'git status "old" (old)\e0wcwdiff\ewci"new\e2wci(next\e[1~#\e[4~!\r'; }
add-zle-hook-widget line-init feed_keys || exit 1
vared -c line
print -r -- "edited=$line"
''', tty=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('edited=#git diff "new" (next)!', result.stdout)
        self.assertIn("history-incremental-search-backward", result.stdout)
        self.assertRegex(result.stdout, r"(?s)\x1b\[5 q.*\x1b\[2 q.*\x1b\[5 q.*\x1b\[0 q")

    def test_wayland_yank_cancel_and_paste_preserve_local_buffer(self):
        result = self.run_zsh(r'''
WAYLAND_DISPLAY=test
wl-copy() { print -r -- "copied=$(cat)" >&2; }
wl-paste() { print -rn -- X; }
source "$1/.zsh/helpers.zsh"
source "$1/.zsh/vim_mode.zsh" || exit 1
_vi_setup_cursor
# Visual yank, cancel, yank a line, discard a word, then paste system and local text.
feed_keys() { zle -U $'red green\e0vllyy\e0yyw"_yw0gPP\r'; }
add-zle-hook-widget line-init feed_keys || exit 1
vared -c line
print -r -- "edited=$line"
''', tty=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("edited=red green\r\nXred green", result.stdout)
        self.assertEqual(result.stderr.splitlines(), ["copied=red", "copied=red green"])

    def test_wayland_counted_yank_respects_registers(self):
        result = self.run_zsh(r'''
WAYLAND_DISPLAY=test
wl-copy() { print -r -- "copied=$(cat)" >&2; }
source "$1/.zsh/helpers.zsh"
source "$1/.zsh/vim_mode.zsh" || exit 1
autoload -Uz add-zle-hook-widget
# Counts on either side of a register must not resend the previous cut buffer.
# Zero is a separate vi widget that also moves to the start of the line.
feed_keys() { zle -U $'one two three four five\e0yw0"_2yw02"_0yw0"a2yw02w2yw0"aP\r'; }
add-zle-hook-widget line-init feed_keys || exit 1
vared -c line
print -r -- "edited=$line"
''', tty=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr.splitlines(), ["copied=one ", "copied=three four "])
        self.assertIn("edited=one two one two three four five", result.stdout)

    def test_atuin_gate_preserves_supported_unsupported_and_server_paths(self):
        rc = (ROOT / ".zshrc").read_text()
        gate = rc[rc.index("export HISTSIZE="):rc.index("# Local includes")]
        for profile, version, status, expected, mode, limit in [
            ("desktop", "glibc 2.42", 0, "atuinsh/atuin", "ok", 10_000),
            ("desktop", "glibc 2.42", 0, "atuinsh/atuin", "no-ctrl-r", 100_000),
            ("desktop", "glibc 2.42", 0, "atuinsh/atuin", "no-slash", 100_000),
            ("desktop", "glibc 2.42", 0, "atuinsh/atuin", "no-init", 100_000),
            ("desktop", "glibc 2.42", 0, "atuinsh/atuin", "no-binary", 100_000),
            ("desktop", "glibc 2.42", 0, "atuinsh/atuin", "broken", 100_000),
            ("desktop", "glibc 2.31", 0, "zsh-fzf-history-search", "", 100_000),
            ("desktop", "", 1, "zsh-fzf-history-search", "", 100_000),
            ("server", "", 99, "zsh-fzf-history-search", "", 100_000),
        ]:
            with self.subTest(profile=profile, version=version, mode=mode), tempfile.TemporaryDirectory() as temp:
                plugin = Path(temp)
                if mode != "no-binary":
                    binary = plugin / "atuin"
                    binary.write_text("#!/bin/sh\n" + ("exit 127" if mode == "broken" else "echo session"))
                    binary.chmod(0o755)
                if mode != "no-init":
                    # Cached Atuin init binds search even if creating a session fails.
                    init = '''if [[ -z $ATUIN_SESSION || $ATUIN_SHLVL != $SHLVL ]]; then
    export ATUIN_SESSION=$(atuin uuid)
fi
zle -N atuin-search-viins
zle -N atuin-search
ZSH_AUTOSUGGEST_STRATEGY=(atuin)
'''
                    if mode != "no-ctrl-r":
                        init += "bindkey -M viins '^R' atuin-search-viins\n"
                    if mode != "no-slash":
                        init += "bindkey -M vicmd '/' atuin-search\n"
                    (plugin / "init.zsh").write_text(init)
                result = self.run_zsh('''autoload -Uz is-at-least
HISTSIZE=42 SAVEHIST=42
profile=$2; version=$3; lookup_status=$4
cd "$5" || exit 1
PATH="$PWD"
unset ATUIN_SESSION ATUIN_SHLVL ZSH_AUTOSUGGEST_STRATEGY WAYLAND_DISPLAY
source "$1/.zsh/vim_mode.zsh" || exit 1
is_desktop() { [[ "$profile" == desktop ]]; }
getconf() { print -u2 -- getconf-called; print -r -- "$version"; return "$lookup_status"; }
MACHTYPE=arm64
zinit() {
    local arg
    print -r -- "$@"
    for arg; do
        case $arg in
            src*) source "${arg#src}" ;;
            atload*) eval "${arg#atload}" ;;
        esac
    done
}
''' + gate + '''
print -- reached-end $HISTSIZE $SAVEHIST
bindkey -M viins '^R'
bindkey -M vicmd '/'
print -- "suggestions=${ZSH_AUTOSUGGEST_STRATEGY:-history}"
''', profile, version, status, plugin)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn(expected, result.stdout)
                self.assertIn(f"reached-end {limit} {limit}", result.stdout)
                if expected == "atuinsh/atuin":
                    self.assertIn("atuin-aarch64-unknown-linux-gnu.tar.gz", result.stdout)
                    if mode == "ok":
                        self.assertIn('"^R" atuin-search-viins', result.stdout)
                        self.assertIn('"/" atuin-search', result.stdout)
                        self.assertIn("suggestions=atuin", result.stdout)
                    elif mode in ("no-ctrl-r", "no-slash"):
                        self.assertIn(f"Keeping the Zsh history limit at {limit}", result.stderr)
                    else:
                        self.assertIn('"^R" history-incremental-search-backward', result.stdout)
                        self.assertIn('"/" vi-history-search-backward', result.stdout)
                        self.assertIn("suggestions=history", result.stdout)
                self.assertEqual("getconf-called" in result.stderr, profile == "desktop")

    def test_starship_fallback_and_retry_after_partial_init(self):
        rc = (ROOT / ".zshrc").read_text()
        setup = rc[rc.index("# Auto-select starship config"):rc.index("# Register after Starship")]
        result = self.run_zsh('''unset STARSHIP_INITIALIZED MC_SID REMOTE_FS
is_interactive() { return 0; }
zinit() {
    [[ $1 == light ]] || return 0
    # Cached init sets both prompts before the continuation command fails.
    PROMPT=starship RPROMPT=right PROMPT2=''
    (( ++attempts > 1 )) || return 127
}
load_prompt() {
''' + setup + '''
}
load_prompt
[[ -n $PROMPT && $PROMPT != starship && -z $RPROMPT && -n $PROMPT2 ]] || exit 1
load_prompt
load_prompt
[[ $attempts == 2 && $PROMPT == starship && $RPROMPT == right ]]
''')
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_first_startup_before_deferred_plugins(self):
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp)
            (home / ".zsh").symlink_to(ROOT / ".zsh")
            zinit = home / ".zinit/bin/zinit.zsh"
            zinit.parent.mkdir(parents=True)
            zinit.write_text('''autoload -Uz is-at-least compinit
typeset -gA ZINIT
# On first startup Zinit creates the shim directory after checking PATH.
ZPFX="$HOME/.zinit/polaris-$$"
ZSH_CACHE_DIR="$XDG_CACHE_HOME/zinit"
fpath=("$ZSH_CACHE_DIR/completions" $fpath)
zinit() {
    # Model only the registrations needed before deferred plugins run.
    if [[ $* == "light zdharma-continuum/zinit-annex-bin-gem-node" ]]; then
        sbin_ready=1
    elif [[ $sbin_ready == 1 && " $* " == *" sbineza @eza-community/eza "* ]]; then
        mkdir -p "$ZPFX/bin" && ln -s /usr/bin/true "$ZPFX/bin/eza"
    elif [[ ${argv[-1]} == zsh-users/zsh-completions && -z ${argv[(r)wait*]} ]]; then
        fpath=("$HOME/plugin" $fpath)
    elif [[ ${argv[-1]} == zsh-users/zsh-autosuggestions ]]; then
        suggest_init=${argv[-2]#atload}
    fi
}
zpcompdef() { ZINIT_COMPDEF_REPLAY+=("$*") }
zicompinit() { compinit -i -d "${ZINIT[ZCOMPDUMP_PATH]:-$ZDOTDIR/.zcompdump}" }
zicdreplay() {
    local registration
    for registration in "${ZINIT_COMPDEF_REPLAY[@]}"; do compdef ${=registration}; done
}
''')
            (home / "plugin").mkdir()
            (home / "plugin/_probe").write_text("#compdef probe\ncompadd -- pluginCandidate\n")
            (home / "only-match").touch()
            cache = home / "zinit/completions"
            cache.mkdir(parents=True)
            (cache / "_codex").write_text("compadd -- syntheticComplete\n")
            plugin = Path.home() / ".zinit/plugins/zsh-users---zsh-autosuggestions/zsh-autosuggestions.zsh"
            with self.subTest("Tab after deferred autosuggestions load"):
                if not plugin.is_file():
                    self.skipTest("zsh-autosuggestions is not installed")
                result = self.run_zsh(r'''export HOME=$2 ZDOTDIR=$2 XDG_STATE_HOME=$2 XDG_CACHE_HOME=$2
export DOTFILES_PROFILE=server PATH=/usr/bin:/bin TMUX=test
unset ZSHRC_SKIP_CUSTOMIZATIONS SSH_AUTH_SOCK ZSH_CACHE_DIR
source "$1/.zshrc" || exit 1
cd "$HOME" || exit 2
source "$3" || exit 3
eval "$suggest_init" || exit 4
feed_keys() { BUFFER='echo only-m'; CURSOR=$#BUFFER; POSTDISPLAY=atch; zle -U $'\t\x18'; }
# Autosuggestions skips widgets starting with _, so the probe sees the original POSTDISPLAY.
_check_line() { print -ru2 -- "$BUFFER|$POSTDISPLAY"; zle .accept-line; }
zle -N _check_line
bindkey '^X' _check_line
add-zle-hook-widget line-init feed_keys
vared -c line && vared -c line
''', home, plugin, tty=True)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(result.stderr.splitlines(), ["echo only-match |"] * 2)
            for remote, handler, menu, tty in [
                ("1", "_files", True, True),
                ("", "_git", True, True),
                ("", "_git", False, True),
                ("", "_git", False, False),
            ]:
                result = self.run_zsh(r'''export HOME=$2 ZDOTDIR=$2 XDG_STATE_HOME=$2 XDG_CACHE_HOME=$2
export DOTFILES_PROFILE=server PATH=/usr/bin:/bin TMUX=test REMOTE_FS=$3
unset ZSHRC_SKIP_CUSTOMIZATIONS SSH_AUTH_SOCK ZSH_CACHE_DIR
codex() { : }
kubectl() {
    case "$*" in
        "cnpg version"|"krew install "*) return 0 ;;
        "cnpg completion zsh")
            print 'compdef _kubectl-cnpg kubectl-cnpg'
            return "$cnpg_status" ;;
        *) return 1 ;;
    esac
}
if [[ $4 == False ]]; then
    zmodload() {
        [[ $* == *zsh/complist* ]] && return 1
        builtin zmodload "$@"
    }
fi
source "$1/.zshrc" || exit 1
[[ $(whence -p eza) == "$ZPFX/bin/eza" ]] || { print -u2 "eza shim missing from PATH"; exit 10; }
command eza || exit 11
# A failed generator can still have printed a partial script.
if [[ ! -t 0 ]]; then
    cnpg_status=42 start-k8s-work
    [[ $? == 42 && -z ${_comps[kubectl-cnpg]} ]] || exit 9
fi
cnpg_status=0
start-k8s-work || exit 8
if [[ -t 0 ]]; then
    (( ! ${+_comps} )) || exit 2
    cd "$HOME" || exit 3
    # vared completes variable values by default. Select the command's
    # context explicitly to exercise the handler registered by the first key.
    if [[ -n $REMOTE_FS ]]; then
        feed_keys() { zle -U $'git only-m\x04\r'; }
        compcontext=git
        expected='git only-m'
    elif [[ $4 == False ]]; then
        feed_keys() { zle -U $'codexgo synt\t\r'; }
        compcontext=codexgo
        expected='codexgo syntheticComplete'
    else
        feed_keys() { zle -U $'probe plug\t\r'; }
        compcontext=probe
        expected='probe pluginCandidate'
    fi
    add-zle-hook-widget line-init feed_keys || exit 4
    vared -c line || exit 5
    [[ $line == "$expected" ]] || { print -ru2 -- "got <$line>, expected <$expected>"; exit 6; }
    if [[ $4 == True ]]; then
        [[ ${widgets[menu-select]} == completion:* ]] || exit 7
    fi
fi
# A plugin refresh can persist the current registrations.
if [[ -n $REMOTE_FS ]]; then compdump; fi
print -r -- "${_comps[git]} ${_comps[extract]} ${_comps[kubectl-cnpg]}"
''', home, remote, menu, tty=tty)
                self.assertEqual(result.returncode, 0, (remote, menu, tty, result.stderr))
                if remote:
                    self.assertIn("only-match", result.stdout)
                self.assertIn(f"{handler} _extract_completion _kubectl-cnpg", result.stdout, result.stderr)

    def test_cache_directory_creation_failure_is_reported(self):
        with tempfile.TemporaryDirectory() as temp:
            result = self.run_zsh('''set -e
XDG_CACHE_HOME=$2
mkdir() { return 42; }
source "$1/.zsh/zstyle.zsh"
''', temp)
            self.assertNotEqual(result.returncode, 0)

    def test_agent_browser_uses_desktop_browser_and_preserves_override(self):
        for profile, browser, override, expected in [
            ("desktop", "/usr/bin/brave-origin-stable", "", "/usr/bin/brave-origin-stable"),
            ("desktop", "/usr/bin/brave-origin-stable --incognito", "", "/usr/bin/brave-origin-stable"),
            ("desktop", "/usr/bin/brave-origin-stable", "/opt/custom/chrome", "/opt/custom/chrome"),
            ("desktop", "", "", "unset"),
            ("server", "/usr/bin/brave-origin-stable", "", "unset"),
        ]:
            with self.subTest(profile=profile, browser=browser, override=override):
                result = self.run_zsh('''unset BROWSER AGENT_BROWSER_EXECUTABLE_PATH
profile=$2
resolved_browser=$3
is_desktop() { [[ "$profile" == desktop ]]; }
resolve_browser_cmd() { print -r -- "$resolved_browser"; }
[[ -z "$4" ]] || export AGENT_BROWSER_EXECUTABLE_PATH="$4"
source "$1/.zsh/webapps.zsh"
/usr/bin/zsh -f -c 'print -r -- "${BROWSER:-unset}|${AGENT_BROWSER_EXECUTABLE_PATH:-unset}"'
''', profile, browser, override)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(result.stdout.strip(), f"{browser or 'unset'}|{expected}")

        result = self.run_zsh('''unset AGENT_BROWSER_EXECUTABLE_PATH
export BROWSER=/usr/bin/brave-origin-stable
is_desktop() { return 0; }
resolve_browser_cmd() { return 1; }
source "$1/.zsh/webapps.zsh"
/usr/bin/zsh -f -c 'print -r -- "${AGENT_BROWSER_EXECUTABLE_PATH:-unset}"'
''')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), "/usr/bin/brave-origin-stable")

if __name__ == "__main__":
    unittest.main()
