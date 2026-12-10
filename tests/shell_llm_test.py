#!/usr/bin/python3
"""Offline checks for AI client shortcuts and temporary workspaces."""
import json
import os
from pathlib import Path
import pty
import select
import signal
import subprocess
import tempfile
import time
import unittest

ROOT = Path(__file__).resolve().parents[1]


class AiWorkspaceTests(unittest.TestCase):
    def test_workspace_creation_failure_does_not_start_codex(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = subprocess.run(
                ["/usr/bin/zsh", "-f", "-c", '''
source "$1/.zsh/helpers.zsh"
zpcompdef() { :; }
codex() { print -r -- "unexpected Codex invocation"; }
source "$1/.zsh/_after_local/ai-clients.zsh"
cdxtmp
''', "test", str(ROOT)],
                cwd=tmp, env=dict(os.environ, TMPDIR=str(Path(tmp) / "missing")),
                text=True, capture_output=True,
            )
            self.assertEqual(result.returncode, 1, result.stderr)
            self.assertEqual(result.stdout, "")
            self.assertIn("mktemp", result.stderr)

    def test_workspace_remains_current_and_preserves_files_and_exit_code(self):
        for shortcut, exit_code in (("cdxtmp", 0), ("octmp", 23)):
            with self.subTest(shortcut=shortcut), tempfile.TemporaryDirectory() as tmp:
                base = Path(tmp)
                workspace_root = base / "temporary workspaces"
                workspace_root.mkdir()
                result = subprocess.run(
                    ["/usr/bin/zsh", "-f", "-c", '''
source "$1/.zsh/helpers.zsh"
zpcompdef() { :; }
record_session() {
  print -r -- "$PWD" > "$TEST_RECORD"
  printf '%s\\n' "$@" >> "$TEST_RECORD"
  print -r -- 'session output' > artifact.txt
  return "$TEST_EXIT_CODE"
}
codex() { record_session "$@"; }
opencode() {
  [[ "$1" == "$PWD" ]] || return 99
  shift
  record_session "$@"
}
source "$1/.zsh/_after_local/ai-clients.zsh"
"$2" 'prompt with spaces' --model fixture
result=$?
printf '%s\\n' "$PWD" "$result"
''', "test", str(ROOT), shortcut],
                    cwd=base,
                    env=dict(os.environ, TMPDIR=str(workspace_root),
                             TEST_RECORD=str(base / "record"),
                             TEST_EXIT_CODE=str(exit_code)),
                    text=True, capture_output=True,
                )
                self.assertEqual(result.returncode, 0, result.stderr)
                cwd, actual_exit_code = result.stdout.splitlines()
                workspace = Path(cwd)
                self.assertEqual(workspace.parent, workspace_root)
                self.assertEqual(actual_exit_code, str(exit_code))
                self.assertEqual((base / "record").read_text().splitlines(), [
                    cwd, 'prompt with spaces', '--model', 'fixture',
                ])
                self.assertEqual((workspace / "artifact.txt").read_text(),
                                 'session output\n')


    def test_workspace_is_preserved_on_interrupt(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = subprocess.run(
                ["/usr/bin/zsh", "-f", "-c", '''
source "$1/.zsh/helpers.zsh"
zpcompdef() { :; }
opencode() {
  print -r -- "$PWD"
  print -r -- 'session output' > artifact.txt
  kill -s INT -- -$$
}
source "$1/.zsh/_after_local/ai-clients.zsh"
octmp
''', "test", str(ROOT)],
                cwd=tmp, env=dict(os.environ, TMPDIR=tmp), text=True, capture_output=True,
                start_new_session=True, timeout=5,
            )
            self.assertEqual(result.returncode, -signal.SIGINT, result.stderr)
            workspace = Path(result.stdout.strip())
            self.assertEqual(workspace.parent, Path(tmp))
            self.assertEqual((workspace / "artifact.txt").read_text(), "session output\n")


class YouTubeShortcutTests(unittest.TestCase):
    VIDEO = "https://www.youtube.com/watch?v=fixture&list=fixture"

    def run_shortcut(self, shortcut, metadata, *args, video=VIDEO, probe_exit=0):
        with tempfile.TemporaryDirectory() as tmp:
            for name, body in (
                ("yt-dlp", 'printf "%s\\n" "$TEST_VIDEO_METADATA"\nexit "$TEST_PROBE_EXIT"'),
                ("fabric", 'printf "%s\\n" "$@"'),
            ):
                executable = Path(tmp) / name
                executable.write_text(f"#!/bin/sh\n{body}\n")
                executable.chmod(0o755)
            return subprocess.run(
                ["/usr/bin/zsh", "-f", "-c", f'''
source "$1/.zsh/helpers.zsh"
source "$1/.zsh/_after_local/ai-clients.zsh"
shift
eval '{shortcut} "$@"'
''', "test", str(ROOT), video, *args],
                env=dict(os.environ, PATH=f"{tmp}:{os.defpath}", TEST_VIDEO_METADATA=metadata,
                         TEST_PROBE_EXIT=str(probe_exit)),
                text=True, capture_output=True,
            )

    def test_selects_one_caption_track_per_video(self):
        for shortcut, metadata, track, options in (
            ("yt_wisdom", {"language": "bn", "automatic_captions": {"bn-orig": [], "en-orig": []}},
             "en-orig", ["--pattern", "extract_wisdom"]),
            ("yt_summarize", {"language": "en", "formats": [{"language": "nl", "language_preference": 10}],
                              "automatic_captions": {"en-orig": [], "nl-orig": []}},
             "nl-orig", ["--pattern", "youtube_summary", "--transcript-with-timestamps"]),
            ("yt_extract", {"subtitles": {"live_chat": [], "invalid\n": [], "all": [], "pl": []}},
             "all", []),
        ):
            with self.subTest(shortcut=shortcut):
                result = self.run_shortcut(shortcut, json.dumps(metadata), "--model", "fixture")
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(result.stdout.splitlines(), [
                    "--stream", *options, "--youtube", self.VIDEO, "--model", "fixture",
                    f"--yt-dlp-args=--sub-langs ^{track}$ --write-subs --ignore-no-formats-error",
                ])

    def test_explicit_options_bypass_caption_detection(self):
        for option in ("--yt-dlp-args=--sub-langs nl-orig", "--playlist", "--metadata"):
            with self.subTest(option=option):
                result = self.run_shortcut("yt_wisdom", "invalid metadata", option)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(result.stdout.splitlines(), [
                    "--stream", "--pattern", "extract_wisdom", "--youtube", self.VIDEO, option,
                ])

    def test_no_captions_reports_error_before_running_fabric(self):
        result = self.run_shortcut("yt_wisdom", '{"subtitles":{"live_chat":[]}}')
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, "")
        self.assertIn("No YouTube subtitles found", result.stderr)

    def test_playlist_url_goes_directly_to_fabric(self):
        playlist = "https://www.youtube.com/watch?list=PLabc"
        result = self.run_shortcut("yt_extract", "invalid metadata", video=playlist)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.splitlines(), ["--stream", "--youtube", playlist])

    def test_failed_probe_reports_error_before_running_fabric(self):
        result = self.run_shortcut("yt_wisdom", '{"subtitles":{"pl":[]}}', probe_exit=3)
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, "")
        self.assertIn("Could not inspect YouTube subtitles", result.stderr)


