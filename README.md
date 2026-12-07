# yore

The local stack for a Linux desktop: it senses, records, speaks, and can drive a
coding agent, all in one place with no cloud in the loop.

The name is the concept. An observer that records every event builds a history, and
yore is the word for a time long past. Each event becomes part of that past, and yore
keeps it.

Your desktop knows a lot it never tells you: which services failed, which windows are
open, what the battery is doing, what the last notification said. yore watches all of
it on three clock tiers and writes one append-only event log. Everything else reads
that log. Four layers, one repo:

| Layer | Piece | Role |
|---|---|---|
| senses | `yore-watch.py`, `yore`, `yore-menu.sh`, `yore-dash.py`, `yore-log-tui/` | Tiered poller, event log, query CLI, dashboard, TUI |
| voice | `overseer/` | The herald: announces when an agent session finishes, speaks a short summary |
| speech | `say/` | Local TTS (Kokoro-82M int8), ducks music, plays, exits |
| hands | `cctask` | Persists a headless Command Code session per project and runs one task |

The observer has no resident model, so it costs nothing when idle and never
hallucinates your system state. The voice layer calls a model only when a session
finishes, and only sends the final assistant message out.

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
yore-dash.py         small local web dashboard over the same log
yore-log-tui/        textual log viewer (nix develop, python main.py)

overseer/            the herald: Stop hook -> daemon -> summarize -> say
say/                 local TTS: load, synthesize, play, exit
cctask               headless Command Code runner, one session per project dir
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

./overseer status            # herald: what is pending
say "status update"          # local speech
cctask --new "create a rust CLI that prints hello"   # headless task, fresh session
```

### The herald (voice)

A turn ends, the `Stop` hook appends a line to the inbox, and in `confirm` mode the
daemon queues a spoken announcement. In `auto` mode it speaks a short brief
immediately. You reply by voice or by clicking the Waybar module. The final assistant
message goes to a model and comes back as 2-4 spoken sentences: what was done and what
to do next. Every event mirrors into the yore log.

Commands: `overseer daemon|hook|status|summarize|dismiss|mute|unmute|voice|menu`.
State in `~/.local/share/overseer/`. See `overseer/README.md`.

### say (speech)

```bash
say hello world
echo "status update" | say
say -v af_sarah -s 1.1 "faster, different voice"
say -o out.wav "save instead of playing"
```

Kokoro-82M int8, `af_heart` voice, no daemon: loads, synthesizes, plays, exits. It
ducks `playerctl` playback first so speech is audible. Model in
`~/.local/share/kokoro/`. See `say/README.md`.

### cctask (hands)

```bash
cctask --new "create a rust CLI that prints hello"   # fresh session
cctask "add a --name flag"                           # resumes it (context kept)
cctask --dir ~/dev/other "fix the failing test"      # target another dir
```

Persists one session id per project in `~/.local/share/cctask/<slug>.session`. Runs
`cmd -p --yolo --output-format json --verbose` and prints the final text. Exit codes
are Command Code's (0 ok, 5 rate-limited, 8 max-turns, 10 credits). It is what a
remote or voice agent calls to start a headless build.

## Privacy

The observer stays entirely local. Only the final assistant message of a finished
session leaves the machine, and only when a summary is asked for; transcripts, events,
and state stay on disk. API keys live outside the repo in `~/.config/overseer/`.

## Related work

Event-log-driven desktop automation with a tiered poller is a common pattern, and so
are local TTS wrappers. The contribution here is the wiring: one append-only stream
that several independent consumers read (a voice layer, a dashboard, a TUI), so the
watcher and its consumers never couple directly. The voice layer is built to become
the observer's inference layer later, same log, same voice.

## Scope

Linux with systemd, Waybar, Hyprland, and wofi, the environment it was built in. The
poller degrades gracefully when a source is absent: a missing tool yields an empty
reading, not a crash. The voice and speech layers are optional; the observer runs
without them.
