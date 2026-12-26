import { spawnSync } from "node:child_process";
import { createEffect } from "solid-js";

function tmux(...args) {
  return spawnSync("tmux", args, { encoding: "utf8", stdio: ["ignore", "pipe", "ignore"] }).stdout ?? "";
}

function setOption(pane, scope, option, value) {
  tmux("set-option", scope, ...(value === undefined ? ["-u"] : []), "-t", pane, option,
    ...(value === undefined ? [] : [value]));
}

function refreshWindow(pane) {
  const agents = tmux("list-panes", "-t", pane, "-F", "#{?@agent_pane,1,0}#{?@agent_running_pane,1,0}")
    .trim().split("\n").filter((line) => line[0] === "1");
  setOption(pane, "-w", "@agent_window", agents.length ? "1" : undefined);
  setOption(pane, "-w", "@agent_running", agents.length && agents.every((line) => line[1] === "1") ? "1" : undefined);
}

export default {
  id: "tmux-agent-state",
  setup(ctx) {
    const pane = process.env.TMUX && process.env.TMUX_PANE;
    if (!pane) return;

    setOption(pane, "-p", "@agent_pane", "1");
    setOption(pane, "-p", "@agent_running_pane");
    refreshWindow(pane);
    let running = false;

    const stop = ctx.ui.slot({
      append: "app",
      render() {
        createEffect(() => {
          const route = ctx.ui.router.current();
          const sessionID = route.type === "session" ? route.sessionID : undefined;
          const family = sessionID ? ctx.data.session.family(ctx.data.session.root(sessionID)) : [];
          const waiting = family.some((id) => ctx.data.session.permission.list(id)?.length || ctx.data.session.form.list(id)?.length);
          const next = !waiting && family.some((id) => ctx.data.session.status(id) === "running");
          if (next === running) return;
          running = next;
          setOption(pane, "-p", "@agent_running_pane", running ? "1" : undefined);
          refreshWindow(pane);
        });
        return null;
      },
    });

    return () => {
      stop();
      setOption(pane, "-p", "@agent_running_pane");
      setOption(pane, "-p", "@agent_pane");
      refreshWindow(pane);
    };
  },
};