class CommitMessageTests(unittest.TestCase):
    def test_gsum_commits_message_from_markdown_or_plain_text(self):
        message = "chore: update Docker package rules\n\n- Add `traefik` to the automerge rule"
        for response in (
            f"```text\n{message}\n```",
            f"Here is the commit message:\n\n```\n{message}\n```",
            message,
        ):
            with self.subTest(response=response), tempfile.TemporaryDirectory() as tmp:
                env = dict(os.environ, PATH=f"{tmp}:{os.defpath}",
                           GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1",
                           GIT_AUTHOR_NAME="Test", GIT_AUTHOR_EMAIL="test@example.com",
                           GIT_COMMITTER_NAME="Test", GIT_COMMITTER_EMAIL="test@example.com",
                           TEST_MODEL_RESPONSE=response)
                fake_opencode = Path(tmp) / "opencode"
                fake_opencode.write_text('#!/bin/sh\ncat >/dev/null\nprintf "%s\\n" "$TEST_MODEL_RESPONSE"\n')
                fake_opencode.chmod(0o755)
                subprocess.run(["git", "init", "-q", "--template="], cwd=tmp, env=env, check=True)
                (Path(tmp) / "rules.txt").write_text("traefik\n")
                subprocess.run(["git", "add", "rules.txt"], cwd=tmp, env=env, check=True)
                result = subprocess.run(
                    ["/usr/bin/zsh", "-f", "-c", '''
source "$1/.zsh/helpers.zsh"
is_desktop() { return 0; }
source "$1/.zsh/shell_llm.zsh"
gsum -y
''', "test", str(ROOT)], cwd=tmp, env=env, text=True, capture_output=True,
                )
                self.assertEqual(result.returncode, 0, result.stderr)
                actual = subprocess.check_output(
                    ["git", "--no-pager", "log", "-1", "--format=%B"], cwd=tmp, env=env, text=True,
                )
                self.assertEqual(actual.rstrip("\n"), message)


