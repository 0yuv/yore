# yore

A local stack for a Linux or macOS desktop, with one interface for all of it. It senses what the
machine is doing, keeps an append-only record, speaks, and can drive a coding agent
headlessly. `yore tui` opens the app: six screens over everything, keyboard-first. No
cloud in the loop, no daemon holding a model in memory when idle.

The name is the concept. An observer records events and builds a history; yore is the
word for a time long past. Each event becomes part of that past, and yore keeps it.

Your desktop knows things it never tells you: which service failed, which window has
focus, what the battery is doing, what the last notification said. yore watches it on
three clock tiers and writes one event log. Everything else reads that log. Four
layers, one repo:

| Layer | Directory | Commands | Role |
|---|---|---|---|
| senses | root | `yore` (incl. `yore tui`), `yore-watch`, `yore-menu`, `yore-dash` | tiered poller, event log, the TUI app, query CLI, dashboard |
| voice | `voice/` | `yore-voice`, `yore-voice-preview` | announces when an agent session finishes, speaks a short summary |
| speech | `speech/` | `yore-say` | local TTS (Kokoro-82M int8), ducks music, plays, exits |
| hands | `hands/` | `yore-hands` | one headless Command Code session per project, runs one task |

The observer has no resident model, so it costs nothing when idle and never
hallucinates system state. The voice layer calls a model only when a session finishes,
and sends only the final assistant message.

**Why record all of it:** the thesis is in [docs/THESIS.md](docs/THESIS.md). The short
version: the machine is part of the self, so its data is memory. Track it, store it,
never rewrite it, locally, with a kill-switch (`yore logging off`).

## The app

![yore TUI, the Now screen](docs/img/01-now.png)

`yore tui` (or `yore-tui`). A full-screen terminal app, six screens, keys `1`-`6`
switch, `q` quits, `r` refreshes:

| Screen | What it is for |
|---|---|
| Now | live event tail, battery/wifi/focus snapshot, active agent sessions, alerts state |
| Voice | pending summaries (replay/dismiss), history, alerts toggle, mode |
| Log | filterable event browser: text search, cycle source, thousands of events |
| Hands | start a headless task in a project, recent sessions, resume |
| Services | toggle the poller, restart the voice layer, toggle alerts |
| Settings | live config, paths, keybind legend |

### Screens

The log, filtered and searchable:

![yore log screen](docs/img/02-log.png)

The voice queue, with pending summaries and history:

![yore voice screen](docs/img/03-voice.png)

Headless tasks, one session per project:

![yore hands screen](docs/img/04-hands.png)

It is built on Textual, so it runs anywhere a terminal runs and screenshots itself
(`make run`, then `ctrl+p` for the command palette and screenshot commands).

## Install

yore is a set of small commands wired onto a system, not a library. It runs on any
Linux or macOS with Python 3.11+; the observer is plain Python with no dependencies,
the TUI needs Textual.

**Any system (the general path):**

```sh
git clone https://github.com/0yuv/yore && cd yore
pip install textual          # only the TUI needs this
make install                 # symlinks every command into ~/bin
make run                     # launch the TUI
```

`make install` puts `yore`, `yore-tui`, `yore-voice`, `yore-say`, `yore-hands` and the
rest on your `PATH`. The observer (`yore-watch`) and the voice daemon (`yore-voice
daemon`) are long-running; run them under whatever supervisor your system uses.

**NixOS / Nix (one option, and how the author runs it):**

```sh
nix develop                  # toolchain shell with Textual + pytest
nix run                      # launch the TUI straight from the flake
```

With Home Manager, declare the commands as out-of-store symlinks into this checkout and
the two daemons as user services; edits then apply on the next run without a rebuild.

**Linux vs macOS.** The observer, CLI, TUI, speech and hands are cross-platform Python.
Only the desktop-integration pieces are Linux-specific: the systemd user units shown
here, Waybar modules, and hyprland/hyprpaper hooks. On macOS those become launchd
agents and menubar/GUI equivalents; everything else is unchanged.

## Use it

```bash
yore status                  # recent events, one line each
yore tail 40                 # raw event tail
yore ask "system status"     # answer a question from the log
yore log "a note"            # append a manual event
yore brief                   # what is going on, in one line (rule-based)
yore brief --speak           # the same, spoken
yore logging off             # master switch: stop storing any events
yore logging clear           # truncate the event log
yore logging status          # on/off + log size

yore-watch                   # run the poller in the foreground
yore-menu                    # wofi menu: status, events, viewer, ask, mic
yore-dash-open               # open the dashboard on localhost

yore-voice status            # what is pending a summary
yore-say "status update"     # speak
yore-hands --new "create a rust CLI that prints hello"   # headless task
```

