"""Check the Go toolchain policy for Neovim tools."""

from pathlib import Path
import tomllib
import unittest


ROOT = Path(__file__).resolve().parents[1]

GO_TOOLS = (
    "go:golang.org/x/tools/gopls",
    "go:golang.org/x/tools/cmd/goimports",
)


class NeovimToolDeclarationsTest(unittest.TestCase):
    def test_go_tools_use_local_toolchain(self):
        config = tomllib.loads((ROOT / ".config/mise/config.toml").read_text())
        tools = config["tools"]
        for name in GO_TOOLS:
            self.assertEqual(tools[name].get("install_env", {}).get("GOTOOLCHAIN"), "local", name)


if __name__ == "__main__":
    unittest.main()
