# yore

An always-on local observer for a Linux desktop: a tiered poller, a rules engine, a
query CLI, and a TUI log viewer, with no resident LLM.

The name is the concept. An observer that records every event builds a history, and
yore is the word for a time long past. Each event becomes part of that past, and yore
keeps it.

Your desktop knows a lot it never tells you: which services failed, which windows are
open, what the battery is doing, what the last notification said. yore watches all of
it on three clock tiers and writes one append-only event log. Everything else, the
menu, the TUI, the voice summary in [yana](https://github.com/0yuv/yana), reads that
log. No model runs in the loop, so it costs nothing when idle and never hallucinates
your system state.

## What it watches

| Tier | Every | Signals |
|---|---|---|
| fast | 5 s | notifications, music, idle and nightlight, mic state, active window |
| medium | 15 s | failed systemd units, Sunshine, Syncthing, network, battery |
| slow | 60 s | process top, window list, Brave window count |

Routine volume and brightness changes are excluded from history, so the log stays
about events that matter.

## Pieces

```
yore-watch.py        tiered poller, runs as the yore-watch user service, appends JSONL
yore                 CLI: ask, log, tail, status
yore-menu.sh         wofi menu (status, recent events, viewer, ask, mic toggle)
yore-log-tui/        textual log viewer (nix develop, python main.py)
```

The event log is `~/.local/share/yore/events.jsonl`, one JSON record per line:
`{ts, source, type, summary, details, meta}`.

## Use it

```bash
./yore status
./yore ask "system status"
./yore tail 40
./yore log
python3 yore-watch.py        # run the poller in the foreground
```

## Related work

Event-log-driven desktop automation with a tiered poller is a common pattern; the
contribution here is a small, dependency-light implementation that another local
service (the voice layer) can consume as a single append-only stream, so the watcher
and the consumer never couple directly.

## Scope

Linux with systemd, Waybar, Hyprland, and wofi, which is the environment it was built
in. The poller degrades gracefully when a source is absent: a missing tool yields an
empty reading, not a crash.
