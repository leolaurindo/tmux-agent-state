#!/usr/bin/env bash
# Claude Code hook: agent-state.sh running|idle|clear
# Must stay silent: Claude adds the output of some hooks to its context.

pane=${TMUX_PANE-}
[ -n "${TMUX-}" ] && [ -n "$pane" ] || exit 0
exec >/dev/null 2>&1

set_option() { # scope option [value]
	if [ -n "${3-}" ]; then
		tmux set-option "$1" -t "$pane" "$2" "$3"
	else
		tmux set-option "$1" -u -t "$pane" "$2"
	fi
}

case "${1-}" in
	running) agent=1 running=1 ;;
	idle) agent=1 running= ;;
	clear) agent= running= ;;
	*) exit 0 ;;
esac
set_option -p @agent_pane "$agent"
set_option -p @agent_running_pane "$running"

# The window is running only while every agent pane in it is running.
states=$(tmux list-panes -t "$pane" -F '#{?@agent_pane,1,0}#{?@agent_running_pane,1,0}') || exit 0
window= window_running=
# Each line is <agent><running>.
grep -q '^1' <<<"$states" && window=1
[ -n "$window" ] && ! grep -q '^10' <<<"$states" && window_running=1
set_option -w @agent_window "$window"
set_option -w @agent_running "$window_running"
exit 0
