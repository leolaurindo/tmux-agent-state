"""Runs the hook on an isolated tmux server and the installer in a temporary home."""

import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
import uuid

HERE = Path(__file__).resolve().parent


class HookTest(unittest.TestCase):
    def setUp(self):
        self.socket = "claude-state-test-" + uuid.uuid4().hex
        self.addCleanup(subprocess.run, ["tmux", "-L", self.socket, "kill-server"], capture_output=True)
        self.tmux("-f", "/dev/null", "new-session", "-d", "cat")
        self.first = self.tmux("display-message", "-p", "#{pane_id}")
        self.second = self.tmux("split-window", "-d", "-P", "-F", "#{pane_id}", "cat")
        self.server = self.tmux("display-message", "-p", "#{socket_path},#{pid},0")

    def tmux(self, *args):
        return subprocess.check_output(["tmux", "-L", self.socket, *args], text=True).strip()

    def hook(self, pane, state):
        env = dict(os.environ, TMUX=self.server, TMUX_PANE=pane)
        result = subprocess.run(["bash", str(HERE / "agent-state.sh"), state], env=env, capture_output=True, check=True)
        self.assertEqual(result.stdout + result.stderr, b"")

    def window(self):
        return self.tmux("display-message", "-p", "-t", self.first, "#{@agent_window},#{@agent_running}")

    def test_window_state(self):
        for pane, state, expected in (
            (self.first, "idle", "1,"),
            (self.first, "running", "1,1"),
            (self.second, "idle", "1,"),
            (self.second, "running", "1,1"),
            (self.first, "idle", "1,"),
            (self.first, "clear", "1,1"),
            (self.second, "clear", ","),
        ):
            self.hook(pane, state)
            self.assertEqual(self.window(), expected, (pane, state))

    def test_outside_tmux(self):
        env = {k: v for k, v in os.environ.items() if k not in ("TMUX", "TMUX_PANE")}
        subprocess.run(["bash", str(HERE / "agent-state.sh"), "idle"], env=env, check=True)


class InstallTest(unittest.TestCase):
    def test_install_preserves_config_and_uninstalls(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        home = Path(directory.name)
        env = {k: v for k, v in os.environ.items() if k not in ("TMUX", "CLAUDE_CONFIG_DIR")}
        env["HOME"] = str(home)

        def install(*args):
            subprocess.run(["python3", str(HERE / "install.py"), *args], env=env, check=True, capture_output=True)

        settings = home / ".claude/settings.json"
        settings.parent.mkdir()
        original = {"model": "opus", "hooks": {"Stop": [{"hooks": [{"type": "command", "command": "mine"}]}]}}
        settings.write_text(json.dumps(original))
        install()
        first = settings.read_text()
        self.assertEqual(json.loads(first)["hooks"]["Stop"][0], original["hooks"]["Stop"][0])
        self.assertEqual(len(json.loads(first)["hooks"]["Stop"]), 2)
        install()
        self.assertEqual(settings.read_text(), first)
        self.assertEqual((home / ".tmux.conf").read_text().count("source-file"), 1)
        install("--uninstall")
        self.assertEqual(json.loads(settings.read_text()), original)


if __name__ == "__main__":
    unittest.main()
