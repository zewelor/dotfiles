"""Exercise Herdr project linking in an isolated installer fixture."""

import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import tomllib
import unittest


REPO = Path(__file__).resolve().parents[1]


class HerdrPlusTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="dotfiles-herdr-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.home = self.root / "home"
        self.env = {**os.environ, "HOME": str(self.home), "ZDOTDIR": str(self.home),
                    "XDG_CONFIG_HOME": str(self.home / ".config")}
        (self.root / ".zsh").mkdir()
        shutil.copy(REPO / ".zsh/helpers.zsh", self.root / ".zsh/helpers.zsh")
        script = (REPO / "install").read_text()
        # Load the real installer functions without running the full installation.
        script = script.rsplit("\nrun_installation", 1)[0]
        script += '\nHOME_DIR="$BASE_DIR/home"\nCONFIG_DIR="$HOME_DIR/.config"\nSTOW_APPLY=true\nsetup_herdr\n'
        (self.root / "install").write_text(script)
        (self.root / "bin").mkdir()
        shutil.copy(REPO / "bin/sheprd-settings.py", self.root / "bin")
        self.source = self.root / "prv/.config/herdr/plugins/config/cloudmanic.herdr-plus/projects/gitops.toml"
        self.source.parent.mkdir(parents=True)
        self.source.write_text('name = "Gitops"\n')
        self.config = self.root / "home/.config/herdr/plugins/config/cloudmanic.herdr-plus"
        self.target = self.config / "projects/gitops.toml"
        self.seed = self.root / "prv/.config/sheprd/config-gpui.local.toml"
        self.seed.parent.mkdir()
        self.seed.write_text('[palette]\nproject_roots = ["~/personal"]\n')
        self.settings = self.home / ".config/sheprd" / self.seed.name

    def run_install(self, profile="desktop"):
        return subprocess.run(
            ["zsh", str(self.root / "install")],
            env={**self.env, "DOTFILES_PROFILE": profile}, cwd=self.root,
            text=True, capture_output=True,
        )

    def sync_settings(self):
        shutil.copy(REPO / "install", self.root / "install")
        shutil.copy(REPO / "Makefile", self.root / "Makefile")
        profile = self.home / ".zshrc.d/profile.zsh"
        profile.parent.mkdir(parents=True, exist_ok=True)
        profile.write_text("export DOTFILES_PROFILE=desktop\n")
        return subprocess.run(["make", "-s", "install-sheprd"], env=self.env, cwd=self.root,
                              text=True, capture_output=True, timeout=15)

    def test_fresh_install_and_repeat(self):
        for _ in range(2):
            result = self.run_install()
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertTrue(self.target.parent.is_symlink())
            self.assertEqual(self.target.resolve(), self.source)
            self.assertTrue((self.config / "quick-actions").is_dir())
            generated = self.config / "cloudmanic-state.json"
            generated.write_text("{}")
            self.assertFalse((self.source.parents[2] / generated.name).exists())
        self.assertFalse(self.config.is_symlink())

    @unittest.skipUnless((REPO / "prv/.git").exists(), "private submodule not initialized")
    def test_private_stow_skips_sheprd(self):
        (self.home / ".config").mkdir(parents=True)
        shutil.copy(REPO / "prv/.stow-local-ignore", self.root / "prv")
        result = subprocess.run(
            ["stow", "-nv", "-d", str(self.root / "prv"), "-t", str(self.home), "."],
            text=True, capture_output=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn(".config/sheprd", result.stderr)

    @unittest.skipUnless(shutil.which("sheprd"), "Sheprd CLI required")
    def test_sheprd_updates_only_shared_settings(self):
        self.seed.write_text('contrast = "high"\n[terminal]\nfamily = "Mono"\nsize = 17\n'
                             '[palette]\nproject_roots = ["~/work projects"]\n')
        result = self.run_install()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse(self.settings.is_symlink())
        self.assertEqual(self.settings.stat().st_mode & 0o777, 0o600)
        settings = tomllib.loads(self.settings.read_text())
        self.assertEqual(settings["palette"]["project_roots"], ["~/work projects"])
        self.assertEqual(settings["terminal"], {"family": "Mono"})
        self.assertNotIn("contrast", settings)

        self.settings.write_text('layout = "compact"\ncontrast = "standard"\n'
                                 '[terminal]\nsize = 15\nfamily = "Local"\n')
        original = self.settings.read_bytes()
        result = self.run_install()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.settings.read_bytes(), original)
        self.assertIn("terminal.family", result.stdout)
        self.assertIn("make install-sheprd", result.stdout)
        self.assertNotIn("terminal.size", result.stdout)
        result = self.sync_settings()
        self.assertEqual(result.returncode, 0, result.stderr)
        settings = tomllib.loads(self.settings.read_text())
        self.assertEqual(settings["layout"], "compact")
        self.assertEqual(settings["contrast"], "standard")
        self.assertEqual(settings["terminal"], {"size": 15, "family": "Mono"})
        synced = self.settings.stat()
        self.stub_sheprd("exit 42")
        result = self.sync_settings()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.settings.stat().st_ino, synced.st_ino)
        self.assertEqual(self.settings.stat().st_mtime_ns, synced.st_mtime_ns)

    def test_sheprd_optional_when_unavailable(self):
        script = self.root / "install"
        script.write_text(script.read_text().replace(
            "\nsetup_herdr\n", '\nhas() { [[ "$1" != sheprd ]] && command -v "$1" >/dev/null }\nsetup_herdr\n'))
        result = self.run_install()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse(self.settings.parent.exists())
        self.assertEqual(self.target.resolve(), self.source)

    def stub_sheprd(self, script):
        binary = self.root / "sheprd"
        binary.write_text("#!/bin/sh\n" + script + "\n")
        binary.chmod(0o755)
        self.env["PATH"] = f"{self.root}:{self.env['PATH']}"

    def test_sheprd_rejects_symlink(self):
        self.stub_sheprd("exit 0")
        self.settings.parent.mkdir(parents=True)
        self.settings.symlink_to(self.seed)
        self.assertNotEqual(self.run_install().returncode, 0)
        self.assertTrue(self.settings.is_symlink())

    def test_sheprd_reports_cli_failure(self):
        self.stub_sheprd("echo 'invalid setting' >&2\nexit 42")
        result = self.run_install()
        self.assertEqual(result.returncode, 42, result.stderr)
        self.assertIn("invalid setting", result.stderr)

    @unittest.skipUnless(shutil.which("sheprd"), "Sheprd CLI required")
    def test_sheprd_refuses_directory_created_before_write(self):
        self.env["REAL_SHEPRD"] = shutil.which("sheprd")
        self.stub_sheprd('''set -e
target="$HOME/.config/sheprd/config-gpui.local.toml"
mkdir -p "$target"
echo local > "$target/keep"
exec "$REAL_SHEPRD" "$@"''')
        self.assertNotEqual(self.run_install().returncode, 0)
        self.assertEqual((self.settings / "keep").read_text(), "local\n")

    @unittest.skipUnless(shutil.which("sheprd"), "Sheprd CLI required")
    def test_sheprd_refuses_symlink_created_before_write(self):
        self.env["REAL_SHEPRD"] = shutil.which("sheprd")
        self.stub_sheprd('''set -e
target="$HOME/.config/sheprd/config-gpui.local.toml"
mkdir -p "$(dirname "$target")"
ln -s "$HOME/foreign" "$target"
exec "$REAL_SHEPRD" "$@"''')
        self.home.mkdir()
        foreign = self.home / "foreign"
        foreign.write_text('contrast = "high"\n')
        result = self.run_install()
        self.assertEqual(foreign.read_text(), 'contrast = "high"\n')
        self.assertNotEqual(result.returncode, 0)
        self.assertTrue(self.settings.is_symlink())

    def test_sheprd_failed_sync_preserves_existing_file(self):
        self.settings.parent.mkdir(parents=True)
        self.settings.write_text('contrast = "standard"\n')
        self.stub_sheprd("echo 'invalid setting' >&2\nexit 42")
        result = self.sync_settings()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("invalid setting", result.stderr)
        self.assertEqual(self.settings.read_text(), 'contrast = "standard"\n')

    @unittest.skipUnless(shutil.which("sheprd"), "Sheprd CLI required")
    def test_sheprd_sync_preserves_concurrent_gui_edit(self):
        self.settings.parent.mkdir(parents=True)
        self.settings.write_text('contrast = "standard"\n')
        self.env["REAL_SHEPRD"] = shutil.which("sheprd")
        self.stub_sheprd('''set -e
echo 'contrast = "high"' > "$HOME/.config/sheprd/config-gpui.local.toml"
exec "$REAL_SHEPRD" "$@"''')
        result = self.sync_settings()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("changed during sync", result.stderr)
        self.assertEqual(self.settings.read_text(), 'contrast = "high"\n')

    def test_foreign_projects_directory_link_is_preserved(self):
        foreign = self.root / "foreign-projects"
        foreign.mkdir()
        self.config.mkdir(parents=True)
        self.target.parent.symlink_to(foreign, target_is_directory=True)
        self.assertNotEqual(self.run_install().returncode, 0)
        self.assertEqual(self.target.parent.resolve(), foreign)
        self.assertEqual(list(foreign.iterdir()), [])

    def test_real_projects_directory_is_rejected_without_changes(self):
        self.target.parent.mkdir(parents=True)
        local = self.target.with_name("local.toml")
        local.write_text('name = "local"\n')
        self.assertNotEqual(self.run_install().returncode, 0)
        self.assertEqual(local.read_text(), 'name = "local"\n')
        self.assertEqual(list(self.target.parent.iterdir()), [local])

    def test_server_does_not_link_private_config(self):
        self.source.unlink()
        result = self.run_install("server")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse(self.config.exists())
        self.assertFalse(self.settings.parent.exists())

    def test_missing_source_fails(self):
        shutil.rmtree(self.root / "prv/.config/herdr/plugins/config")
        self.assertNotEqual(self.run_install().returncode, 0)
        self.assertFalse(self.target.is_symlink())

    def test_symlinked_runtime_parent_is_rejected(self):
        foreign = self.root / "foreign"
        foreign.mkdir()
        parent = self.root / "home/.config/herdr"
        parent.mkdir(parents=True)
        (parent / "plugins").symlink_to(foreign, target_is_directory=True)
        self.assertNotEqual(self.run_install().returncode, 0)
        self.assertEqual(list(foreign.iterdir()), [])

    def test_symlinked_quick_actions_is_rejected(self):
        foreign = self.root / "foreign-actions"
        foreign.mkdir()
        self.config.mkdir(parents=True)
        (self.config / "quick-actions").symlink_to(foreign, target_is_directory=True)
        self.assertNotEqual(self.run_install().returncode, 0)
        self.assertEqual(list(foreign.iterdir()), [])


if __name__ == "__main__":
    unittest.main()
