#!/usr/bin/env bash
# yore-tui: launch the yore TUI. Thin wrapper that finds its own directory so it
# works from a symlink, then execs the app with a python that has textual.
set -euo pipefail

SELF="$(readlink -f "${BASH_SOURCE[0]}")"
DIR="$(dirname "$SELF")"

# Prefer a nix-provided python with textual; fall back to system python.
if command -v nix >/dev/null 2>&1 && [ -f "$DIR/flake.nix" ]; then
  exec nix develop "$DIR" --command python3 "$DIR/yore-tui.py" "$@"
fi
exec python3 "$DIR/yore-tui.py" "$@"
