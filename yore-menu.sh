#!/usr/bin/env bash
# yore-menu: wofi menu for the yore observer.
# Actions: status, log tail, open TUI, ask, toggle mic.
#
# Paths use $HOME so the script works for any user. The binaries referenced
# (yore, say, ai-mic) are expected on ~/bin.

set -u
export PATH="$HOME/.nix-profile/bin:/run/current-system/sw/bin:/usr/bin:/bin"

choice="$(printf '%s\n' "status" "recent events" "open log viewer" "ask yore" "mic toggle" | wofi --dmenu -p "yore")"

case "$choice" in
  status) foot -e bash -c "$HOME/bin/yore status; read -n1" ;;
  "recent events") foot -e bash -c "$HOME/bin/yore tail 30; read -n1" ;;
  "open log viewer") foot -e bash -c "cd $HOME/dev/yore/yore-log-tui && nix develop --command python main.py" ;;
  "ask yore")
    q="$(printf '' | wofi --dmenu -p 'ask yore')"
    [ -n "$q" ] && "$HOME/bin/yore" ask "$q" | "$HOME/bin/say" ;;
  "mic toggle") "$HOME/bin/ai-mic" toggle ;;
esac
