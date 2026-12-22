"""Apply portable Sheprd preferences from the installer, inside the local settings directory."""

import fcntl
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import tomllib


TARGET = Path("config-gpui.local.toml")
SHARED = (
    "theme", "agent_skill.install", "palette.project_roots", "status_bar.usage",
    "terminal.family", "sidebar.family", "tabs.family", "ui.family",
)


def shared_settings(data):
    for key in SHARED:
        section, _, name = key.rpartition(".")
        table = data.get(section, {}) if section else data
        if name in table:
            yield key, table[name]


def sync(mode, source):
    desired = dict(shared_settings(tomllib.loads(source.read_text())))
    try:
        with open(TARGET, "rb", opener=no_follow) as current:
            original = current.read()
    except FileNotFoundError:
        original = None
    local = dict(shared_settings(tomllib.loads((original or b"").decode())))
    changes = {k: v for k, v in desired.items() if local.get(k) != v}
    if not changes:
        return
    if original is not None and mode == "bootstrap":
        print("Sheprd settings differ:", ", ".join(changes))
        print("Run make install-sheprd to apply the shared settings.")
        return

    # Sheprd follows symlinks. Let it merge and validate in a private directory on the same filesystem.
    with tempfile.TemporaryDirectory(dir=".") as tmp:
        config = Path(tmp).absolute()
        staged = config / "sheprd" / TARGET
        staged.parent.mkdir()
        if original is not None:
            staged.write_bytes(original)
        for key, value in changes.items():
            # The shared values are strings and arrays of strings, also valid TOML when JSON-quoted.
            result = subprocess.run(
                ["sheprd", "config", "set", key, json.dumps(value, ensure_ascii=False)],
                env=dict(os.environ, XDG_CONFIG_HOME=str(config)), stdout=subprocess.DEVNULL,
            )
            if result.returncode:
                sys.exit(result.returncode)
        staged.chmod(0o600)
        if original is None:
            os.link(staged, TARGET)
        else:
            # Use the same lock as Sheprd while checking for GUI edits and publishing the result.
            with open("config-gpui.lock", "a", opener=no_follow) as lock:
                fcntl.flock(lock, fcntl.LOCK_EX)
                with open(TARGET, "rb", opener=no_follow) as current:
                    if current.read() != original:
                        sys.exit("Sheprd settings changed during sync. Retry make install-sheprd.")
                os.replace(staged, TARGET)
        print("Applied Sheprd settings:", ", ".join(changes))


def no_follow(path, flags):
    return os.open(path, flags | os.O_NOFOLLOW)


if __name__ == "__main__":
    try:
        sync(sys.argv[1], Path(sys.argv[2]))
    except (OSError, tomllib.TOMLDecodeError) as error:
        sys.exit(f"Cannot configure Sheprd: {error}")
