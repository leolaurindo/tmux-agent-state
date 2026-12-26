#!/usr/bin/env python3
"""Install (or --uninstall) the Claude Code hooks without replacing other config."""

import json
import os
from pathlib import Path
import subprocess
import sys

MARKER = "tmux-agent-state/claude/agent-state.sh"

uninstall = sys.argv[1:] == ["--uninstall"]
if sys.argv[1:] and not uninstall:
    raise SystemExit("usage: install.py [--uninstall]")

repo = Path(__file__).resolve().parent.parent
home = Path.home()
settings_file = Path(os.environ.get("CLAUDE_CONFIG_DIR", home / ".claude")) / "settings.json"
original = settings_file.read_text() if settings_file.exists() else ""
settings = json.loads(original or "{}")

if not uninstall:
    runtime = home / ".config/tmux-agent-state"
    runtime.parent.mkdir(parents=True, exist_ok=True)
    if not runtime.exists():
        runtime.symlink_to(repo)
    if runtime.resolve() != repo:
        raise SystemExit(f"{runtime} must point to {repo}; refusing to replace it")

# Drop our own hooks first, so reinstalling never duplicates them.
hooks = settings.setdefault("hooks", {})
for event, groups in list(hooks.items()):
    kept = []
    for group in groups:
        others = [hook for hook in group["hooks"] if MARKER not in hook.get("command", "")]
        if others == group["hooks"]:
            kept.append(group)
        elif others:
            kept.append({**group, "hooks": others})
    if kept or not groups:
        hooks[event] = kept
    else:
        del hooks[event]
if not uninstall:
    for event, groups in json.loads((repo / "claude/hooks.json").read_text()).items():
        hooks.setdefault(event, []).extend(groups)
if not hooks:
    del settings["hooks"]

if settings != json.loads(original or "{}"):
    settings_file.parent.mkdir(parents=True, exist_ok=True)
    settings_file.write_text(json.dumps(settings, indent=2, ensure_ascii=False) + "\n")

if uninstall:
    print("Removed the hooks from", settings_file)
    sys.exit()

tmux_config = home / ".tmux.conf"
text = tmux_config.read_text() if tmux_config.exists() else ""
source = "source-file ~/.config/tmux-agent-state/tmux/agent-state.conf"
if not any(line.startswith("source-file") and "tmux-agent-state/tmux/agent-state.conf" in line
           for line in text.splitlines()):
    tmux_config.write_text(text.rstrip() + "\n" + source + "\n")
    if os.environ.get("TMUX"):
        subprocess.run(["tmux", "source-file", str(repo / "tmux/agent-state.conf")], check=True)
print("Installed Claude Code hooks in", settings_file)
