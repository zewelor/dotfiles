"""Measure interactive Zsh in this checkout without executing the typed command."""
import fcntl
import os
from pathlib import Path
import pty
import re
import select
import signal
from statistics import median, quantiles
import struct
import tempfile
import termios
from time import monotonic

ROOT = Path(__file__).resolve().parents[1]
RUNS = 20

# Observe the actual edit buffer, independently of terminal echo and prompt escapes.
PROBE = r'''
autoload -Uz add-zle-hook-widget
_profile_ready() { print -rn -- "::ready:${REMOTE_FS:+remote}::" }
_profile_buffer() { print -rn -- "::buffer:$BUFFER::" }
add-zle-hook-widget line-init _profile_ready
zle -N _profile_buffer
bindkey '^X^P' _profile_buffer
'''


def measure(env, tab_errors, phase="sample"):
    start = monotonic()
    pid, fd = pty.fork()
    if not pid:
        fcntl.ioctl(0, termios.TIOCSWINSZ, struct.pack("HHHH", 40, 120, 0, 0))
        os.execve("/usr/bin/zsh", ["zsh", "-i"], env)

    def wait_for(marker, stage):
        output = b""

        def failure(reason):
            return RuntimeError(f"shell-profile: {reason} waiting for {stage}, output: {output[-512:]!r}")

        while not (match := re.search(marker, output)):
            timeout = start + 10 - monotonic()
            if timeout <= 0 or not select.select([fd], [], [], timeout)[0]:
                raise failure("timeout")
            try:
                chunk = os.read(fd, 65536)
            except OSError as error:
                raise failure(str(error)) from error
            if not chunk:
                raise failure("shell closed")
            output = (output + chunk)[-65536:]
        return match.group(1).decode(errors="replace")

    def check_buffer(expected, stage):
        actual = wait_for(rb"::buffer:(.*?)::", stage)
        if actual != expected:
            raise RuntimeError(f"shell-profile: {stage} expected {expected!r}, got {actual!r}")
        return (monotonic() - start) * 1000

    try:
        # Local startup files can enable file completion after Make starts.
        remote = wait_for(rb"::ready:(remote|)::", "the line editor")
        if phase == "zprof":
            return
        completion = "git Makefile" if remote else "git status"
        os.write(fd, b"g\x18\x10")
        first = check_buffer("g", "the first character")
        try:
            os.write(fd, completion[1:-1].encode() + b"\t\x18\x10")
            tab = check_buffer(completion + " ", f"{completion[:-1]}<Tab>")
        except (RuntimeError, OSError) as error:
            tab_errors.append(f"{phase}: {error}")
            tab = None
        return completion, first, tab
    finally:
        # Never submit the edit buffer or run the user's command/exit hooks.
        os.kill(pid, signal.SIGKILL)
        os.close(fd)
        os.waitpid(pid, 0)


def main():
    os.chdir(ROOT)
    with tempfile.TemporaryDirectory(prefix="shell-profile-") as tmp:
        base = Path(tmp)
        (base / ".zshenv").symlink_to(ROOT / ".zshenv")
        (base / "zsh").mkdir()
        with (base / "zsh/history").open("w") as history:
            for i in range(10000):
                print(f": {1700000000 + i}:0;echo testcommand-{i} --something --longer", file=history)
        (base / "config.toml").write_text("auto_sync = false\nupdate_check = false\n")
        env = dict(os.environ, ZDOTDIR=tmp, XDG_STATE_HOME=tmp, ATUIN_DATA_DIR=tmp,
                   ATUIN_CONFIG_DIR=tmp, TERM="xterm-256color",
                   SSH_AUTH_SOCK=str(Path.home() / ".ssh/ssh_auth_sock"))
        for key in ("ZSHRC_SKIP_CUSTOMIZATIONS", "ATUIN_SESSION", "ATUIN_SHLVL", "STARSHIP_INITIALIZED"):
            env.pop(key, None)

        rc = base / ".zshrc"
        startup = 'source "$PWD/.zshrc" || exit 1\n'
        rc.write_text(startup + PROBE)
        errors = []
        measure(env, errors, "warm-up")
        completions, first, samples = zip(*(measure(env, errors) for _ in range(RUNS)))
        tab = [elapsed for elapsed in samples if elapsed is not None]
        completion = completions[0]
        if len(set(completions)) != 1:
            raise SystemExit("shell-profile: REMOTE_FS changed between samples")
        print(f"Zsh startup in {ROOT} ({RUNS} warm runs, 10,000 synthetic history entries)")
        print(f"First Tab: {completion[:-1]}<Tab> -> {completion} ({len(tab)}/{RUNS} successful)")
        for label, series in (("First character", first), ("Through first Tab", tab)):
            if len(series) == 1:
                print(f"{label:20} {series[0]:6.1f} ms (one sample)")
            if len(series) < 2:
                continue
            p95 = quantiles(series, n=100, method="inclusive")[94]
            print(f"{label:20} median {median(series):6.1f} ms   p95 {p95:6.1f} ms")

        rc.write_text("zmodload zsh/zprof || exit 1\n" + startup +
                      'zprof > "$ZDOTDIR/report" || exit 1\n' + PROBE)
        measure(env, errors, "zprof")
        print("\nTop 10 Zsh functions by self time in ms (separate run, before prompt and Tab)")
        summary = (base / "report").read_text().partition("\n\n")[0]
        print("\n".join(summary.splitlines()[:12]))
        if errors:
            raise SystemExit("\n".join(dict.fromkeys(errors)))


if __name__ == "__main__":
    try:
        main()
    except RuntimeError as error:
        raise SystemExit(str(error)) from error
