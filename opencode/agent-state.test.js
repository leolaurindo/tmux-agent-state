import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { test } from "node:test";
import { createRoot, createSignal } from "solid-js";
import plugin from "./tui.js";

test("V2 pane state, permissions, subagents, tabs, aggregation and cleanup", () => {
  const socket = `opencode-state-test-${process.pid}`;
  const tmux = (...args) => {
    const result = spawnSync("tmux", ["-L", socket, ...args], { encoding: "utf8" });
    assert.equal(result.status, 0, result.stderr);
    return result.stdout.trim();
  };
  const previous = { TMUX: process.env.TMUX, TMUX_PANE: process.env.TMUX_PANE };
  let cleanup;
  let dispose;
  try {
    tmux("new-session", "-d", "-s", "test");
    const pane = tmux("display-message", "-p", "-t", "test", "#{pane_id}");
    process.env.TMUX = tmux("display-message", "-p", "-t", "test", "#{socket_path}") + ",0,0";
    process.env.TMUX_PANE = pane;
    const option = (name) => tmux("display-message", "-p", "-t", pane, `#{${name}}`);
    let update;
    createRoot((stop) => {
      dispose = stop;
      const [state, setState] = createSignal({ route: "root", running: [], permissions: [], forms: [] });
      update = (change) => setState((current) => ({ ...current, ...change }));
      cleanup = plugin.setup({
        ui: {
          router: { current: () => state().route ? { type: "session", sessionID: state().route } : { type: "home" } },
          slot: ({ render }) => { render(); return () => {}; },
        },
        data: { session: {
          root: (id) => id,
          family: (id) => id === "root" ? ["root", "child"] : [id],
          status: (id) => state().running.includes(id) ? "running" : "idle",
          permission: { list: (id) => state().permissions.filter((session) => session === id) },
          form: { list: (id) => state().forms.filter((session) => session === id) },
        } },
      });
    });
    assert.equal(option("@agent_pane"), "1");
    assert.equal(option("@agent_running"), "");
    update({ running: ["root"] });
    assert.equal(option("@agent_running"), "1");
    update({ permissions: ["root"] });
    assert.equal(option("@agent_running"), "");
    update({ permissions: [], running: ["child"] });
    assert.equal(option("@agent_running"), "1");
    update({ forms: ["child"] });
    assert.equal(option("@agent_running"), "");
    update({ forms: [], route: "other" });
    assert.equal(option("@agent_running"), "");
    update({ route: "root" });
    assert.equal(option("@agent_running"), "1");
    update({ route: undefined });
    assert.equal(option("@agent_running"), "");
    const other = tmux("split-window", "-d", "-P", "-F", "#{pane_id}", "-t", pane);
    tmux("set-option", "-p", "-t", other, "@agent_pane", "1");
    update({ route: "root" });
    assert.equal(option("@agent_running_pane"), "1");
    assert.equal(option("@agent_running"), "");
    cleanup();
    cleanup = undefined;
    assert.equal(option("@agent_pane"), "");
    assert.equal(option("@agent_window"), "1");
  } finally {
    cleanup?.();
    dispose?.();
    spawnSync("tmux", ["-L", socket, "kill-server"]);
    for (const [key, value] of Object.entries(previous)) {
      if (value === undefined) delete process.env[key];
      else process.env[key] = value;
    }
  }
});

test("outside tmux, setup does not touch the UI", () => {
  const previous = process.env.TMUX;
  delete process.env.TMUX;
  assert.equal(plugin.setup({}), undefined);
  if (previous !== undefined) process.env.TMUX = previous;
});
