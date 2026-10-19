#!/usr/bin/env bash
# omni-menu: wofi menu for the omniscient agent.
# Actions: status, log tail, open TUI, ask, toggle mic.

set -u
export PATH="/home/yuv/.nix-profile/bin:/run/current-system/sw/bin:/usr/bin:/bin"

choice="$(printf '%s\n' "status" "recent events" "open log viewer" "ask omni" "mic toggle" | wofi --dmenu -p "omni")"

case "$choice" in
  status) foot -e bash -c "/home/yuv/bin/omni status; read -n1" ;;
  "recent events") foot -e bash -c "/home/yuv/bin/omni tail 30; read -n1" ;;
  "open log viewer") foot -e bash -c "cd $HOME/dev/omni/omni-log-tui && nix develop --command python main.py" ;;
  "ask omni")
    q="$(printf '' | wofi --dmenu -p 'ask omni')"
    [ -n "$q" ] && /home/yuv/bin/omni ask "$q" | /home/yuv/bin/say ;;
  "mic toggle") /home/yuv/bin/ai-mic toggle ;;
esac