class ShellAiAvailabilityTests(unittest.TestCase):
    def test_plain_codex_checks_and_cleans_its_default_temp_directory(self):
        for override, exit_code, fs_type in (
            (False, 0, "btrfs"),
            (False, 23, "btrfs"),
            (True, 0, "tmpfs"),
            (False, 0, "tmpfs"),
            (False, 0, "ramfs"),
            (False, 0, "hugetlbfs"),
            (False, 0, "error"),
            (False, 0, "UNKNOWN (0x0)"),
        ):
            with self.subTest(override=override, exit_code=exit_code, fs_type=fs_type), \
                    tempfile.TemporaryDirectory() as tmp:
                base = Path(tmp)
                workspace = base / "repo"
                workspace.mkdir()
                codex = base / "codex"
                codex.write_text('''#!/bin/sh
set -e
printf '%s\\n' "$PWD" "$TMPDIR" "$(stat -c %a -- "$TMPDIR")" "$@"
touch -- "$TMPDIR/artifact"
exit "$TEST_EXIT_CODE"
''')
                codex.chmod(0o755)
                stat = base / "stat"
                stat.write_text('''#!/bin/sh
if [ "$1" = -f ]; then
    for target do :; done
    case "$target" in
        "$PWD"/codex.*) ;;
        *) exit 99 ;;
    esac
    [ "$TEST_FS_TYPE" != error ] || exit 1
    printf '%s\\n' "$TEST_FS_TYPE"
else
    exec /usr/bin/stat "$@"
fi
''')
                stat.chmod(0o755)
                env = dict(os.environ, PATH=f"{base}:{os.defpath}", TEST_EXIT_CODE=str(exit_code),
                           TEST_FS_TYPE=fs_type, HC_TERMINAL_ID="t1")
                env.pop("TMPDIR", None)
                if override:
                    custom = base / "custom temp"
                    custom.mkdir(mode=0o700)
                    env["TMPDIR"] = str(custom)
                result = subprocess.run(
                    ["/usr/bin/zsh", "-f", "-c", '''
source "$1/.zsh/helpers.zsh"
zpcompdef() { :; }
mktemp() {
  [[ "$1" == -d && "$2" == /var/tmp/* ]] || return 99
  command mktemp -d "$PWD/${2:t}"
}
source "$1/.zsh/_after_local/ai-clients.zsh"
codex 'prompt with spaces' --model fixture
''', "test", str(ROOT)],
                    cwd=workspace, env=env, text=True, capture_output=True,
                )
                if not override and fs_type != "btrfs":
                    self.assertNotEqual(result.returncode, 0, result.stderr)
                    self.assertEqual(result.stdout, "")
                    self.assertEqual(list(workspace.iterdir()), [])
                    if fs_type in ("error", "UNKNOWN (0x0)"):
                        self.assertIn("Could not determine filesystem for Codex TMPDIR", result.stderr)
                    else:
                        self.assertIn(f"RAM-backed filesystem ({fs_type})", result.stderr)
                    continue
                self.assertEqual(result.returncode, exit_code, result.stderr)
                cwd, tmpdir, mode, *args = result.stdout.splitlines()
                self.assertEqual(cwd, str(workspace))
                self.assertEqual(mode, "700")
                self.assertEqual(args, ["prompt with spaces", "--model", "fixture"])
                if override:
                    self.assertEqual(tmpdir, str(custom))
                    self.assertTrue((custom / "artifact").is_file())
                    self.assertEqual(list(workspace.iterdir()), [])
                else:
                    directory = Path(tmpdir)
                    self.assertEqual(directory.parent, workspace)
                    self.assertFalse(directory.exists())

    def test_codex_preserves_job_control_and_cleans_up(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            client = base / "codex"
            client.write_text('''#!/bin/sh
printf '%s\\n' "$$" > client.pid
touch "$TMPDIR/artifact"
if [ "${1:-}" = interrupt ]; then
    printf 'client waiting\\n'
    exec sleep 15
fi
kill -STOP "$$"
printf 'client resumed\\n'
exit 23
''')
            client.chmod(0o755)
            stat = base / "stat"
            stat.write_text("#!/bin/sh\nprintf 'btrfs\\n'\n")
            stat.chmod(0o755)
            (base / ".zshrc").write_text('''
unsetopt zle
stty -echo
PROMPT='codex-probe> '
source "$TEST_ROOT/.zsh/helpers.zsh"
mktemp() { command mktemp -d "$PWD/${2:t}"; }
source "$TEST_ROOT/.zsh/_after_local/ai-clients.zsh"
''')
            env = dict(os.environ, PATH=f"{base}:{os.defpath}", ZDOTDIR=tmp,
                       ZSH_CACHE_DIR=tmp, TEST_ROOT=str(ROOT), LC_ALL="C",
                       HC_TERMINAL_ID="t1")
            env.pop("TMPDIR", None)
            shell_pid, terminal = pty.fork()
            if shell_pid == 0:
                os.chdir(tmp)
                os.execve("/usr/bin/zsh", ["zsh", "-d", "-i"], env)

            def read_until(marker=b"codex-probe> "):
                output = b""
                deadline = time.monotonic() + 5
                while marker not in output:
                    remaining = max(0, deadline - time.monotonic())
                    self.assertTrue(select.select([terminal], [], [], remaining)[0], output)
                    chunk = os.read(terminal, 4096)
                    self.assertTrue(chunk, output)
                    output += chunk
                return output

            try:
                read_until()
                os.write(terminal, b"codex\n")
                suspended = read_until()
                self.assertIn(b"suspended", suspended)
                self.assertIn(b"\x1b]11;#ffffff\x07", suspended)
                self.assertNotIn(b"\x1b]111\x07", suspended)
                self.assertEqual(len(list(base.glob("codex.*/artifact"))), 1)
                os.write(terminal, b"fg\n")
                resumed = read_until()
                self.assertIn(b"client resumed", resumed)
                self.assertNotIn(b"\x1b]111\x07", resumed)
                self.assertEqual(list(base.glob("codex.*")), [])
                os.write(terminal, b'unset HC_TERMINAL_ID; codex interrupt; print -r -- "client exit=$?"\n')
                self.assertNotIn(b"\x1b]11;", read_until(b"client waiting"))
                os.write(terminal, b"\x03")
                interrupted = read_until()
                self.assertNotIn(b"\x1b]111\x07", interrupted)
                self.assertIn(b"client exit=130", interrupted)
                self.assertEqual(list(base.glob("codex.*")), [])
            finally:
                pid_file = base / "client.pid"
                if pid_file.exists():
                    pid = int(pid_file.read_text())
                    try:
                        if os.getsid(pid) == shell_pid:
                            os.kill(pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                os.close(terminal)
                try:
                    os.kill(shell_pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                os.waitpid(shell_pid, 0)

    def test_local_aliases_and_functions_take_precedence_over_defaults(self):
        result = subprocess.run(
            ["/usr/bin/zsh", "-f", "-c", '''
source "$1/.zsh/helpers.zsh"
zpcompdef() { :; }
codex() { :; }
opencode() { :; }
alias oc='local-opencode'
alias codexrl='local-codex-resume'
alias cdxtmp='local-codex-tmp'
codexgo() { print -r -- 'local codexgo'; }
source "$1/.zsh/_after_local/ai-clients.zsh"
[[ "${aliases[oc]}" == local-opencode && "${aliases[codexrl]}" == local-codex-resume ]] || exit 1
[[ "${aliases[cdxtmp]}" == local-codex-tmp ]] || exit 1
[[ "$(codexgo)" == 'local codexgo' && "${aliases[ocp]}" == 'opencode --port' ]]
''', "test", str(ROOT)], text=True, capture_output=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_profiles_and_available_clients(self):
        codex = {"cdxc", "cdxrl", "codexrl", "codexgo", "cdxtmp"}
        opencode = {"oc", "occ", "ocp", "octmp"}
        agy = {"agyp", "agyc", "agyi"}
        commits = {"gsum", "gsumpo", "gsumpoa"}
        for profile, tools, expected in (
            ("server", (), set()),
            ("server", ("codex",), codex),
            ("server", ("opencode",), opencode),
            ("server", ("agy",), agy),
            ("desktop", (), commits),
            ("desktop", ("codex", "opencode", "agy"), codex | opencode | agy | commits),
        ):
            with self.subTest(profile=profile, tools=tools), tempfile.TemporaryDirectory() as tmp:
                for tool in tools:
                    executable = Path(tmp) / tool
                    executable.write_text('#!/bin/sh\nexit 99\n')
                    executable.chmod(0o755)
                result = subprocess.run(
                    ["/usr/bin/zsh", "-f", "-c", '''
source "$1/.zsh/helpers.zsh"
is_desktop() { [[ "$DOTFILES_PROFILE" == desktop ]]; }
zpcompdef() { :; }
for module in "$1/.zsh/_after_local/ai-clients.zsh" "$1/.zsh/shell_llm.zsh"; do
  source "$module"
done
for name in "${@[2,-1]}"; do
  if whence "$name" >/dev/null; then
    print -r -- "$name"
  fi
done
''', "test", str(ROOT), *sorted(codex | opencode | agy | commits)],
                    env=dict(os.environ, PATH=tmp, DOTFILES_PROFILE=profile),
                    text=True, capture_output=True,
                )
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(set(result.stdout.splitlines()), expected)


if __name__ == "__main__":
    unittest.main()
