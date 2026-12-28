"""Exercise installer section routing in isolated homes."""

import json
import os
from pathlib import Path
import pty
import shutil
import subprocess
import tempfile
import tomllib
import unittest


ROOT = Path(__file__).resolve().parents[1]
DESKTOP = ("private", "sheprd", "vault", "desktop-assets", "appimage-sources", "tools", "ai", "desktop")
ALL_SECTIONS = ("profile", "base", *DESKTOP, "neovim", "completions", "shell")


class InstallSectionsTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.home = Path(self.temp.name)
        self.env = {**os.environ, "HOME": str(self.home), "ZDOTDIR": str(self.home),
                    "XDG_CONFIG_HOME": str(self.home / ".config")}
        self.env.pop("DOTFILES_PROFILE", None)

    def run_install(self, *args):
        return subprocess.run(["zsh", str(ROOT / "install"), *args], env=self.env, cwd=self.home,
                              stdin=subprocess.DEVNULL,
                              text=True, capture_output=True, timeout=10)

    def profile(self, value):
        config = self.home / ".zshrc.d"
        config.mkdir(exist_ok=True)
        (config / "profile.zsh").write_text(f'export DOTFILES_PROFILE="{value}"\n')

    def test_server_neovim_section_prepares_plugins_without_mise(self):
        self.profile("server")
        self.env["DOTFILES_PROFILE"] = "desktop"
        repo = self.make_fixture("")
        helper = repo / "bin/maintain-neovim"
        helper.write_text('#!/bin/sh\nprintf "%s\\n" "$*" >> "$HOME/stages"\n'
                          'if [ "$2" = check ]; then exit 0; fi\n'
                          'exit "$TEST_PLUGIN_EXIT"\n')
        helper.chmod(0o755)
        mise = self.home / ".local/bin/mise"
        mise.parent.mkdir(parents=True)
        mise.write_text('#!/bin/sh\ntouch "$HOME/mise-ran"\nexit 99\n')
        mise.chmod(0o755)
        for plugin_exit in (0, 42):
            with self.subTest(plugin_exit=plugin_exit):
                (self.home / "stages").unlink(missing_ok=True)
                result = subprocess.run(
                    ["zsh", str(repo / "install"), "--section", "neovim"],
                    env={**self.env, "TEST_PLUGIN_EXIT": str(plugin_exit)},
                    cwd=self.home, text=True, capture_output=True, timeout=10)
                self.assertEqual(result.returncode, plugin_exit, result.stdout + result.stderr)
                self.assertEqual((self.home / "stages").read_text().splitlines(), ["plugins check", "plugins install"])
                self.assertFalse((self.home / "mise-ran").exists())


    def test_help_lists_sections_without_touching_home(self):
        result = self.run_install("--help")
        self.assertEqual(result.returncode, 0, result.stderr)
        for section in ALL_SECTIONS:
            self.assertIn(f"make install-{section}", result.stdout)
        self.assertIn("plugins for available Codex and Antigravity CLIs", result.stdout)
        self.assertEqual(list(self.home.iterdir()), [])

    def test_invalid_arguments_and_missing_profile_fail_before_changes(self):
        for args in (("--section",), ("--section", "missing"), ("--bad",),
                     ("--section", "vault", "extra"), ("--section", "vault")):
            with self.subTest(args=args):
                result = self.run_install(*args)
                self.assertNotEqual(result.returncode, 0)
                self.assertTrue(result.stderr)
                self.assertEqual(list(self.home.iterdir()), [])

    def run_flatpak_section(self, section, flatpak_state, installed=(), cpu="x86_64"):
        self.profile("desktop")
        repo = self.make_fixture('''
configure_stow_apply() { touch "$HOME/stow" }
CPUTYPE="$TEST_CPU"
has() {
  case "$1" in
    jq) [[ "$TEST_FLATPAK" != missing-jq ]] ;;
    flatpak) [[ "$TEST_FLATPAK" != missing ]] ;;
    *) return 1 ;;
  esac
}
flatpak() {
  case "$*" in
    "list --app --columns=application")
      if [[ "$TEST_FLATPAK" == broken ]]; then
        print -u2 "Cannot read installed apps"
        return 42
      fi
      print -r -- it.mijorus.gearlever.extra
      if [[ "$TEST_FLATPAK" == installed || "$TEST_FLATPAK" == gear-only ]]; then print -r -- it.mijorus.gearlever; fi
      if [[ "$TEST_FLATPAK" == installed || "$TEST_FLATPAK" == sane-only ]]; then print -r -- io.github.AllanChain.sane-break; fi ;;
    "remote-add --user --if-not-exists flathub "*)
      print -r -- "flatpak $*" >> "$HOME/commands" ;;
    "install --user --noninteractive -y flathub "*)
      print -r -- "flatpak $*" >> "$HOME/commands"
      if [[ "$TEST_FLATPAK" == install-error ]]; then return 43; fi ;;
    "run it.mijorus.gearlever --list-installed --json")
      touch "$HOME/inventory"
      if [[ "$TEST_FLATPAK" == inventory-error ]]; then return 44; fi
      print -r -- "$TEST_INVENTORY" ;;
    "run it.mijorus.gearlever --set-update-source "*)
      shift 3
      print -rl -- "$@" >> "$HOME/sources"
      if [[ "$TEST_FLATPAK" == source-error ]]; then return 45; fi ;;
    "override --user --show"*) return 0 ;;
    *) return 90 ;;
  esac
}
sudo() {
  [[ "$*" == "apt-get install -y flatpak" ]] || return 91
  print -r -- "$*" >> "$HOME/commands"
  TEST_FLATPAK=ready
}
''')
        (repo / "prv/.var/app/org.fixture.App").mkdir(parents=True, exist_ok=True)
        return subprocess.run(["zsh", str(repo / "install"), "--section", section],
                              env={**self.env, "TEST_FLATPAK": flatpak_state, "TEST_CPU": cpu,
                                   "TEST_INVENTORY": json.dumps({"schema_version": 1, "installed": installed})},
                              cwd=self.home, text=True, capture_output=True, timeout=10)

    def test_desktop_assets_reports_permissions_on_first_flatpak_install(self):
        result = self.run_flatpak_section("desktop-assets", "missing")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        commands = (self.home / "commands").read_text().splitlines()
        self.assertEqual(commands[0], "apt-get install -y flatpak")
        self.assertIn("flatpak remote-add --user --if-not-exists flathub ", commands[1])
        self.assertEqual(commands[-1], "flatpak install --user --noninteractive -y flathub "
                                       "it.mijorus.gearlever io.github.AllanChain.sane-break")
        self.assertIn("flatpak override --user --filesystem=", result.stdout)
        self.assertIn("org.fixture.App", result.stdout)

    def test_desktop_assets_installs_only_missing_flatpak(self):
        for state, missing in (("gear-only", "io.github.AllanChain.sane-break"),
                               ("sane-only", "it.mijorus.gearlever")):
            with self.subTest(state=state):
                result = self.run_flatpak_section("desktop-assets", state)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                commands = self.home / "commands"
                self.assertEqual(commands.read_text().splitlines()[-1],
                                 f"flatpak install --user --noninteractive -y flathub {missing}")
                commands.unlink()

    def test_desktop_assets_reuses_installed_flatpaks(self):
        result = self.run_flatpak_section("desktop-assets", "installed")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertFalse((self.home / "commands").exists())
        self.assertFalse((self.home / "sources").exists())
        self.assertFalse((self.home / "inventory").exists())

    def test_appimage_sources_skips_unintegrated_apps_without_installing_or_stowing(self):
        result = self.run_flatpak_section("appimage-sources", "gear-only")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("Skipping Buddy for OpenTodo: not integrated", result.stdout)
        self.assertIn("Skipping Music Assistant: not integrated", result.stdout)
        for marker in ("sources", "commands", "stow"):
            self.assertFalse((self.home / marker).exists())

    def test_appimage_sources_requires_dependencies_before_reading_inventory(self):
        for state, hint in (("missing-jq", "make base"), ("missing", "make install-desktop-assets")):
            with self.subTest(state=state):
                result = self.run_flatpak_section("appimage-sources", state)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(hint, result.stderr)
                self.assertFalse((self.home / "inventory").exists())
                self.assertFalse((self.home / "commands").exists())

    def test_appimage_sources_sets_only_music_assistant_source_on_arm(self):
        for cpu in ("aarch64", "arm64"):
            with self.subTest(cpu=cpu):
                result = self.run_flatpak_section("appimage-sources", "installed", [
                    {"desktop_id": "buddy_for_opentodo.desktop", "path": "/Buddy.appimage"},
                    {"desktop_id": "music_assistant.desktop", "path": "/Music.appimage"},
                ], cpu=cpu)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertIn("Skipping Buddy for OpenTodo: no AppImage configured for aarch64", result.stdout)
                self.assertIn("Configuring Music Assistant", result.stdout)
                self.assertEqual((self.home / "sources").read_text().splitlines(), [
                    "/Music.appimage", "--manager", "GithubUpdater", "repo=music-assistant/desktop-app",
                    "repo_filename=Music.Assistant_*_aarch64.AppImage", "allow_prereleases=false",
                ])
                (self.home / "sources").unlink()

    def test_appimage_sources_skips_sources_on_unsupported_cpu(self):
        result = self.run_flatpak_section("appimage-sources", "missing-jq", cpu="riscv64")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("Skipping AppImage update sources", result.stdout)
        self.assertIn("riscv64", result.stdout)
        self.assertFalse((self.home / "inventory").exists())
        self.assertFalse((self.home / "sources").exists())

    def test_appimage_sources_sets_sources_for_integrated_apps_only(self):
        result = self.run_flatpak_section("appimage-sources", "installed", [
            {"desktop_id": "buddy_for_opentodo.desktop", "path": "/My Apps/Buddy.appimage", "manager": None},
            {"desktop_id": "music_assistant.desktop", "path": "/Music.appimage", "manager": "GithubUpdater"},
            {"desktop_id": "other.desktop", "path": "/other.appimage", "manager": None},
        ])
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual((self.home / "sources").read_text().splitlines(), [
            "/My Apps/Buddy.appimage", "--manager", "GithubUpdater", "repo=OpenTodoApp/buddy-for-opentodo",
            "repo_filename=Buddy.for.OpenTodo_*_amd64.AppImage", "allow_prereleases=false",
            "/Music.appimage", "--manager", "GithubUpdater", "repo=music-assistant/desktop-app",
            "repo_filename=Music.Assistant_*_amd64.AppImage", "allow_prereleases=false",
        ])

    def test_appimage_sources_propagates_gearlever_inventory_failure(self):
        result = self.run_flatpak_section("appimage-sources", "inventory-error")
        self.assertEqual(result.returncode, 44, result.stdout + result.stderr)
        self.assertFalse((self.home / "sources").exists())

    def test_appimage_sources_propagates_gearlever_source_failure(self):
        result = self.run_flatpak_section("appimage-sources", "source-error", [
            {"desktop_id": "music_assistant.desktop", "path": "/Music.appimage"},
        ])
        self.assertEqual(result.returncode, 45, result.stdout + result.stderr)
        self.assertEqual((self.home / "sources").read_text().splitlines()[0], "/Music.appimage")

    def test_desktop_assets_stops_on_flatpak_lookup_error(self):
        result = self.run_flatpak_section("desktop-assets", "broken")
        self.assertEqual(result.returncode, 42, result.stdout + result.stderr)
        self.assertIn("Cannot read installed apps", result.stderr)
        self.assertFalse((self.home / "commands").exists())

    def test_desktop_assets_reports_gearlever_install_failure(self):
        result = self.run_flatpak_section("desktop-assets", "install-error")
        self.assertEqual(result.returncode, 43, result.stdout + result.stderr)
        self.assertIn("flathub it.mijorus.gearlever", (self.home / "commands").read_text())

    def test_desktop_sections_refuse_server_before_changes(self):
        self.profile("server")
        self.env["DOTFILES_PROFILE"] = "desktop"
        before = (self.home / ".zshrc.d/profile.zsh").read_text()
        for section in DESKTOP:
            with self.subTest(section=section):
                result = self.run_install("--section", section)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("desktop", result.stderr)
                self.assertEqual((self.home / ".zshrc.d/profile.zsh").read_text(), before)
                self.assertEqual(list(self.home.iterdir()), [self.home / ".zshrc.d"])

    def test_vault_noninteractive_fails_before_changes(self):
        self.profile("desktop")
        result = self.run_install("--section", "vault")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("interactive", result.stderr.lower())
        self.assertEqual(sorted(p.name for p in (self.home / ".zshrc.d").iterdir()), ["profile.zsh"])

    def test_interactive_install_requires_private_rclone_template(self):
        self.profile("desktop")
        repo = self.make_fixture('''
is_interactive() { return 0 }
configure_profile() { DOTFILES_PROFILE=desktop }
require_zsh_login_shell() { return 0 }
configure_stow_apply() { return 0 }
setup_private_submodule() { return 0 }
prepare_stow_targets() { touch "$HOME_DIR/stow-prepare-ran" }
migrate_retired_managed_links() { return 0 }
stow_base_dotfiles() { return 0 }
add_secret_envs_from_vault() { touch "$HOME_DIR/secret-envs-ran" }
setup_storagebox_media_mount() { touch "$HOME_DIR/storagebox-ran" }
setup_flatpak() { return 42 }
''')
        for args in (("--section", "vault"), ()):
            with self.subTest(args=args):
                result = subprocess.run(["zsh", str(repo / "install"), *args],
                                        env=self.env, cwd=repo, stdin=subprocess.DEVNULL,
                                        text=True, capture_output=True, timeout=10)
                self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertIn("rclone.conf.template", result.stderr)
                for marker in ("stow-prepare-ran", "secret-envs-ran", "storagebox-ran"):
                    self.assertFalse((self.home / marker).exists())

    def test_cancelled_full_install_preserves_saved_profile(self):
        self.profile("server")
        self.env.update(DOTFILES_PROFILE="desktop", DOTFILES_ALLOW_NON_ZSH_SHELL="1",
                        DOTFILES_STOW_CONFIRM_APPLY="0")
        result = self.run_install()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("DOTFILES_STOW_CONFIRM_APPLY", result.stderr)
        self.assertEqual((self.home / ".zshrc.d/profile.zsh").read_text(),
                         'export DOTFILES_PROFILE="server"\n')

    def test_interactive_make_install_applies_links_only_after_confirmation(self):
        repo = self.make_fixture('''
stow() {
  print -r -- "$*" >> "$HOME_DIR/stow-calls"
  command stow "$@"
}
setup_private_submodule() {
  install_with_stow -d "$BASE_DIR/stow-fixture" -t "$HOME_DIR" sample
  exit $?
}
''')
        source = repo / "stow-fixture/sample/proof.conf"
        source.parent.mkdir(parents=True)
        source.write_text("fixture\n")
        target = self.home / "proof.conf"
        shutil.copy(ROOT / "Makefile", repo / "Makefile")
        git = repo / "bin/git"
        git.write_text("#!/bin/sh\nexit 0\n")
        git.chmod(0o755)
        env = {**self.env, "DOTFILES_PROFILE": "desktop", "DOTFILES_STOW_CONFIRM_APPLY": "0",
               "DOTFILES_ALLOW_NON_ZSH_SHELL": "1", "PATH": f"{git.parent}:{os.environ['PATH']}"}
        for answer in (b"n\n", b"\x04", b"\n"):
            with self.subTest(answer=answer):
                approved = answer == b"\n"
                self.profile("server")
                master, slave = pty.openpty()
                try:
                    os.write(master, answer)
                    result = subprocess.run(
                        ["make", "--no-print-directory", "-o", "base", "install"],
                        env=env, cwd=repo, stdin=slave, stdout=subprocess.PIPE,
                        stderr=subprocess.STDOUT, text=True, timeout=10,
                    )
                finally:
                    os.close(master)
                    os.close(slave)

                if answer == b"\x04":
                    self.assertNotEqual(result.returncode, 0, result.stdout)
                    self.assertIn("Error: Could not read installation confirmation.", result.stdout)
                else:
                    self.assertEqual(result.returncode, 0, result.stdout)
                self.assertIn("Profile: desktop", result.stdout)
                self.assertEqual(target.is_symlink(), approved, result.stdout)
                calls = self.home / "stow-calls"
                if approved:
                    self.assertEqual(target.resolve(strict=True), source)
                    self.assertEqual(len(calls.read_text().splitlines()), 1)
                else:
                    self.assertFalse(calls.exists())
                    self.assertFalse(target.exists(), result.stdout)
                profile = "desktop" if approved else "server"
                self.assertEqual((self.home / ".zshrc.d/profile.zsh").read_text(),
                                 f'export DOTFILES_PROFILE="{profile}"\n')
                self.assertIn("Apply dotfiles to your home directory? [Y/n]", result.stdout)
                if answer == b"n\n":
                    self.assertIn("Installation cancelled. No dotfiles links were applied.", result.stdout)
                self.assertNotIn("git submodule update", result.stdout)
                self.assertNotIn("./install", result.stdout)

    def test_failed_shell_preflight_does_not_create_profile(self):
        repo = self.make_fixture('require_zsh_login_shell() { return 42 }\n')
        result = subprocess.run(["zsh", str(repo / "install")],
                                env={**self.env, "DOTFILES_PROFILE": "desktop"},
                                stdin=subprocess.DEVNULL, text=True, capture_output=True, timeout=10)
        self.assertEqual(result.returncode, 42, result.stdout + result.stderr)
        self.assertFalse((self.home / ".zshrc.d").exists())

    def test_saving_unchanged_profile_preserves_existing_file(self):
        self.profile("server")
        path = self.home / ".zshrc.d/profile.zsh"
        original = '# Local profile\nexport DOTFILES_PROFILE="server"\n'
        path.write_text(original)
        result = self.run_install("--section", "profile")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(path.read_text(), original)

    def test_make_skills_obeys_private_section_profile_and_confirmation(self):
        repo = self.make_fixture('''
setup_private_submodule() { return 0 }
setup_herdr() { return 0 }
''')
        shutil.copy(ROOT / "Makefile", repo / "Makefile")
        source = repo / "prv/.agents/skills/example/SKILL.md"
        source.parent.mkdir(parents=True)
        source.write_text("fixture\n")
        (self.home / ".config").mkdir()
        (self.home / ".var/app").mkdir(parents=True)
        for profile, confirmation in (("server", "1"), ("desktop", "0"), ("desktop", "1")):
            with self.subTest(profile=profile, confirmation=confirmation):
                self.profile(profile)
                result = subprocess.run(["make", "-s", "-C", str(repo), "skills"],
                                        env={**self.env, "DOTFILES_STOW_CONFIRM_APPLY": confirmation},
                                        stdin=subprocess.DEVNULL, text=True, capture_output=True, timeout=10)
                target = self.home / ".agents/skills/example/SKILL.md"
                if profile == "desktop" and confirmation == "1":
                    self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                    self.assertEqual(target.resolve(), source)
                else:
                    self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
                    self.assertFalse(target.exists())

    def test_invalid_saved_profile_stops_before_setup(self):
        self.profile("desktop")
        path = self.home / ".zshrc.d/profile.zsh"
        repo = self.make_fixture('require_zsh_login_shell() { return 42 }')
        for content in ('false\nexport DOTFILES_PROFILE=desktop\n',
                        'export DOTFILES_PROFILE=desktop\nfalse\n',
                        'export DOTFILES_PROFILE="desktop\n"\n'):
            for args in ((), ("--section", "profile"), ("--section", "vault")):
                with self.subTest(content=content, args=args):
                    path.write_text(content)
                    result = subprocess.run(["zsh", str(repo / "install"), *args], env=self.env,
                                            stdin=subprocess.DEVNULL, text=True, capture_output=True, timeout=10)
                    self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
                    self.assertIn("profile", result.stderr)
                    self.assertEqual(path.read_text(), content)

    def test_explicit_profile_repairs_invalid_saved_value(self):
        self.profile("desktop\n")
        self.env["DOTFILES_PROFILE"] = "desktop"
        result = self.run_install("--section", "profile")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual((self.home / ".zshrc.d/profile.zsh").read_text(),
                         'export DOTFILES_PROFILE="desktop"\n')

    def test_missing_section_prerequisites_fail_before_changes(self):
        self.profile("desktop")
        for section in ("private", "ai"):
            with self.subTest(section=section):
                result = self.run_install("--section", section)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("first", result.stderr)
                self.assertEqual(list(self.home.iterdir()), [self.home / ".zshrc.d"])

    def test_neovim_section_preflights_before_mise_tools_and_plugin_maintenance(self):
        self.profile("desktop")
        self.env["DOTFILES_PROFILE"] = "server"
        repo = self.make_fixture("")
        helper = repo / "bin/maintain-neovim"
        helper.write_text('#!/bin/sh\nprintf "%s\\n" "$*" >> "$HOME/stages"\n'
                          'if [ "$2" = check ]; then exit "${TEST_PREFLIGHT_EXIT:-0}"; fi\n'
                          'if [ "$2" = install ]; then exit "${TEST_PLUGIN_EXIT:-0}"; fi\n')
        helper.chmod(0o755)
        mise = self.home / ".local/bin/mise"
        mise.parent.mkdir(parents=True)
        mise.write_text('#!/bin/sh\nprintf "%s\\n" "$*" >> "$HOME/stages"\n'
                        'exit "${TEST_MISE_EXIT:-0}"\n')
        mise.chmod(0o755)
        cases = (("missing base", 91, 0, 0, 91, ["plugins check"]),
                 ("old Neovim", 92, 0, 0, 92, ["plugins check"]),
                 ("mise failure", 0, 0, 42, 42, ["plugins check", "install"]),
                 ("plugin failure", 0, 42, 0, 42,
                  ["plugins check", "install", "plugins install"]),
                 ("success", 0, 0, 0, 0,
                  ["plugins check", "install", "plugins install"]))
        for name, preflight_exit, plugin_exit, mise_exit, expected_exit, expected_stages in cases:
            with self.subTest(case=name):
                (self.home / "stages").unlink(missing_ok=True)
                self.env["TEST_PREFLIGHT_EXIT"] = str(preflight_exit)
                self.env["TEST_PLUGIN_EXIT"] = str(plugin_exit)
                self.env["TEST_MISE_EXIT"] = str(mise_exit)
                result = subprocess.run(["zsh", str(repo / "install"), "--section", "neovim"],
                                        env=self.env, cwd=self.home, text=True,
                                        capture_output=True, timeout=10)
                self.assertEqual(result.returncode, expected_exit, result.stdout + result.stderr)
                self.assertEqual((self.home / "stages").read_text().splitlines(), expected_stages)


    def test_neovim_section_refreshes_completions_after_successful_setup(self):
        self.profile("desktop")
        repo = self.make_fixture('''
setup_neovim() { print -r -- setup >> "$HOME/stages"; return "$TEST_SETUP_EXIT" }
''')
        completions = repo / "bin/update-shell-completions"
        completions.write_text('#!/bin/sh\nprintf "completions\\n" >> "$HOME/stages"\n'
                               'exit "$TEST_COMPLETIONS_EXIT"\n')
        for setup_exit, completion_exit, expected_exit, stages in (
            (42, 0, 42, ["setup"]),
            (0, 43, 43, ["setup", "completions"]),
            (0, 0, 0, ["setup", "completions"]),
        ):
            with self.subTest(setup_exit=setup_exit, completion_exit=completion_exit):
                (self.home / "stages").unlink(missing_ok=True)
                result = subprocess.run(
                    ["zsh", str(repo / "install"), "--section", "neovim"],
                    env={**self.env, "TEST_SETUP_EXIT": str(setup_exit),
                         "TEST_COMPLETIONS_EXIT": str(completion_exit)},
                    cwd=self.home, text=True, capture_output=True, timeout=10,
                )
                self.assertEqual(result.returncode, expected_exit, result.stdout + result.stderr)
                self.assertEqual((self.home / "stages").read_text().splitlines(), stages)

    def test_full_install_preserves_vim_fallback_and_propagates_supported_neovim_failures(self):
        repo = self.make_fixture('''
configure_profile() { DOTFILES_PROFILE="$TEST_INSTALL_PROFILE" }
configure_stow_apply() { STOW_APPLY=true }
require_zsh_login_shell() { return 0 }
setup_private_submodule() { return 0 }
migrate_retired_managed_links() { return 0 }
stow_base_dotfiles() { print base >> "$HOME_DIR/order" }
add_secret_envs_from_vault() { return 0 }
setup_rclone() { return 0 }
setup_storagebox_media_mount() { return 0 }
sudo() { return 94 }
flatpak() {
  [[ "$*" == "list --app --columns=application" ]] || return 93
  print flatpak >> "$HOME_DIR/order"
  print -l it.mijorus.gearlever io.github.AllanChain.sane-break
}
install_with_stow() { return 0 }
setup_herdr() { return 0 }
setup_desktop_assets() { return 0 }
configure_git_conflict_style() { return 0 }
setup_codex() { print codex >> "$HOME_DIR/order" }
setup_opencode() { print opencode >> "$HOME_DIR/order" }
setup_antigravity_cli() { print agy >> "$HOME_DIR/order" }
resolve_optional_tool_with_mise_shims() { REPLY=''; }
setup_vim() { print vim >> "$HOME_DIR/order" }
setup_terminal_emulator() { print terminal >> "$HOME_DIR/order" }
setup_kde_terminal_shortcut() { print kde >> "$HOME_DIR/order" }
setup_user_systemd_units() { print units >> "$HOME_DIR/order" }
has() { [[ "$1" == flatpak || "$1" == vim || ( "$1" == nvim && "$TEST_NVIM_VERSION" != missing ) ]] }
nvim() { [[ "$TEST_NVIM_VERSION" != broken ]] || return 42; print -r -- "NVIM v$TEST_NVIM_VERSION" }
''')
        helper = repo / "bin/maintain-neovim"
        helper.write_text('#!/bin/sh\nprintf "%s\n" "$2" >> "$HOME/order"\n'
                          'case "$TEST_NVIM_VERSION" in missing|0.9.5|0.11.2) exit 92;; esac\n'
                          'if [ "$2" = check ]; then exit 0; fi\n'
                          'exit "${TEST_PLUGIN_EXIT:-0}"\n')
        helper.chmod(0o755)
        mise = self.home / ".local/bin/mise"
        mise.parent.mkdir(parents=True)
        (repo / ".config/mise").mkdir(parents=True)
        (repo / ".config/mise/config.toml").write_text("[tools]\n")
        mise.write_text('#!/bin/sh\necho "mise $*" >> "$HOME/order"\n')
        mise.chmod(0o755)
        completions = repo / "bin/update-shell-completions"
        completions.write_text('#!/bin/sh\nprintf "completions\n" >> "$HOME/order"\n')
        editor_path = self.home / ".zshrc.d/editor.zsh"
        for profile in ("desktop", "server"):
            for version, plugin_exit, succeeds in (("missing", 0, True), ("0.9.5", 0, True),
                                                   ("0.11.2", 0, True), ("0.11.3", 0, True),
                                                   ("0.12.0", 42, False), ("broken", 0, False),
                                                   ("invalid", 0, False)):
                with self.subTest(profile=profile, version=version, plugin_exit=plugin_exit):
                    order = self.home / "order"
                    order.unlink(missing_ok=True)
                    editor_path.unlink(missing_ok=True)
                    result = subprocess.run(["zsh", str(repo / "install")],
                                            env={**self.env, "TEST_INSTALL_PROFILE": profile, "TEST_NVIM_VERSION": version,
                                                 "TEST_PLUGIN_EXIT": str(plugin_exit)},
                                            cwd=repo, stdin=subprocess.DEVNULL, text=True,
                                            capture_output=True, timeout=10)
                    stages = order.read_text().splitlines() if order.exists() else []
                    if not succeeds:
                        self.assertFalse(editor_path.exists(), "failed preparation selected an editor")
                        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
                        if plugin_exit:
                            self.assertEqual(result.returncode, plugin_exit)
                        self.assertNotIn("codex", stages)
                        continue
                    self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                    later = (["codex", "opencode", "agy"] if profile == "desktop" else []) + ["completions"]
                    modern = version == "0.11.3"
                    expected = ["base"] + (["flatpak", "mise install"] if profile == "desktop" else [])
                    expected += (["check", "install"] if modern else []) + later
                    expected += ([] if modern else ["vim"]) + (["terminal", "kde", "units"] if profile == "desktop" else [])
                    self.assertEqual(stages, expected)
                    editor = editor_path.read_text()
                    self.assertIn("export EDITOR=" + ("nvim" if modern else "vim"), editor)
                    if not modern:
                        order.unlink()
                        explicit = subprocess.run(["zsh", str(repo / "install"), "--section", "neovim"],
                                                  env={**self.env, "TEST_NVIM_VERSION": version}, cwd=repo,
                                                  stdin=subprocess.DEVNULL, text=True, capture_output=True, timeout=10)
                        self.assertNotEqual(explicit.returncode, 0, explicit.stdout + explicit.stderr)
                        self.assertEqual(order.read_text().splitlines() if order.exists() else [], ["check"])


    def test_ai_section_installs_only_missing_agent_plugins(self):
        self.profile("desktop")
        (self.home / ".codex").mkdir()
        repo = self.make_fixture('''
configure_stow_apply() { return 0 }
setup_codex() { touch "$HOME_DIR/configured"; }
setup_opencode() { return 0 }
setup_antigravity_cli() { return 0 }
''')
        local_bin = self.home / ".local/bin"
        local_bin.mkdir(parents=True)
        shadow_bin = self.home / "shadow-bin"
        shadow_bin.mkdir()
        env = {**self.env, "PATH": f"{shadow_bin}:{self.env['PATH']}"}
        scripts = {
            "codex": '''#!/bin/sh
  case "$*" in
    "plugin marketplace list --json") cat "$HOME/codex-marketplaces.json" ;;
    "plugin list --marketplace sourcetap --available --json"|"plugin list --marketplace hbox --available --json")
      cat "$HOME/$4.json" ;;
    "plugin list --marketplace zewelor --json"|"plugin list --marketplace zewelor --available --json")
      if [ -f "$HOME/codex-marketplace-added" ] ||
        [ "$(cat "$HOME/codex-marketplaces.json")" != '{"marketplaces": []}' ]; then
        cat "$HOME/codex-plugins.json"
      else
        echo '{"installed": []}'
      fi ;;
    "plugin marketplace add "*)
      touch "$HOME/codex-marketplace-added"
      printf '%s\\n' "codex $*" >> "$HOME/plugin-calls" ;;
    "plugin add "*) printf '%s\\n' "codex $*" >> "$HOME/plugin-calls" ;;
    *) exit 99 ;;
  esac
''',
            "agy": '''#!/bin/sh
  case "$*" in
    "plugin list --json") cat "$HOME/agy-plugins.json" ;;
    "plugin install "*) printf '%s\\n' "agy $*" >> "$HOME/plugin-calls" ;;
    *) exit 99 ;;
  esac
''',
        }
        for name, script in scripts.items():
            binary = local_bin / name
            binary.write_text(script)
            binary.chmod(0o755)
            shadow = shadow_bin / name
            shadow.write_text("#!/bin/sh\nexit 98\n")
            shadow.chmod(0o755)
        for name in ("commands", "skills"):
            (self.home / ".agents" / name).mkdir(parents=True)
        codex_marketplaces = self.home / "codex-marketplaces.json"
        codex_plugins = self.home / "codex-plugins.json"
        agy_plugins = self.home / "agy-plugins.json"
        calls = self.home / "plugin-calls"
        source = "https://github.com/zewelor/agents-skills"
        marketplace_add = f"codex plugin marketplace add {source}.git --ref main"
        extra_sources = {"sourcetap": "ssh://git@github.com/zewelor/sourcetap.git",
                         "hbox": "https://github.com/zewelor/hbox.git"}
        extra_markets = [{"name": name, "marketplaceSource": {"source": url}}
                         for name, url in extra_sources.items()]
        expected = [marketplace_add,
                    f"codex plugin marketplace add {extra_sources['sourcetap']} --ref plugin-v0.5.0",
                    f"codex plugin marketplace add {extra_sources['hbox']}"]
        for name in ("engineering", "infra", "planning-and-writing", "media", "memory"):
            expected.extend((f"codex plugin add {name}@zewelor",
                             f"agy plugin install {source}/tree/main/plugins/{name}"))
        expected.extend(["codex plugin add sourcetap@sourcetap", "codex plugin add hbox@hbox"])
        agy_skills = {"engineering": ["guided-review"], "infra": ["renovate-maintainer"],
                      "planning-and-writing": ["in-your-own-words"], "media": ["transcribe"],
                      "memory": ["recall"]}

        config = self.home / ".codex/config.toml"
        custom = '[mcp_servers.sourcetap]\nenabled = false\nurl = "https://example.org/mcp"\n'
        previous = [name for name in agy_skills if name != "memory"]
        for marketplace, codex_ids, agy_names, expected_calls in (
            (f"{source}.git", [f"{name}@zewelor" for name in previous], previous,
             ["codex plugin add memory@zewelor", f"agy plugin install {source}/tree/main/plugins/memory"]),
            (None, [], [], expected),
            (f"{source}.git", ["engineering@zewelor", "infra@zewelor", "media@zewelor", "memory@zewelor"],
             list(agy_skills),
             ["codex plugin add planning-and-writing@zewelor"]),
            (None, ["engineering@zewelor", "infra@zewelor", "media@zewelor", "memory@zewelor"],
             list(agy_skills),
             [marketplace_add, "codex plugin add planning-and-writing@zewelor"]),
            ("ssh://git@github.com/zewelor/agents-skills.git", [f"{name}@zewelor" for name in agy_skills],
             list(agy_skills), []),
        ):
            with self.subTest(marketplace=marketplace, codex_ids=codex_ids, agy_names=agy_names):
                calls.unlink(missing_ok=True)
                (self.home / "codex-marketplace-added").unlink(missing_ok=True)
                fresh = marketplace is None and not codex_ids
                config.write_text(custom if fresh else "")
                for name in extra_sources:
                    item = {"pluginId": f"{name}@{name}", "enabled": False}
                    (self.home / f"{name}.json").write_text(json.dumps({
                        "installed": [] if fresh else [item], "available": [item] if fresh else []
                    }))
                codex_marketplaces.write_text(json.dumps({"marketplaces": [
                    {"name": "zewelor", "marketplaceSource": {"source": marketplace}}
                ] + extra_markets if marketplace else ([] if fresh else extra_markets)}))
                codex_plugins.write_text(json.dumps({"installed": [
                    {"pluginId": plugin_id, "enabled": False} for plugin_id in codex_ids
                ], "available": [{"pluginId": f"{name}@zewelor"} for name in agy_skills]}))
                agy_plugins.write_text(json.dumps([
                    {"name": name, "enabled": False, "skills": agy_skills[name]} for name in agy_names
                ]))
                result = subprocess.run(["zsh", str(repo / "install"), "--section", "ai"],
                                        env=env, cwd=repo, text=True, capture_output=True, timeout=10)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertEqual(calls.read_text().splitlines() if calls.exists() else [], expected_calls)

                if fresh:
                    saved = tomllib.loads(config.read_text())
                    self.assertEqual(saved["mcp_servers"], tomllib.loads(custom)["mcp_servers"])
                    self.assertFalse(saved["plugins"]["sourcetap@sourcetap"]["mcp_servers"]["sourcetap"]["enabled"])
                else:
                    self.assertEqual(config.read_text(), "")
        # Both catalogs exist, but only hbox is installed.
        original = '# Keep local preferences\n[plugins."hbox@hbox"]\nenabled = true'
        config.write_text(original)
        env["SOURCETAP_MCP_TOKEN"] = "test-only-secret"
        (self.home / "sourcetap.json").write_text(json.dumps({
            "installed": [], "available": [{"pluginId": "sourcetap@sourcetap"}]
        }))
        result = subprocess.run(["zsh", str(repo / "install"), "--section", "ai"],
                                env=env, cwd=repo, text=True, capture_output=True, timeout=10)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(calls.read_text().splitlines(), ["codex plugin add sourcetap@sourcetap"])
        calls.unlink()
        saved = config.read_text()
        self.assertTrue(saved.startswith(original))
        self.assertNotIn(env["SOURCETAP_MCP_TOKEN"], saved + result.stdout + result.stderr)
        settings = tomllib.loads(saved)
        plugin = settings["plugins"]["sourcetap@sourcetap"]
        self.assertIs(plugin["mcp_servers"]["sourcetap"]["enabled"], False)
        server = settings["mcp_servers"]["sourcetap"]
        self.assertEqual(server["startup_timeout_sec"], 15)
        self.assertEqual(server["tool_timeout_sec"], 75)
        self.assertIs(server["required"], False)
        (self.home / "sourcetap.json").write_text(json.dumps({
            "installed": [{"pluginId": "sourcetap@sourcetap", "enabled": True}], "available": []
        }))
        result = subprocess.run(["zsh", str(repo / "install"), "--section", "ai"],
                                env=env, cwd=repo, text=True, capture_output=True, timeout=10)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(config.read_text(), saved)
        self.assertFalse(calls.exists())

        bundled = '[plugins."sourcetap@sourcetap".mcp_servers.sourcetap]\nenabled = true\n'
        config.write_text(bundled)
        result = subprocess.run(["zsh", str(repo / "install"), "--section", "ai"],
                                env=env, cwd=repo, text=True, capture_output=True, timeout=10)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(config.read_text(), bundled)

        configured = self.home / "configured"
        configured.unlink()
        codex_marketplaces.write_text(json.dumps({"marketplaces": [
            {"name": "zewelor", "marketplaceSource": {"source": "/other/marketplace"}}
        ]}))
        result = subprocess.run(["zsh", str(repo / "install"), "--section", "ai"],
                                env=env, cwd=repo, text=True, capture_output=True, timeout=10)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("zewelor", result.stderr)
        self.assertFalse(calls.exists())
        self.assertFalse(configured.exists())

        codex_marketplaces.write_text(json.dumps({"marketplaces": [
            {"name": "zewelor", "marketplaceSource": {"source": f"{source}.git"}}
        ] + extra_markets}))
        codex_plugins.write_text(json.dumps({"installed": [
            {"pluginId": f"{name}@zewelor"} for name in previous
        ], "available": []}))
        result = subprocess.run(["zsh", str(repo / "install"), "--section", "ai"],
                                env=env, cwd=repo, text=True, capture_output=True, timeout=10)
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("missing memory", result.stderr)
        self.assertIn("codex plugin marketplace upgrade zewelor", result.stderr)
        self.assertFalse(calls.exists())
        self.assertFalse(configured.exists())

        codex_plugins.write_text(json.dumps({"installed": [], "available": [
            {"pluginId": f"{name}@zewelor"} for name in agy_skills
        ]}))
        agy_plugins.write_text('[{"name": "infra", "skills": ["unrelated-skill"]}]')
        result = subprocess.run(["zsh", str(repo / "install"), "--section", "ai"],
                                env=env, cwd=repo, text=True, capture_output=True, timeout=10)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("renovate-maintainer", result.stderr)
        self.assertFalse(calls.exists())
        self.assertFalse(configured.exists())

        (self.home / "sourcetap.json").write_text('{"installed":[],"available":[]}')
        (self.home / '.codex/config.toml').write_text(
            '[plugins."engineering@zewelor"]\nenabled = false\n[plugins."sourcetap@sourcetap"]\nenabled = false\n'
        )
        disabled = (self.home / ".codex/config.toml").read_bytes()
        agy_plugins.write_text(json.dumps([
            {"name": name, "skills": skills} for name, skills in agy_skills.items()
        ]))
        result = subprocess.run(["zsh", str(repo / "install"), "--section", "ai"],
                                env=env, cwd=repo, text=True, capture_output=True, timeout=10)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual((self.home / ".codex/config.toml").read_bytes(), disabled)
        self.assertEqual(calls.read_text().splitlines(), [
            "codex plugin add infra@zewelor", "codex plugin add planning-and-writing@zewelor",
            "codex plugin add media@zewelor", "codex plugin add memory@zewelor",
        ])

    def test_ai_section_uses_available_clients_and_checks_them_before_setup(self):
        self.profile("desktop")
        repo = self.make_fixture('''
configure_stow_apply() { return 0 }
setup_codex() { touch "$HOME_DIR/configured"; }
setup_opencode() { return 0 }
setup_antigravity_cli() { return 0 }
''')
        for name in ("commands", "skills"):
            (self.home / ".agents" / name).mkdir(parents=True)
        local_bin = self.home / ".local/bin"
        local_bin.mkdir(parents=True)
        shims = self.home / ".local/share/mise/shims"
        shims.mkdir(parents=True)
        configured = self.home / "configured"
        calls = self.home / "plugin-calls"
        env = {**self.env, "PATH": "/usr/bin:/bin",
               "MISE_CONFIG_DIR": str(repo / "caller-config"),
               "MISE_GLOBAL_CONFIG_FILE": str(repo / "mise.toml"),
               "MISE_CEILING_PATHS": str(repo)}

        def cli(directory, name, body):
            executable = directory / name
            executable.write_text("#!/bin/sh\n" + body)
            executable.chmod(0o755)

        def install_ai():
            return subprocess.run(["zsh", str(repo / "install"), "--section", "ai"],
                                  env=env, cwd=repo, text=True, capture_output=True, timeout=10)

        result = install_ai()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertTrue(configured.exists())
        self.assertFalse(calls.exists())

        mise_context_check = '''[ "$PWD" = "$HOME" ] &&
  [ "$MISE_CONFIG_DIR" = "$HOME/.config/mise" ] &&
  [ -z "${MISE_GLOBAL_CONFIG_FILE+x}" ] &&
  [ "$MISE_CEILING_PATHS" = "$HOME" ] || {
    echo "AI setup inherited the caller's mise context" >&2
    exit 98
  }
'''
        cli(local_bin, "mise", mise_context_check + '[ "$*" = "bin-paths" ] || exit 99\n')
        cli(shims, "codex", 'echo "Stale Codex shim ran" >&2\nexit 42\n')
        cli(local_bin, "agy", mise_context_check + '''case "$*" in
  "plugin list --json") echo '[]' ;;
  "plugin install "*) printf '%s\\n' "$2 $3" >> "$HOME/plugin-calls" ;;
  *) exit 99 ;;
esac
''')
        result = install_ai()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("Warning: skipping codex", result.stderr)
        self.assertIn(str(shims / "codex"), result.stderr)
        self.assertEqual(calls.read_text().splitlines(), [
            f"install https://github.com/zewelor/agents-skills/tree/main/plugins/{name}"
            for name in ("engineering", "infra", "planning-and-writing", "media", "memory")
        ])

        configured.unlink()
        calls.unlink()
        (self.home / ".codex").mkdir()
        cli(local_bin, "codex", 'echo "Codex inventory failed" >&2\nexit 42\n')
        result = install_ai()
        self.assertEqual(result.returncode, 42, result.stdout + result.stderr)
        self.assertIn("Codex inventory failed", result.stderr)
        self.assertFalse(configured.exists())
        self.assertFalse(calls.exists())

        (local_bin / "codex").unlink()
        (shims / "codex").unlink()
        foreign = self.home / "foreign"
        foreign.mkdir()
        (self.home / ".gemini").symlink_to(foreign, target_is_directory=True)
        cli(local_bin, "agy", 'mkdir -p "$HOME/.gemini/config"\necho "[]"\n')
        result = install_ai()
        self.assertEqual(list(foreign.iterdir()), [])
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("must be a real directory", result.stderr)

        gemini = self.home / ".gemini"
        gemini.unlink()
        gemini.mkdir()
        (gemini / "GEMINI.md").write_text("My local rules\n")
        (repo / ".gemini").mkdir()
        (repo / ".gemini/GEMINI.md").write_text("Shared rules\n")
        result = install_ai()
        self.assertFalse((gemini / "config").exists())
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("GEMINI.md is a local file", result.stderr)

    def test_ai_section_configures_the_same_codex_home_as_the_cli(self):
        self.profile("desktop")
        repo = self.make_fixture('''
setup_opencode() { return 0 }
setup_antigravity_cli() { return 0 }
''')
        for name in ("commands", "skills"):
            (self.home / ".agents" / name).mkdir(parents=True)
        shared = repo / ".codex/AGENTS.md"
        shared.parent.mkdir()
        shared.write_text("shared instructions\n")
        rule = repo / ".codex/rules/keyctl.rules"
        rule.parent.mkdir()
        shutil.copy(ROOT / ".codex/rules/keyctl.rules", rule)
        alternate = repo / "alternate-codex"
        alternate.mkdir()
        binary = self.home / ".local/bin/codex"
        binary.parent.mkdir(parents=True)
        binary.write_text('''#!/bin/sh
codex_home=${CODEX_HOME:-$HOME/.codex}
case "$*" in
  "plugin marketplace list --json")
    [ -d "$codex_home" ] || exit 98
    printf '%s\\n' "$codex_home" > "$HOME/codex-profile"
    echo '{"marketplaces":[{"name":"zewelor","marketplaceSource":{"source":"https://github.com/zewelor/agents-skills"}}]}' ;;
  "plugin marketplace add "*)
    [ -d "$codex_home" ] || exit 98
    printf '%s\\n' "$codex_home" > "$HOME/codex-profile" ;;
  "plugin list --marketplace sourcetap --available --json"|"plugin list --marketplace hbox --available --json")
    printf '{"installed":[{"pluginId":"%s@%s"}],"available":[]}' "$4" "$4" ;;
  "plugin list --marketplace zewelor --json"|"plugin list --marketplace zewelor --available --json")
    echo '{"installed":[{"pluginId":"engineering@zewelor"},{"pluginId":"infra@zewelor"},{"pluginId":"planning-and-writing@zewelor"},{"pluginId":"media@zewelor"},{"pluginId":"memory@zewelor"}],"available":[]}' ;;
  *) exit 99 ;;
esac
''')
        binary.chmod(0o755)
        for name in ("AGENTS.md", "rules/default.rules"):
            with self.subTest(conflict=name):
                local_file = alternate / name
                local_file.parent.mkdir(exist_ok=True)
                local_file.write_text("My local rules\n")
                result = subprocess.run(["zsh", str(repo / "install"), "--section", "ai"], cwd=repo,
                                        env={**self.env, "PATH": "/usr/bin:/bin", "CODEX_HOME": str(alternate),
                                             "DOTFILES_STOW_CONFIRM_APPLY": "1"},
                                        capture_output=True, text=True, timeout=10)
                self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
                conflict = Path(name).parts[0]
                self.assertIn(conflict, result.stderr)
                self.assertEqual(local_file.read_text(), "My local rules\n")
                self.assertFalse((self.home / ".codex").exists())
                self.assertFalse((self.home / "codex-profile").exists())
                (alternate / conflict).rename(self.home / conflict)

        blocked_parent = self.home / "not-a-directory"
        blocked_parent.write_text("Keep this file\n")
        result = subprocess.run(["zsh", str(repo / "install"), "--section", "ai"], cwd=repo,
                                env={**self.env, "PATH": "/usr/bin:/bin", "CODEX_HOME": str(blocked_parent / "profile"),
                                     "DOTFILES_STOW_CONFIRM_APPLY": "1"},
                                capture_output=True, text=True, timeout=10)
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertFalse((self.home / ".codex").exists())
        self.assertEqual(blocked_parent.read_text(), "Keep this file\n")

        symlink_target = self.home / "other-location/subdir"
        symlink_target.mkdir(parents=True)
        (repo / "storage").symlink_to(symlink_target, target_is_directory=True)
        physical_profile = symlink_target.parent / "profile"
        for override, profile in ((alternate.name, alternate), ("new-codex", repo / "new-codex"),
                                  ("storage/../profile", physical_profile)):
            with self.subTest(profile=profile.name):
                result = subprocess.run(["zsh", str(repo / "install"), "--section", "ai"], cwd=repo,
                                        env={**self.env, "PATH": "/usr/bin:/bin", "CODEX_HOME": override,
                                             "DOTFILES_STOW_CONFIRM_APPLY": "1"},
                                        capture_output=True, text=True, timeout=10)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertEqual((self.home / "codex-profile").read_text().strip(), str(profile))
                self.assertEqual((profile / "AGENTS.md").resolve(strict=True), shared)
                config = profile / "config.toml"
                self.assertTrue(config.exists(), "Missing SourceTap MCP configuration")
                settings = tomllib.loads(config.read_text())
                server = settings["mcp_servers"]["sourcetap"]
                self.assertEqual(server["url"], "https://sourcetap.mcp.8567153.xyz/mcp")
                self.assertEqual(server["bearer_token_env_var"], "SOURCETAP_MCP_TOKEN")
                self.assertFalse((self.home / ".codex/config.toml").exists())
                for home in (profile, self.home / ".codex"):
                    rules = home / "rules"
                    self.assertTrue(rules.is_symlink())
                    self.assertEqual((rules / rule.name).resolve(strict=True), rule)
        self.assertEqual((self.home / ".codex/AGENTS.md").resolve(strict=True), shared)

        managed = self.home / "managed-bin"
        managed.mkdir()
        binary.rename(managed / "codex")
        mise_data = self.home / "custom-mise-data"
        shims = mise_data / "shims"
        shims.mkdir(parents=True)
        shim = shims / "codex"
        shim.write_text('#!/bin/sh\nunset CODEX_HOME\nexec "$HOME/managed-bin/codex" "$@"\n')
        shim.chmod(0o755)
        mise = binary.with_name("mise")
        mise.write_text('''#!/bin/sh
case "$1" in
  bin-paths) printf '%s\\n' "$HOME/managed-bin" ;;
  exec)
    [ "$MISE_EXEC_AUTO_INSTALL" = false ] || exit 98
    shift 2
    unset CODEX_HOME
    exec "$@" ;;
  *) exit 99 ;;
esac
''')
        mise.chmod(0o755)
        unused = self.home / "unused-codex"
        result = subprocess.run(["zsh", str(repo / "install"), "--section", "ai"], cwd=repo,
                                env={**self.env, "PATH": "/usr/bin:/bin", "CODEX_HOME": str(unused),
                                     "MISE_DATA_DIR": str(mise_data), "DOTFILES_STOW_CONFIRM_APPLY": "1"},
                                capture_output=True, text=True, timeout=10)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual((self.home / "codex-profile").read_text().strip(), str(self.home / ".codex"))
        self.assertFalse(unused.exists())

    def test_ai_section_links_opencode_instructions_in_the_config_directory(self):
        self.profile("desktop")
        repo = self.make_fixture('''
setup_codex() { return 0 }
setup_antigravity_cli() { return 0 }
resolve_optional_tool_with_mise_shims() { REPLY=''; }
''')
        for name in ("commands", "skills"):
            (self.home / ".agents" / name).mkdir(parents=True)
        shared = repo / ".codex/AGENTS.md"
        shared.parent.mkdir()
        shared.write_text("shared instructions\n")
        package = repo / ".opencode"
        package.mkdir()
        (package / "AGENTS.md").symlink_to(os.readlink(ROOT / ".opencode/AGENTS.md"))
        config = self.home / ".config/opencode"
        config.mkdir(parents=True)
        (config / "opencode.jsonc").write_text("{}\n")

        def run_ai():
            return subprocess.run(
                ["zsh", str(repo / "install"), "--section", "ai"],
                env={**self.env, "DOTFILES_STOW_CONFIRM_APPLY": "1"}, cwd=repo,
                text=True, capture_output=True, timeout=10,
            )

        target = config / "AGENTS.md"
        for _ in range(2):
            result = run_ai()
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertTrue(target.is_symlink())
            self.assertEqual(target.resolve(strict=True), shared)
        self.assertEqual((config / "opencode.jsonc").read_text(), "{}\n")
        self.assertFalse((self.home / ".opencode/AGENTS.md").is_symlink())

        target.unlink()
        target.write_text("local instructions\n")
        conflict = run_ai()
        self.assertNotEqual(conflict.returncode, 0, conflict.stdout + conflict.stderr)
        self.assertEqual(target.read_text(), "local instructions\n")

    def make_fixture(self, extra):
        repo = self.home / "fixture"
        (repo / ".zsh").mkdir(parents=True, exist_ok=True)
        (repo / "bin").mkdir(exist_ok=True)
        shutil.copy(ROOT / ".zsh/helpers.zsh", repo / ".zsh/helpers.zsh")
        (repo / "bin/update-shell-completions").write_text("#!/bin/sh\nexit 0\n")
        (repo / "bin/update-shell-completions").chmod(0o755)
        script = (ROOT / "install").read_text().rsplit("\nrun_installation", 1)[0]
        (repo / "install").write_text(script + "\n" + extra + '\nrun_installation "$@"\n')
        (repo / "install").chmod(0o755)
        return repo

    def test_generated_shell_files_do_not_write_through_links(self):
        repo = self.make_fixture('''
configure_git_conflict_style() { touch "$HOME_DIR/git-ran" }
has() { [[ "$1" == nvim ]] }
nvim() { print -r -- 'NVIM v0.11.3' }
''')
        for section, filename in (("profile", "profile.zsh"), ("shell", "editor.zsh")):
            for kind in ("directory_link", "file_link", "regular", "missing"):
                with self.subTest(section=section, kind=kind), tempfile.TemporaryDirectory() as temp:
                    root = Path(temp)
                    home, outside = root / "home", root / "outside"
                    home.mkdir()
                    outside.mkdir()
                    config = home / ".zshrc.d"
                    if kind == "directory_link":
                        config.symlink_to(outside, target_is_directory=True)
                    else:
                        config.mkdir()
                    target = config / filename
                    original = 'export DOTFILES_PROFILE="server"\n' if section == "profile" else "preserve\n"
                    if section == "shell":
                        (config / "profile.zsh").write_text('export DOTFILES_PROFILE="server"\n')
                    if kind == "file_link":
                        sentinel = outside / filename
                        sentinel.write_text(original)
                        target.symlink_to(sentinel)
                    elif kind != "missing":
                        target.write_text(original)
                        sentinel = target
                    managed = config / "hermes.zsh"
                    managed.symlink_to(root / "managed.zsh")
                    env = {**self.env, "HOME": str(home), "ZDOTDIR": str(home),
                           "XDG_CONFIG_HOME": str(home / ".config")}
                    if section == "profile":
                        env["DOTFILES_PROFILE"] = "desktop"
                    result = subprocess.run(["zsh", str(repo / "install"), "--section", section],
                                            env=env, cwd=repo, stdin=subprocess.DEVNULL,
                                            text=True, capture_output=True, timeout=10)
                    self.assertTrue(managed.is_symlink())
                    if kind in ("regular", "missing"):
                        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                        expected = 'DOTFILES_PROFILE="desktop"' if section == "profile" else "EDITOR=nvim"
                        self.assertIn(expected, target.read_text())
                    else:
                        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
                        bad_path = config if kind == "directory_link" else target
                        self.assertIn(str(bad_path), result.stderr)
                        self.assertEqual(sentinel.read_text(), original)
                        if section == "shell":
                            self.assertFalse((home / "git-ran").exists())

    def test_sections_reject_linked_mise_and_rclone_directories(self):
        self.profile("desktop")
        repo = self.make_fixture('''
is_interactive() { return 0 }
add_secret_envs_from_vault() { return 0 }
setup_storagebox_media_mount() { touch "$HOME_DIR/storagebox-ran" }
vault_http_get() { print -r -- '{"data":{"data":{"omen_pass":"fixture"}}}' }
VAULT_TOKEN=fixture
''')
        template = repo / "prv/.config/rclone/rclone.conf.template"
        template.parent.mkdir(parents=True)
        template.write_text("pass = {{nas_pass}}\n")
        mise_config = repo / ".config/mise/config.toml"
        mise_config.parent.mkdir(parents=True)
        mise_config.write_text("[tools]\n")
        mise = self.home / ".local/bin/mise"
        mise.parent.mkdir(parents=True)
        mise.write_text(f"#!/bin/sh\ntouch '{self.home / 'mise-ran'}'\n")
        mise.chmod(0o755)
        config = self.home / ".config"
        config.mkdir()
        foreign = self.home / "foreign"
        foreign.mkdir()
        sentinel = foreign / "keep"
        sentinel.write_text("preserve\n")
        for section, name in (("tools", "mise"), ("vault", "rclone")):
            with self.subTest(section=section):
                link = config / name
                link.symlink_to(foreign, target_is_directory=True)
                try:
                    result = subprocess.run(["zsh", str(repo / "install"), "--section", section],
                                            env=self.env, cwd=repo, input="y\n", text=True,
                                            capture_output=True, timeout=10)
                    self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
                    self.assertIn("must be a real directory", result.stderr)
                    self.assertEqual(sentinel.read_text(), "preserve\n")
                    self.assertEqual(list(foreign.iterdir()), [sentinel])
                    self.assertFalse((self.home / "storagebox-ran").exists())
                    self.assertFalse((self.home / "mise-ran").exists())
                finally:
                    link.unlink()

    def test_private_section_prepares_flatpak_directory_after_submodule_setup(self):
        self.profile("desktop")
        repo = self.make_fixture('''
configure_stow_apply() { STOW_APPLY=true }
setup_private_submodule() { return 0 }
setup_herdr() { return 0 }
install_with_stow() { stow -n -v "$@" }
''')
        (self.home / ".config/atuin").mkdir(parents=True)
        (self.home / ".var/app").mkdir(parents=True)
        atuin = repo / "prv/.config/atuin/config.toml"
        atuin.parent.mkdir(parents=True)
        atuin.write_text("fixture\n")
        config = repo / "prv/.var/app/com.example.App/config/App/prefs.ini"
        config.parent.mkdir(parents=True)
        config.write_text("managed\n")
        result = subprocess.run(["zsh", str(repo / "install"), "--section", "private"],
                                env=self.env, cwd=repo, stdin=subprocess.DEVNULL,
                                text=True, capture_output=True, timeout=10)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        app_target = self.home / ".var/app/com.example.App"
        self.assertTrue(app_target.is_dir())
        self.assertFalse(app_target.is_symlink())
        self.assertNotIn("LINK: .var/app/com.example.App =>", result.stderr)
        for target in (app_target / "config", app_target / "config/App"):
            self.assertTrue(target.is_dir())
            self.assertFalse(target.is_symlink())
        self.assertNotIn("LINK: .var/app/com.example.App/config =>", result.stderr)
        runtime = app_target / "config/App/runtime.dat"
        runtime.write_text("runtime\n")
        self.assertFalse((config.parent / "runtime.dat").exists())
        shutil.rmtree(app_target)
        foreign = self.home / "foreign"
        foreign.mkdir()
        sentinel = foreign / "keep"
        sentinel.write_text("preserve\n")
        app_target.symlink_to(foreign, target_is_directory=True)
        result = subprocess.run(["zsh", str(repo / "install"), "--section", "private"],
                                env=self.env, cwd=repo, stdin=subprocess.DEVNULL,
                                text=True, capture_output=True, timeout=10)
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(sentinel.read_text(), "preserve\n")
        self.assertEqual(list(foreign.iterdir()), [sentinel])
        app_target.unlink()
        app_target.mkdir()
        (app_target / "config").symlink_to(foreign, target_is_directory=True)
        result = subprocess.run(["zsh", str(repo / "install"), "--section", "private"],
                                env=self.env, cwd=repo, stdin=subprocess.DEVNULL,
                                text=True, capture_output=True, timeout=10)
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(sentinel.read_text(), "preserve\n")
        self.assertEqual(list(foreign.iterdir()), [sentinel])

    def test_private_section_rejects_linked_app_directory_before_submodule_update(self):
        self.profile("desktop")
        repo = self.make_fixture('''
configure_stow_apply() { return 0 }
setup_private_submodule() { touch "$HOME_DIR/submodule-updated" }
''')
        (self.home / ".config").mkdir()
        var = self.home / ".var"
        var.mkdir()
        foreign = self.home / "foreign"
        foreign.mkdir()
        (var / "app").symlink_to(foreign, target_is_directory=True)
        result = subprocess.run(["zsh", str(repo / "install"), "--section", "private"],
                                env=self.env, cwd=repo, stdin=subprocess.DEVNULL,
                                text=True, capture_output=True, timeout=10)
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("must be a real directory", result.stderr)
        self.assertFalse((self.home / "submodule-updated").exists())
        self.assertEqual(list(foreign.iterdir()), [])

    def test_full_install_prepares_nested_flatpak_directories(self):
        repo = self.make_fixture('''
configure_profile() { DOTFILES_PROFILE=desktop }
configure_stow_apply() { STOW_APPLY=true }
require_zsh_login_shell() { return 0 }
setup_private_submodule() { return 0 }
migrate_retired_managed_links() { return 0 }
stow_base_dotfiles() { return 0 }
add_secret_envs_from_vault() { return 0 }
setup_rclone() { return 0 }
setup_storagebox_media_mount() { return 0 }
setup_flatpak() { return 0 }
install_with_stow() { stow -n -v "$@" }
setup_herdr() { return 0 }
setup_desktop_assets() { return 0 }
configure_git_conflict_style() { return 0 }
setup_mise_desktop_tools() { print -r -- mise >> "$HOME_DIR/order" }
supports_neovim_config() { return 0 }
setup_neovim() { print -r -- neovim >> "$HOME_DIR/order" }
setup_ai() { return 0 }
setup_editor() { return 0 }
setup_terminal_emulator() { return 0 }
setup_kde_terminal_shortcut() { return 0 }
setup_user_systemd_units() { return 0 }
''')
        atuin = repo / "prv/.config/atuin/config.toml"
        atuin.parent.mkdir(parents=True)
        atuin.write_text("fixture\n")
        for name in ("atuin/themes/theme.toml", "foot/foot.ini", "systemd/user/example.service"):
            source = repo / "prv/.config" / name
            source.parent.mkdir(parents=True, exist_ok=True)
            source.write_text("fixture\n")
        config = repo / "prv/.var/app/com.example.App/config/App/prefs.ini"
        config.parent.mkdir(parents=True)
        config.write_text("managed\n")
        result = subprocess.run(["zsh", str(repo / "install")], env=self.env,
                                cwd=repo, stdin=subprocess.DEVNULL, text=True, capture_output=True, timeout=10)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual((self.home / "order").read_text().splitlines(), ["mise", "neovim"])
        app_target = self.home / ".var/app/com.example.App"
        for target in (app_target, app_target / "config", app_target / "config/App"):
            self.assertTrue(target.is_dir())
            self.assertFalse(target.is_symlink())
        self.assertNotIn("LINK: .var/app/com.example.App/config =>", result.stderr)
        for name in ("atuin/themes", "foot", "systemd/user"):
            target = self.home / ".config" / name
            self.assertTrue(target.is_dir(), name)
            self.assertFalse(target.is_symlink(), name)
            self.assertNotIn(f"LINK: .config/{name} =>", result.stderr)

    def test_vault_section_stops_after_rclone_failure(self):
        self.profile("desktop")
        repo = self.make_fixture('''
is_interactive() { return 0 }
add_secret_envs_from_vault() { return 0 }
setup_rclone() { return 42 }
setup_storagebox_media_mount() { touch "$HOME_DIR/storagebox-ran" }
''')
        template = repo / "prv/.config/rclone/rclone.conf.template"
        template.parent.mkdir(parents=True)
        template.write_text("pass = {{nas_pass}}\n")
        result = subprocess.run(["zsh", str(repo / "install"), "--section", "vault"],
                                env=self.env, cwd=repo, stdin=subprocess.DEVNULL,
                                text=True, capture_output=True, timeout=10)
        self.assertEqual(result.returncode, 42, result.stdout + result.stderr)
        self.assertFalse((self.home / "storagebox-ran").exists())

    def test_desktop_section_rejects_linked_config_before_kde_write(self):
        self.profile("desktop")
        repo = self.make_fixture('''
setup_terminal_emulator() { return 0 }
setup_user_systemd_units() { return 0 }
has() { [[ "$1" == kwriteconfig6 || "$1" == foot ]] }
kwriteconfig6() { touch "$CONFIG_DIR/kde-write" }
''')
        foreign = self.home / "foreign"
        foreign.mkdir()
        (self.home / ".config").symlink_to(foreign, target_is_directory=True)
        result = subprocess.run(["zsh", str(repo / "install"), "--section", "desktop"],
                                env=self.env, cwd=repo, stdin=subprocess.DEVNULL,
                                text=True, capture_output=True, timeout=10)
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("must be a real directory", result.stderr)
        self.assertEqual(list(foreign.iterdir()), [])

    def test_desktop_offers_local_agent_history(self):
        self.profile("desktop")
        repo = self.make_fixture('''
setup_terminal_emulator() { return 0 }
setup_kde_terminal_shortcut() { return 0 }
has() { [[ "$1" == systemctl ]] }
systemctl() {
  print -r -- "$*" >> "$HOME/calls"
  if [[ "$2" == is-enabled ]]; then
    [[ "$UNIT_STATE" != error ]] || return 1
    print -r -- "$UNIT_STATE"
    [[ "$UNIT_STATE" == enabled ]]
  fi
}
''')
        units = self.home / ".config/systemd/user"
        units.mkdir(parents=True)
        for name in ("docker-prune.service", "docker-prune.timer", "rclone-nas.service",
                     "rclone-sleep-handler.service", "atuin-ai.service"):
            (units / name).touch()
        for name in ("bin/atuin-ai", ".zinit/plugins/atuinsh---atuin/atuin", ".config/atuin-ai/config.toml"):
            path = self.home / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.touch(mode=0o755)
        calls = self.home / "calls"
        for state, answer, action in (
            ("linked", b"\n", "enable --now"), ("disabled", b"y\n", "enable --now"),
            ("linked", b"n\n", None), ("enabled", b"\x04", None),
            ("linked", None, None), ("error", b"y\n", None), ("linked", b"y\n", "enable"),
        ):
            with self.subTest(state=state, answer=answer):
                if action == "enable":
                    (self.home / ".zinit/plugins/atuinsh---atuin/atuin").unlink()
                calls.write_text("")
                master, slave = pty.openpty()
                try:
                    if answer is not None:
                        os.write(master, answer)
                    result = subprocess.run(
                        ["zsh", str(repo / "install"), "--section", "desktop"], cwd=repo,
                        env={**self.env, "UNIT_STATE": state},
                        stdin=slave if answer is not None else subprocess.DEVNULL,
                        text=True, capture_output=True, timeout=10)
                finally:
                    os.close(master)
                    os.close(slave)
                if state == "error":
                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn("Cannot check atuin-ai.service", result.stderr)
                else:
                    self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                prompt = ("Enable local Codex conversation search and resume at login "
                          "and start it now if Atuin is installed? [Y/n]")
                self.assertEqual(prompt in result.stderr,
                                 answer is not None and state in ("linked", "disabled"))
                actions = [line for line in calls.read_text().splitlines() if " enable " in line]
                self.assertEqual(actions, [f"--user {action} atuin-ai.service"] if action else [])
                if action == "enable":
                    self.assertIn("systemctl --user start atuin-ai.service", result.stdout)

    def test_desktop_section_requires_private_units_before_changes(self):
        self.profile("desktop")
        repo = self.make_fixture('''
setup_terminal_emulator() { touch "$HOME_DIR/terminal-ran" }
setup_kde_terminal_shortcut() { touch "$HOME_DIR/kde-ran" }
setup_user_systemd_units() { touch "$HOME_DIR/units-ran" }
''')
        (self.home / ".config").mkdir()
        result = subprocess.run(["zsh", str(repo / "install"), "--section", "desktop"],
                                env=self.env, cwd=repo, text=True, capture_output=True, timeout=10)
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("private", result.stderr)
        for name in ("terminal-ran", "kde-ran", "units-ran"):
            self.assertFalse((self.home / name).exists())

        unit_dir = self.home / ".config/systemd/user"
        unit_dir.mkdir(parents=True)
        for name in ("docker-prune.service", "docker-prune.timer", "rclone-nas.service",
                     "rclone-sleep-handler.service"):
            (unit_dir / name).write_text("fixture\n")
        result = subprocess.run(["zsh", str(repo / "install"), "--section", "desktop"],
                                env=self.env, cwd=repo, text=True, capture_output=True, timeout=10)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertTrue((self.home / "units-ran").exists())

    def test_private_section_reports_each_missing_ssh_public_key_once(self):
        self.profile("desktop")
        repo = self.make_fixture('''
setup_private_submodule() { return 0 }
prepare_private_flatpak_targets() { return 0 }
install_with_stow() { return 0 }
setup_herdr() { return 0 }
''')
        (self.home / ".config").mkdir()
        (self.home / ".var/app").mkdir(parents=True)
        config = repo / "prv/.ssh/config.d/home"
        config.parent.mkdir(parents=True)
        config.write_text("Host a b\n  IdentityFile ~/.ssh/cluster.pub\n"
                          "Host c\n  IdentityFile ~/.ssh/cluster.pub\n"
                          "Host d\n  IdentityFile ~/.ssh/storage.pub\n"
                          "Host e\n  IdentityFile ~/.ssh/id_local\n")
        for missing in (("cluster", "storage"), ("storage",), ()):
            result = subprocess.run(["zsh", str(repo / "install"), "--section", "private"],
                                    env={**self.env, "DOTFILES_STOW_CONFIRM_APPLY": "1"},
                                    cwd=repo, text=True, capture_output=True, timeout=10)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertEqual(result.stderr.count("Bitwarden"), len(missing))
            self.assertNotIn("id_local", result.stderr)
            if missing:
                self.assertIn("Public key", result.stderr)
                for name in missing:
                    key = self.home / ".ssh" / f"{name}.pub"
                    self.assertEqual(result.stderr.count(str(key)), 1)
                    self.assertFalse(key.exists())
                key = self.home / ".ssh" / f"{missing[0]}.pub"
                key.parent.mkdir(exist_ok=True)
                key.touch()

    def test_private_section_keeps_desktop_runtime_directories_local(self):
        self.profile("desktop")
        repo = self.make_fixture('''
setup_private_submodule() { return 0 }
prepare_private_flatpak_targets() { return 0 }
setup_herdr() { return 0 }
has() { return 1 }
''')
        (self.home / ".config").mkdir()
        (self.home / ".var/app").mkdir(parents=True)
        relative_files = ("atuin/config.toml", "atuin/themes/catppuccin-latte-blue.toml",
                          "foot/foot.ini", "foot/catppuccin-latte.ini",
                          "systemd/user/docker-prune.timer", "systemd/user/docker-prune.service",
                          "systemd/user/rclone-nas.service", "systemd/user/rclone-sleep-handler.service")
        plugin = "mise/plugins/synergy/bin/install"
        for name in (*relative_files, plugin):
            source = repo / "prv/.config" / name
            source.parent.mkdir(parents=True, exist_ok=True)
            source.write_text("fixture\n")
        config = repo / ".config/mise"
        config.mkdir(parents=True)
        (config / "config.toml").write_text("[tools]\n")
        mise = self.home / ".local/bin/mise"
        mise.parent.mkdir(parents=True)
        mise.write_text('#!/bin/sh\n[ "$1" = install ]\n')
        mise.chmod(0o755)
        env = {**self.env, "DOTFILES_STOW_CONFIRM_APPLY": "1"}

        def run_section(section):
            result = subprocess.run(["zsh", str(repo / "install"), "--section", section],
                                    env=env, cwd=repo, text=True, capture_output=True, timeout=10)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

        run_section("private")
        run_section("tools")
        for directory in ("atuin", "atuin/themes", "foot", "mise", "systemd", "systemd/user"):
            target = self.home / ".config" / directory
            self.assertTrue(target.is_dir(), directory)
            self.assertFalse(target.is_symlink(), directory)
        for name in relative_files:
            target = self.home / ".config" / name
            self.assertTrue(target.is_symlink(), name)
            self.assertEqual(target.resolve(), repo / "prv/.config" / name)
        for name in ("atuin/themes/runtime.theme", "foot/runtime.ini", "systemd/user/docker.service"):
            target = self.home / ".config" / name
            target.write_text("runtime\n")
            self.assertFalse((repo / "prv/.config" / name).exists())
        run_section("private")
        run_section("tools")
        self.assertEqual((self.home / ".config" / plugin).resolve(strict=True), repo / "prv/.config" / plugin)
        for name in ("config.toml", "config.local.toml"):
            target = self.home / ".config/mise" / name
            self.assertTrue(target.is_symlink(), name)
            self.assertEqual(target.resolve(strict=True), config / name)

    def test_private_section_rejects_directory_link_created_during_preparation(self):
        self.profile("desktop")
        repo = self.make_fixture('''
setup_private_submodule() { return 0 }
prepare_private_flatpak_targets() {
  ln -s "$(realpath --relative-to="$CONFIG_DIR" "$BASE_DIR/prv/.config/foot")" "$CONFIG_DIR/foot"
}
setup_herdr() { return 0 }
''')
        (self.home / ".config").mkdir()
        (self.home / ".var/app").mkdir(parents=True)
        source = repo / "prv/.config/foot/foot.ini"
        source.parent.mkdir(parents=True)
        source.write_text("fixture\n")
        result = subprocess.run(["zsh", str(repo / "install"), "--section", "private"],
                                env={**self.env, "DOTFILES_STOW_CONFIRM_APPLY": "1"},
                                cwd=repo, text=True, capture_output=True, timeout=10)
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertTrue((self.home / ".config/foot").is_symlink())
        self.assertFalse((source.parent / "runtime.ini").exists())

    def test_private_section_rejects_directory_link_created_during_mkdir(self):
        self.profile("desktop")
        repo = self.make_fixture('''
setup_private_submodule() { return 0 }
prepare_private_flatpak_targets() { return 0 }
setup_herdr() { return 0 }
mkdir() {
  if [[ "$1" == -p && "$2" == "$CONFIG_DIR/foot" ]]; then
    ln -s "$(realpath --relative-to="$CONFIG_DIR" "$BASE_DIR/prv/.config/foot")" "$CONFIG_DIR/foot"
  fi
  command mkdir "$@"
}
''')
        (self.home / ".config").mkdir()
        (self.home / ".var/app").mkdir(parents=True)
        source = repo / "prv/.config/foot/foot.ini"
        source.parent.mkdir(parents=True)
        source.write_text("fixture\n")
        result = subprocess.run(["zsh", str(repo / "install"), "--section", "private"],
                                env={**self.env, "DOTFILES_STOW_CONFIRM_APPLY": "1"},
                                cwd=repo, text=True, capture_output=True, timeout=10)
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertTrue((self.home / ".config/foot").is_symlink())
        self.assertFalse((source.parent / "runtime.ini").exists())

    def test_make_targets_route_to_installer_even_when_a_target_file_exists(self):
        repo = self.make_fixture("")
        shutil.copy(ROOT / "Makefile", repo / "Makefile")
        (repo / "install-vault").touch()
        for target, message in (("install-vault", "no saved profile"),
                                ("install-desktop-assets", "no saved profile"),
                                ("install-appimage-sources", "no saved profile"),
                                ("install-unknown", "unknown section"),
                                ("install-bad'$(touch pwn)", "unknown section")):
            with self.subTest(target=target):
                result = subprocess.run(["make", "-s", "-C", str(repo), target],
                                        env=self.env, cwd=repo, stdin=subprocess.DEVNULL,
                                        text=True, capture_output=True, timeout=10)
                self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertIn(message, result.stderr)
                self.assertFalse((repo / "pwn").exists())

    def test_private_section_creates_real_atuin_directory(self):
        self.profile("desktop")
        repo = self.make_fixture('''
setup_private_submodule() { return 0 }
prepare_private_flatpak_targets() { return 0 }
setup_herdr() { return 0 }
''')
        (self.home / ".var/app").mkdir(parents=True)
        atuin_dir = self.home / ".config/atuin"
        atuin_dir.parent.mkdir(parents=True)
        source = repo / "prv/.config/atuin/config.toml"
        source.parent.mkdir(parents=True)
        source.write_text("fixture\n")
        env = {**self.env, "DOTFILES_STOW_CONFIRM_APPLY": "1"}
        foreign = self.home / "foreign"
        foreign.mkdir()
        atuin_dir.symlink_to(foreign, target_is_directory=True)
        conflict = subprocess.run(["zsh", str(repo / "install"), "--section", "private"],
                                  env=env, cwd=repo, text=True, capture_output=True, timeout=10)
        self.assertNotEqual(conflict.returncode, 0, conflict.stdout + conflict.stderr)
        self.assertEqual(list(foreign.iterdir()), [])
        atuin_dir.unlink()
        result = subprocess.run(["zsh", str(repo / "install"), "--section", "private"],
                                env=env, cwd=repo, text=True, capture_output=True, timeout=10)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertTrue(atuin_dir.is_dir())
        self.assertFalse(atuin_dir.is_symlink())
        self.assertEqual((atuin_dir / "config.toml").resolve(), source)
        (atuin_dir / "history.db").write_text("runtime\n")
        self.assertFalse((source.parent / "history.db").exists())

    def test_private_section_stows_atuin_without_replacing_local_config(self):
        self.profile("desktop")
        repo = self.make_fixture('''
setup_private_submodule() { return 0 }
prepare_private_flatpak_targets() { return 0 }
setup_herdr() { return 0 }
''')
        (self.home / ".var/app").mkdir(parents=True)
        target = self.home / ".config/atuin/config.toml"
        target.parent.mkdir(parents=True)
        target.write_text("local\n")
        source = repo / "prv/.config/atuin/config.toml"
        source.parent.mkdir(parents=True)
        source.write_text("managed\n")
        env = {**self.env, "DOTFILES_STOW_CONFIRM_APPLY": "1"}

        def run_private():
            return subprocess.run(["zsh", str(repo / "install"), "--section", "private"],
                                  env=env, cwd=repo, text=True, capture_output=True, timeout=10)

        conflict = run_private()
        self.assertNotEqual(conflict.returncode, 0, conflict.stdout + conflict.stderr)
        self.assertEqual(target.read_text(), "local\n")
        target.unlink()
        for _ in range(2):
            result = run_private()
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertTrue(target.is_symlink())
            self.assertEqual(target.resolve(), source)

    def test_ai_section_antigravity_installs_local_rules_and_shared_skills(self):
        self.profile("desktop")
        repo = self.make_fixture('''
setup_codex() { return 0 }
setup_opencode() { return 0 }
resolve_optional_tool_with_mise_shims() { REPLY=''; }
mkdir() {
  if [[ "${TEST_ANTIGRAVITY_RACE:-}" == mkdir && "${@[-1]:t}" == .gemini ]]; then
    command ln -sT -- "$HOME_DIR/foreign" "$HOME_DIR/.gemini"
  fi
  command mkdir "$@"
}
stow() {
  if [[ "${TEST_ANTIGRAVITY_RACE:-}" == stow && "$*" == *" skills" ]]; then
    command mv -T -- "$HOME_DIR/.gemini" "$HOME_DIR/original"
    command ln -sT -- "$HOME_DIR/foreign" "$HOME_DIR/.gemini"
  fi
  command stow "$@"
}
mv() {
  if [[ "${TEST_ANTIGRAVITY_RACE:-}" == rules && "${@[-2]:t}" == GEMINI.md ]]; then
    command rm -- "$HOME_DIR/.gemini/GEMINI.md"
    printf 'new local rules\n' > "$HOME_DIR/.gemini/GEMINI.md"
  fi
  command mv "$@"
}
''')
        for name in ("commands", "skills"):
            (self.home / ".agents" / name).mkdir(parents=True)
        skill = self.home / ".agents/skills/example/SKILL.md"
        skill.parent.mkdir(parents=True)
        skill.write_text("skill\n")
        seed_rules = repo / ".gemini/GEMINI.md"
        seed_rules.parent.mkdir()
        import_rule = "@[Shared agent instructions](~/.codex/AGENTS.md)\n"
        shutil.copyfile(ROOT / ".gemini/GEMINI.md", seed_rules)
        env = {**self.env, "DOTFILES_STOW_CONFIRM_APPLY": "1"}

        def run_ai(extra_env=None):
            run_env = {**env, **(extra_env or {})}
            return subprocess.run(["zsh", str(repo / "install"), "--section", "ai"],
                                  env=run_env, cwd=repo, text=True, capture_output=True, timeout=10)

        foreign = self.home / "foreign"
        foreign.mkdir()
        sentinel = foreign / "keep"
        sentinel.write_text("preserve\n")
        gemini_dir = self.home / ".gemini"

        # Symlinked ~/.gemini, ~/.gemini/antigravity-cli, or skills must be rejected.
        for linked_path in (gemini_dir, gemini_dir / "antigravity-cli", gemini_dir / "antigravity-cli/skills"):
            with self.subTest(linked_path=linked_path.relative_to(self.home)):
                linked_path.parent.mkdir(parents=True, exist_ok=True)
                linked_path.symlink_to(foreign, target_is_directory=True)
                linked = run_ai()
                self.assertNotEqual(linked.returncode, 0, linked.stdout + linked.stderr)
                self.assertIn("must be a real directory", linked.stderr)
                self.assertEqual(list(foreign.iterdir()), [sentinel])
                if gemini_dir.is_symlink():
                    gemini_dir.unlink()
                else:
                    shutil.rmtree(gemini_dir)

        rules = gemini_dir / "GEMINI.md"
        skills = gemini_dir / "antigravity-cli/skills"
        for existing_managed_link in (False, True):
            if existing_managed_link:
                rules.unlink()
                rules.symlink_to(os.path.relpath(seed_rules, gemini_dir))
            result = run_ai()
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertFalse(rules.is_symlink())
            self.assertEqual(rules.read_text(), import_rule)
            self.assertEqual((skills / "example/SKILL.md").resolve(strict=True), skill)

        rules.write_text(import_rule + "Personal rules.\n")
        rerun = run_ai()
        self.assertEqual(rerun.returncode, 0, rerun.stdout + rerun.stderr)
        self.assertEqual(rules.read_text(), import_rule + "Personal rules.\n")
        self.assertEqual(seed_rules.read_text(), import_rule)

        rules.write_text("Personal rules.\n")
        conflict = run_ai()
        self.assertNotEqual(conflict.returncode, 0, conflict.stdout + conflict.stderr)
        self.assertIn(import_rule.strip(), conflict.stderr)
        self.assertEqual(rules.read_text(), "Personal rules.\n")

        rules.unlink()
        rules.symlink_to(sentinel)
        conflict = run_ai()
        self.assertNotEqual(conflict.returncode, 0, conflict.stdout + conflict.stderr)
        self.assertEqual(rules.resolve(strict=True), sentinel)
        self.assertEqual(sentinel.read_text(), "preserve\n")

        rules.unlink()
        dangling_link = os.path.relpath(seed_rules, gemini_dir) + "/../GEMINI.md"
        rules.symlink_to(dangling_link)
        conflict = run_ai()
        self.assertNotEqual(conflict.returncode, 0, conflict.stdout + conflict.stderr)
        self.assertEqual(os.readlink(rules), dangling_link)

        rules.unlink()
        rules.symlink_to(seed_rules)
        conflict = run_ai({"TEST_ANTIGRAVITY_RACE": "rules"})
        self.assertNotEqual(conflict.returncode, 0, conflict.stdout + conflict.stderr)
        self.assertEqual(rules.read_text(), "new local rules\n")
        self.assertFalse(rules.is_symlink())

        shutil.rmtree(gemini_dir)
        race = run_ai({"TEST_ANTIGRAVITY_RACE": "mkdir"})
        self.assertNotEqual(race.returncode, 0, race.stdout + race.stderr)
        self.assertIn("must be a real directory", race.stderr)
        self.assertEqual(list(foreign.iterdir()), [sentinel])

        gemini_dir.unlink()
        (foreign / "antigravity-cli/skills").mkdir(parents=True)
        race = run_ai({"TEST_ANTIGRAVITY_RACE": "stow"})
        self.assertNotEqual(race.returncode, 0, race.stdout + race.stderr)
        self.assertTrue(gemini_dir.is_symlink(), race.stdout + race.stderr)
        self.assertFalse((foreign / "GEMINI.md").exists())
        self.assertEqual(list((foreign / "antigravity-cli/skills").iterdir()), [])


if __name__ == "__main__":
    unittest.main()
