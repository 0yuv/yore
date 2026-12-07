# overseer

The **herald**: a voice layer over agentic activity. It watches your AI coding
sessions, announces when they finish, and speaks a short, actionable summary of
the response — on demand, through your local TTS.

```
yore    — senses   (event log, rules engine, dashboards)          exists
herald  — voice    (this repo) — announces + summarizes agent turns
yana    — hands    (WhatsApp Hermes bot → Command Code builds)    ~/dev/yana
```

`herald` is a digital entity; `overseer` is its repo and command name. It is
built to become yore's inference layer later: same event log, same voice.

## What it does (v1 — Command Code)

1. A Command Code turn ends → the `Stop` hook appends one line to the inbox.
2. In `confirm` mode (default): the daemon queues a spoken announcement —
   *"Command code finished in `<project>`. Want a summary?"*
   In `auto` mode (`config.json`: `"mode": "auto"`): it skips the prompt and
   speaks the short brief immediately. Mute still gates speech (and skips the
   API call, leaving the completion pending for the Waybar menu).
3. You reply by voice (`Super+grave` → ai-mic in `agent` mode → say "yeah go
   ahead") or click the `herald` module on the bottom Waybar.
4. The final assistant message goes to OpenRouter and comes back as 2–4 spoken
   sentences: what was done, and what you should do next.
5. Every event is mirrored into yore's log (`~/.local/share/yore/events.jsonl`).

## Pieces

| Path | Role |
|---|---|
| `overseer` | CLI: `daemon`, `hook`, `status`, `summarize`, `dismiss`, `mute`, `unmute`, `voice`, `menu`, `pending-count` |
| `overseerd.py` | Daemon: tail inbox + ctl, session state, serialized speech queue, bar payload |
| `summarizer.py` | OpenRouter chat completion → spoken brief |
| `overseer-preview` | Waybar JSON module (`custom/overseer`) |

State lives in `~/.local/share/overseer/`:

| File | Contents |
|---|---|
| `inbox.jsonl` | Hook events in (`session_start`, `tool_use`, `turn_end`) |
| `ctl.jsonl` | CLI commands handed to the daemon |
| `state.json` | Sessions, pending completions, mute |
| `history.jsonl` | Last 50 spoken summaries (for "say that again") |
| `bar.json` | Rendered Waybar payload |
| `offsets.json` | Read positions |

## Setup

1. **API key** (only manual step). Save an OpenRouter key:
   ```bash
   mkdir -p ~/.config/overseer
   printf 'sk-or-...' > ~/.config/overseer/openrouter.key
   chmod 600 ~/.config/overseer/openrouter.key
   ```
   Or export `OPENROUTER_API_KEY`. Model is set in `config.json`
   (`openrouter_model`, default `google/gemma-4-31b-it:free`).
2. **Hooks**: `~/.commandcode/settings.json` wires `SessionStart`, `PreToolUse`,
   and `Stop` to `/home/yuv/bin/overseer hook`.
3. **Service + bar**: declared in `~/.config/home-manager/home.nix`; apply with
   `home-manager switch --flake .#yuv`.

## Verify without Command Code

```bash
# hook contract (fire-and-forget, exits 0)
printf '%s' '{"hook_event_name":"Stop","session_id":"t1","transcript_path":"/tmp/t.jsonl","cwd":"/home/yuv/dev/demo"}' | ./overseer hook
./overseer status

# summary path against a real transcript
python3 -c "import sys;sys.path.insert(0,'.');import overseerd as o;print(o.last_assistant_text('/path/to/session.jsonl')[:200])"
```

## Privacy

Only the final assistant message leaves the machine (OpenRouter). Transcripts,
events and state stay local. The key is never in the repo. Repo is private.

## Known limitations

- `say` has no global lock, so a direct `say` call elsewhere (e.g. battery
  monitor) can overlap herald speech. P2: route all speech through one queue.
- Plan-mode sessions emit no events — Command Code skips hooks in plan mode.
- Hooks load at session start; already-running sessions need a restart.
- Only the final assistant message is summarized; tool-level detail is omitted.

## Config

`config.json`:

| Key | Values | Meaning |
|---|---|---|
| `openrouter_model` | OpenRouter id | Summarizer model |
| `announce` | `true`/`false` | Master switch for the finish announcement/brief |
| `mode` | `auto`/`confirm` | `auto` speaks the brief immediately; `confirm` asks first |

Read live on every turn — no daemon restart needed.

## Later (modular, out of scope for v1)

- More producers (opencode, phone/ADB) — same inbox schema, new hooks.
- Free-form Q&A over agent history (`yore ask` goes API-backed).
- Full yore merge: herald becomes the reasoning layer.
- Progress notes for long-running sessions ("still working in X").
