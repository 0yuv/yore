#!/usr/bin/env bash
# yore-dash-open: open the yore dashboard in the browser, starting it if needed.
set -u
export PATH="$HOME/.nix-profile/bin:/run/current-system/sw/bin:/usr/bin:/bin"
URL="http://127.0.0.1:8899/"
if ! curl -sf -o /dev/null --max-time 2 "$URL"; then
  systemctl --user start yore-dash.service 2>/dev/null || "$HOME/bin/yore-dash" &
fi
brave-origin "$URL" 2>/dev/null || xdg-open "$URL" 2>/dev/null || echo "$URL"
