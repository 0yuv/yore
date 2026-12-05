#!/usr/bin/env bash
# omni-menu: wofi menu for the omniscient agent.
# Actions: status, log tail, open TUI, ask, toggle mic.
#
# Paths use $HOME so the script works for any user. The binaries referenced
# (omni, say, ai-mic) are expected on ~/bin.

set -u
export PATH="$HOME/.nix-profile/bin:/run/current-system/sw/bin:/usr/bin:/bin"

choice="$(printf '%s\n' "status" "recent events" "open log viewer" "ask omni" "mic toggle" | wofi --dmenu -p "omni")"

case "$choice" in
  status) foot -e bash -c "$HOME/bin/omni status; read -n1" ;;
  "recent events") foot -e bash -c "$HOME/bin/omni tail 30; read -n1" ;;
  "open log viewer") foot -e bash -c "cd $HOME/dev/omni/omni-log-tui && nix develop --command python main.py" ;;
  "ask omni")
    q="$(printf '' | wofi --dmenu -p 'ask omni')"
    [ -n "$q" ] && "$HOME/bin/omni" ask "$q" | "$HOME/bin/say" ;;
  "mic toggle") "$HOME/bin/ai-mic" toggle ;;
esac