## What the watcher records

| Tier | Every | Signals |
|---|---|---|
| fast | 5 s | notifications, music, idle, mic, focus, power source, wifi SSID, bluetooth, display layout, volume/brightness |
| medium | 15 s | failed units, Sunshine, Syncthing, battery, wifi signal, disk, memory, CPU load, thermal, top CPU, journal errors |
| slow | 60 s | top memory, window list, git commits and dirty repos across ~/dev, doc edits, backup state, Syncthing uptime |

Volume and brightness changes are recorded as levels, never content, so the log stays
about events that matter. The log is `~/.local/share/yore/events.jsonl`, one JSON
record per line: `{ts, source, type, summary, details, meta}`.

## The four layers

### senses (root)

```
yore-watch.py        tiered poller; the yore-watch user service appends JSONL
yore                 CLI: tui, brief, ask, log, logging, tail, status
yore-menu.sh         wofi menu
yore-dash.py         small local web dashboard over the same log
yore-tui.py          the TUI app (yore tui). absorbs the old log viewer
yore_watch_helper.py the shared append used by the CLI and the voice layer
```

### voice (`voice/`)

A turn ends, the Command Code `Stop` hook appends one line to an inbox, and the daemon
queues a spoken announcement. In `auto` mode it speaks a short brief immediately; in
`confirm` mode it asks first. You answer by voice or by clicking the Waybar module. The
final assistant message goes to a model and returns as 2 to 4 spoken sentences: what
was done and what to do next. Every event mirrors into the yore log.

Commands: `yore-voice daemon|hook|status|summarize|dismiss|mute|unmute|voice|menu`,
plus `pending-count` and `say`.
State lives in `~/.local/share/yore/voice/`. See `voice/README.md`.

### speech (`speech/`)

```bash
yore-say hello world
echo "status update" | yore-say
yore-say -v af_sarah -s 1.1 "faster, different voice"
yore-say -o out.wav "save instead of playing"
```

Kokoro-82M int8, `af_heart` voice, no daemon: loads, synthesizes, plays, exits. It
ducks `playerctl` playback first so speech is audible. Model in `~/.local/share/kokoro/`.
See `speech/README.md`.

### hearing (`ai-mic`, outside this repo)

The microphone side belongs to the desktop config
(`~/.config/home-manager/scripts/ai-mic.sh`), not to yore. What yore reads from it:
while recording, ai-mic rewrites `~/.cache/ai-mic-live.txt` every ~2.5 s with the
running transcript, and `yore-dash` shows it as a `transcript` row in the now table for
as long as the file has text. That text is a preview only, never logged: the final
whole-recording transcript is what ai-mic sends to the current mode and appends to
`~/.local/share/yore/ai-mic.jsonl`. Voice *out* lives here; voice *in* lives there.

### hands (`hands/`)

```bash
yore-hands --new "create a rust CLI that prints hello"   # fresh session
yore-hands "add a --name flag"                           # resumes it (context kept)
yore-hands --dir ~/dev/other "fix the failing test"      # target another dir
```

Persists one session id per project in `~/.local/share/yore/hands/<slug>.session`. Runs
`cmd -p --yolo --output-format json --verbose` and prints the final text. Exit codes are
Command Code's (0 ok, 5 rate-limited, 8 max-turns, 10 credits). It is what a remote or
voice agent calls to start a headless build.

## Privacy

The observer stays entirely local. Only the final assistant message of a finished
session leaves the machine, and only when a summary is asked for. Transcripts, events,
and state stay on disk. API keys live outside the repo in `~/.config/yore/`.

## Scope

Linux with systemd, Waybar, Hyprland, and wofi, the environment it was built in. The
poller degrades gracefully when a source is absent: a missing tool yields an empty
reading, not a crash. The voice and speech layers are optional; the observer runs
without them.

## Related work

Event-log-driven desktop automation with a tiered poller is a common pattern, and so are
local TTS wrappers. The contribution here is the wiring: one append-only stream that
several independent consumers read (a voice layer, a dashboard, a TUI), so the watcher
and its consumers never couple directly. The voice layer is built to become the
observer's inference layer, same log, same voice.
