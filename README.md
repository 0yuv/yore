# omni

Always-on local observer + single voice touchpoint. Rules engine + `say`, no resident LLM.

## Layout

- `omni-watch.py` — tiered poller, runs as `omni-watch.service`, appends JSONL
- `omni` — CLI: `ask|log|tail|status`
- `omni-menu.sh` — wofi menu source (deployed via Home Manager to `~/bin/omni-menu`)
- `omni-log-tui/` — textual log viewer (`nix develop`, `python main.py`)
- `~/.local/share/omni/events.jsonl` — `{ts, source, type, summary, details, meta}`

## Tiers

- fast 5s: notifications, music, idle/nightlight, ai-mic state, hyprland active window
- medium 15s: systemd failed units, sunshine, syncthing, network, battery
- slow 60s: process top, window list, brave window count

Volume/brightness routine changes are excluded from history.

## Run

    python3 omni-watch.py
    ./omni status
    ./omni ask "system status"
