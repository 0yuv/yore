# yore voice

The voice layer over agentic activity. It watches Command Code sessions, announces when
one finishes, and speaks a short, actionable summary of the response, through local TTS.

```
yore  : senses  (event log, query CLI, dashboards)
voice : voice   (this directory): announces + summarizes agent turns
speech: speech  (yore-say: local TTS)
hands : hands   (yore-hands: headless Command Code runner)
```

It is built to become yore's inference layer: same event log, same voice.

## What it does

1. A Command Code turn ends, and the `Stop` hook appends one line to the inbox.
2. In `confirm` mode (default), the daemon queues a spoken announcement:
   *"Command code finished in `<project>`. Want a summary?"*
   In `auto` mode (`config.json`: `"mode": "auto"`), it speaks the short brief
   immediately. Mute still gates speech and skips the API call, leaving the completion
   pending for the Waybar menu.
3. You reply by voice (`Super+grave` -> ai-mic in `agent` mode -> say "yeah go ahead")
   or click the `yore-voice` module on the bottom Waybar.
4. The final assistant message goes to OpenRouter and returns as 2 to 4 spoken sentences:
   what was done, and what to do next.
5. Every event mirrors into yore's log (`~/.local/share/yore/events.jsonl`).

## Pieces

| Path | Role |
|---|---|
| `yore-voice` | CLI: `daemon`, `hook`, `status`, `summarize`, `dismiss`, `mute`, `unmute`, `voice`, `menu`, `pending-count`, `say` |
| `voiced.py` | daemon: tails inbox + ctl, session state, serialized speech queue, bar payload |
| `summarizer.py` | OpenRouter chat completion -> spoken brief |
| `yore-voice-preview` | Waybar JSON module (`custom/yore-voice`) |

State lives in `~/.local/share/yore/voice/`:

| File | Contents |
|---|---|
| `inbox.jsonl` | hook events in (`session_start`, `tool_use`, `turn_end`) |
| `ctl.jsonl` | CLI commands handed to the daemon |
| `state.json` | sessions, pending completions, mute |
| `history.jsonl` | last 50 spoken summaries (for "say that again") |
| `bar.json` | rendered Waybar payload |
| `offsets.json` | read positions |

## Setup

1. **API key** (the only manual step). Save an OpenRouter key:
   ```bash
   mkdir -p ~/.config/yore
   printf 'sk-or-...' > ~/.config/yore/openrouter.key
   chmod 600 ~/.config/yore/openrouter.key
   ```
   Or export `OPENROUTER_API_KEY`. The Hermes gateway env file is also read as a
   fallback, so one key can serve both. Model set in `config.json`
   (`openrouter_model`, default `google/gemma-4-31b-it:free`).
2. **Hooks**: `~/.commandcode/settings.json` wires `SessionStart`, `PreToolUse`, and
   `Stop` to `~/bin/yore-voice hook`.
3. **Service + bar**: declare the `yore-voice` user service and the Waybar module in
   your Home Manager config; apply with `home-manager switch`.

## Verify without Command Code

```bash
# hook contract (fire-and-forget, exits 0)
printf '%s' '{"hook_event_name":"Stop","session_id":"t1","transcript_path":"/tmp/t.jsonl","cwd":"/home/you/dev/demo"}' | ./yore-voice hook
./yore-voice status

# summary path against a real transcript
python3 -c "import sys;sys.path.insert(0,'.');import voiced as o;print(o.last_assistant_text('/path/to/session.jsonl')[:200])"
```

## Config

`config.json`:

| Key | Values | Meaning |
|---|---|---|
| `openrouter_model` | OpenRouter id | summarizer model |
| `announce` | `true`/`false` | master switch for the finish announcement and brief |
| `mode` | `auto`/`confirm` | `auto` speaks immediately; `confirm` asks first |

Read live on every turn: no daemon restart needed.

## Privacy

Only the final assistant message leaves the machine (OpenRouter). Transcripts, events,
and state stay local. The key is never in the repo.

## Known limitations

- Speech is serialized inside the daemon, but a direct `yore-say` call elsewhere can
  still overlap it; route all speech through the queue to avoid that.
- Plan-mode sessions emit no events: Command Code skips hooks in plan mode.
- Hooks load at session start; already-running sessions need a restart.
- Only the final assistant message is summarized; tool-level detail is omitted.

## Later

- More producers (opencode, phone/ADB): same inbox schema, new hooks.
- Free-form Q&A over agent history.
- Progress notes for long-running sessions.
