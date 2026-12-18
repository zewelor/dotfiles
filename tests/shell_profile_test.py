#!/usr/bin/python3
"""Exercise the profiler through Make with an isolated interactive Zsh."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class ShellProfileTests(unittest.TestCase):
    def profile(self, startup, **env):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "bin").mkdir()
            for name in ("Makefile", ".zshenv", "bin/shell-profile.py"):
                shutil.copy(ROOT / name, root / name)
            (root / ".zshrc").write_text(startup)
            return subprocess.run(
                ["make", "shell-profile"], cwd=root, capture_output=True, text=True,
                env=dict(HOME=temp, PATH="/usr/bin:/bin", **env), timeout=30,
            )

    def test_remote_mode_set_during_startup(self):
        result = self.profile("""export REMOTE_FS=1
autoload -Uz compinit
compinit -C
compdef _files git
""")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("git Makefil<Tab> -> git Makefile", result.stdout)
        self.assertIn("20/20", result.stdout)

    def test_short_summary_excludes_call_graph(self):
        result = self.profile("probe() { : }\nprobe\n", REMOTE_FS="1")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.count(" probe\n"), 1, result.stdout)

    def test_startup_error_is_visible(self):
        result = self.profile("print -u2 'configured startup error'\nreturn 74\n")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("configured startup error", result.stderr)

    def test_failed_tab_reports_actual_buffer(self):
        result = self.profile("bindkey '^I' undefined-key\n")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("got 'git statu'", result.stderr)
        self.assertIn("0/20", result.stdout)
        self.assertRegex(result.stdout, r"First character +median .*p95")
        self.assertNotIn("Through first Tab", result.stdout)

    def profile_with_failed_tabs(self, condition):
        return self.profile("""count=$ZDOTDIR/count
integer n=0
[[ ! -f $count ]] || n=$(<$count)
print $((n+1)) > "$count"
if (( %s )); then bindkey '^I' undefined-key; fi
""" % condition, REMOTE_FS="1")

    def test_zprof_does_not_require_tab(self):
        result = self.profile("if zmodload -e zsh/zprof; then bindkey '^I' undefined-key; fi\n", REMOTE_FS="1")
        self.assertIn("20/20", result.stdout)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_single_success_reports_its_time(self):
        result = self.profile_with_failed_tabs("n > 1")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("(1/20 successful)", result.stdout)
        self.assertRegex(result.stdout, r"Through first Tab +[\d.]+ ms \(one sample\)")

    def test_intermittent_tab_counts_only_measured_runs(self):
        result = self.profile_with_failed_tabs("n % 2")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("10/20", result.stdout)
        self.assertRegex(result.stdout, r"Through first Tab +median .*p95")


if __name__ == "__main__":
    unittest.main()
