"""Exercise the production health check against an isolated repository fixture."""

from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]


class HealthCheckTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="dotfiles-health-check-")
        self.addCleanup(self.temp.cleanup)
        self.repo = Path(self.temp.name)

        shutil.copytree(ROOT / ".zsh", self.repo / ".zsh")
        for name in (".zshenv", ".zshrc", "install", "install-font",
                     ".stow-local-ignore", "bin/dotfiles-health-check",
                     "bin/update-shell-completions"):
            target = self.repo / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / name, target)

        # The real Vault suite runs separately in make test and make doctor.
        self.vault_test = self.repo / "tests/vault_test.zsh"
        self.vault_test.parent.mkdir()
        self.vault_test.write_text("exit 0\n")
        self.config = self.repo / ".config/mise/config.toml"
        self.config.parent.mkdir(parents=True)
        self.config.write_text("[tools]\n")

    def run_doctor(self):
        return subprocess.run(
            ["zsh", str(self.repo / "bin/dotfiles-health-check"), "doctor"],
            capture_output=True, text=True, timeout=20,
        )

    def test_reports_syntax_errors_in_each_zsh_script(self):
        broken = "if [[ then\n  print broken\nfi\n"
        scripts = {
            ".zshenv": broken,
            ".zshrc": broken,
            ".zsh/zz-invalid.zsh": broken,
            "bin/invalid-zsh-helper": "#!/bin/zsh\n" + broken,
        }
        for name, contents in scripts.items():
            (self.repo / name).write_text(contents)
        result = self.run_doctor()

        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        for name in scripts:
            with self.subTest(script=name):
                self.assertIn(f"FAIL: Shell syntax check failed: {name}", result.stdout)

    def test_skips_bash_scripts_in_bin(self):
        bash_script = self.repo / "bin/bash-only-helper"
        bash_script.write_text("#!/bin/bash\narray=([key]=value)\n")

        result = self.run_doctor()

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertNotIn("bin/bash-only-helper", result.stdout)

    def test_reports_vault_suite_failure(self):
        self.vault_test.write_text("print -u2 'fixture failure'\nexit 1\n")
        result = self.run_doctor()
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertIn("fixture failure", result.stdout)

    def test_rejects_missing_or_invalid_sources(self):
        entries = (
            '"latest"',
            '[]',
            '{ version = "latest" }',
            '{ version = "latest", source = "   " }',
            '{ version = "latest", source = 123 }',
            '{ version = "latest", source = "http://rubygems.org/" }',
            '{ version = "latest", source = "https://" }',
            '{ version = "latest", source = "https://[broken" }',
        )
        self.config.write_text("[tools]\n" + "".join(
            f'"gem:case{i}" = {entry}\n' for i, entry in enumerate(entries)
        ))
        result = self.run_doctor()
        self.assertNotEqual(result.returncode, 0, result.stdout)
        for i, entry in enumerate(entries):
            with self.subTest(entry=entry):
                self.assertIn(f"gem:case{i} requires an explicit HTTPS source", result.stdout)

    def test_checks_local_overrides(self):
        local = self.config.with_name("config.local.toml")
        local.write_text('[tools]\n"gem:local-cli" = "latest"\n')
        result = self.run_doctor()
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertIn("config.local.toml", result.stdout)
        self.assertIn("gem:local-cli", result.stdout)

    def test_checks_every_version_in_arrays(self):
        self.config.write_text('''[tools]
"gem:example" = [
  { version = "1.0", source = "https://rubygems.org/" },
  { version = "2.0" },
]
''')
        result = self.run_doctor()
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertIn("gem:example", result.stdout)

    def test_accepts_explicit_sources_and_other_backends(self):
        self.config.write_text('''[tools]
ruby = "latest"
"npm:example" = "latest"
"gem:example" = [
  { version = "1.0", source = "https://rubygems.org/" },
  { version = "2.0", source = "https://gems.example.com/" },
]
''')
        self.config.with_name("config.local.toml").write_text('''[tools]
"gem:local-cli" = { version = "latest", source = "https://rubygems.org/" }
''')
        result = self.run_doctor()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_rejects_invalid_toml(self):
        self.config.write_text('[tools\n')
        result = self.run_doctor()
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertIn("config.toml", result.stdout)


if __name__ == "__main__":
    unittest.main()
