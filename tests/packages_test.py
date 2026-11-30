"""Check APT package selection without running package installation."""

import os
from pathlib import Path
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
CORE_PACKAGES = ["git", "ca-certificates", "zsh"]
ARCHITECTURE = subprocess.check_output(["dpkg", "--print-architecture"], text=True).strip()
FOREIGN_ARCHITECTURE = "i386" if ARCHITECTURE != "i386" else "amd64"
INSTALL_PREFIX = "apt-get install -y --no-install-recommends "


def install_batches(calls):
    return [call.removeprefix(INSTALL_PREFIX).split() for call in calls
            if call.startswith("apt-get install ")]


def native_batch(*packages):
    return [[f"{package}:{ARCHITECTURE}" for package in packages]]


class PackagesTest(unittest.TestCase):
    def run_packages(self, *, editor_candidate="0.11.3-1", editor_installed="(none)", optional_policy="",
                     policy_status=0, install_status=0, package_statuses=(), foreign_packages=()):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            log = base / "packages.log"
            log.touch()
            architectures = {package: FOREIGN_ARCHITECTURE for package in foreign_packages}
            architectures["ca-certificates"] = "all"
            (base / "status").write_text("".join(
                f"Package: {package}\nStatus: {status}\n"
                f"Architecture: {architectures.get(package, ARCHITECTURE)}\n"
                f"Version: {editor_installed if package == 'neovim' else '1'}\n"
                "Maintainer: Test <test@example.com>\nDescription: Test package\n\n"
                for package, status in package_statuses
            ))
            for name, body in {
                "sudo": r'''
printf "%s\n" "$*" >> "$TEST_PACKAGE_LOG"
exit "$TEST_INSTALL_STATUS"
''',
                "apt-cache": r'''
printf "apt-cache %s\n" "$*" >> "$TEST_PACKAGE_LOG"
package=${2%:"$TEST_ARCH"}
if [ "$package" = "neovim" ]; then
    printf "neovim:\n  Installed: %s\n  Candidate: %s\n" "$TEST_EDITOR_INSTALLED" "$TEST_EDITOR_CANDIDATE"
else
    printf "%s" "$TEST_OPTIONAL_POLICY" | awk -v requested="$2" -v package="$package" '
        /^[^[:space:]]+:/ {
            match_package = ($1 == package ":" || $1 == requested ":" ||
                (requested == package && index($1, package ":") == 1))
        }
        match_package { print }
    '
    exit "$TEST_POLICY_STATUS"
fi
''',
            }.items():
                tool = base / name
                tool.write_text("#!/bin/sh\n" + body)
                tool.chmod(0o755)
            result = subprocess.run(
                ["/usr/bin/make", "--no-print-directory", "packages",
                 f"APT_PACKAGES_CORE={' '.join(CORE_PACKAGES)}"], cwd=ROOT,
                env=dict(os.environ, PATH=f"{base}:/usr/bin:/bin", DPKG_ADMINDIR=str(base),
                         TEST_PACKAGE_LOG=str(log), TEST_ARCH=ARCHITECTURE,
                         TEST_EDITOR_CANDIDATE=editor_candidate,
                         TEST_EDITOR_INSTALLED=editor_installed,
                         TEST_OPTIONAL_POLICY=optional_policy, TEST_POLICY_STATUS=str(policy_status),
                         TEST_INSTALL_STATUS=str(install_status)),
                capture_output=True, text=True, timeout=10,
            )
            return result, log.read_text().splitlines()

    def test_installed_packages_do_not_invoke_sudo_even_with_newer_candidates(self):
        packages = [*CORE_PACKAGES, "lazygit", "neovim"]
        result, calls = self.run_packages(
            editor_installed="0.11.3-1",
            editor_candidate="0.11.4-1",
            optional_policy="lazygit:\n  Installed: 1\n  Candidate: 2\n",
            package_statuses=[(package, "hold ok installed") for package in packages],
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(install_batches(calls), [])

    def test_foreign_only_optional_package_does_not_trigger_apt_install(self):
        packages = [*CORE_PACKAGES, "lazygit", "neovim"]
        result, calls = self.run_packages(
            editor_installed="0.11.6-1",
            optional_policy=f"lazygit:{FOREIGN_ARCHITECTURE}:\n  Candidate: 1\n",
            package_statuses=[(package, "install ok installed") for package in packages],
            foreign_packages=["lazygit"],
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("Skipping optional APT package lazygit", result.stdout)
        self.assertEqual(install_batches(calls), [])

    def test_only_missing_packages_are_passed_to_apt(self):
        result, calls = self.run_packages(
            optional_policy="lazygit:\n  Candidate: 2\n"
                            "duf:\n  Candidate: 2\n",
            package_statuses=[
                ("git", "install ok installed"),
                ("zsh", "deinstall ok config-files"),
                ("lazygit", "install ok installed"),
            ],
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(install_batches(calls), native_batch(*CORE_PACKAGES[1:], "duf", "neovim"))

    def test_neovim_patch_boundary_selects_a_supported_editor(self):
        for candidate, expected in (("0.11.2-1", "vim"), ("0.11.3-1", "neovim")):
            with self.subTest(candidate=candidate):
                result, calls = self.run_packages(editor_candidate=candidate)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertEqual(install_batches(calls), native_batch(*CORE_PACKAGES, expected))

    def test_old_installed_neovim_uses_vim_even_with_a_supported_candidate(self):
        result, calls = self.run_packages(
            editor_installed="0.11.2-1",
            editor_candidate="0.11.3-1",
            package_statuses=[("neovim", "install ok installed")],
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(install_batches(calls), native_batch(*CORE_PACKAGES, "vim"))

    def test_neovim_version_comparison_error_stops_editor_installation(self):
        result, calls = self.run_packages(editor_candidate="bad:version")
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(calls[-1], f"apt-cache policy neovim:{ARCHITECTURE}")
        self.assertEqual(install_batches(calls), [])

    def test_interrupted_neovim_and_missing_optional_package_share_one_transaction(self):
        for state in ("unpacked", "half-configured"):
            with self.subTest(state=state):
                result, calls = self.run_packages(
                    editor_installed="0.11.2-1",
                    editor_candidate="0.11.6-1",
                    optional_policy="duf:\n  Candidate: 1\n",
                    package_statuses=[(package, "install ok installed") for package in CORE_PACKAGES]
                    + [("neovim", f"install ok {state}")],
                )
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertEqual(install_batches(calls), native_batch("duf", "neovim"))

    def test_managed_package_requiring_reinstallation_stops_before_apt_install(self):
        for package in ("git", "lazygit", "neovim", "vim"):
            with self.subTest(package=package):
                result, calls = self.run_packages(
                    editor_installed="0.11.2-1",
                    package_statuses=[(package, "install reinstreq installed")],
                )
                self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertIn(f"APT package {package} requires reinstallation", result.stderr)
                self.assertEqual(install_batches(calls), [])

    def test_only_available_optional_packages_join_the_transaction(self):
        duf_policy = "duf:\n  Candidate: 0.8.1-1+b6\n"
        for policy, expected in (
            ("", []),
            ("lazygit:\n  Candidate: (none)\n" + duf_policy, ["duf"]),
            ("lazygit:\n  Candidate: 0.44.1\n" + duf_policy, ["lazygit", "duf"]),
        ):
            with self.subTest(expected=expected):
                result, calls = self.run_packages(optional_policy=policy)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertEqual(install_batches(calls), native_batch(*CORE_PACKAGES, *expected, "neovim"))
                for package in ("lazygit", "duf"):
                    self.assertEqual(f"Skipping optional APT package {package}" in result.stdout,
                                     package not in expected)

    def test_optional_policy_error_prevents_any_installation(self):
        result, calls = self.run_packages(
            optional_policy="duf:\n  Candidate: 0.8.1-1+b6\n", policy_status=100,
        )
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(install_batches(calls), [])

    def test_apt_install_failure_fails_packages_target(self):
        result, calls = self.run_packages(
            optional_policy="duf:\n  Candidate: 0.8.1-1+b6\n", install_status=100,
        )
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(install_batches(calls), native_batch(*CORE_PACKAGES, "duf", "neovim"))


if __name__ == "__main__":
    unittest.main()
