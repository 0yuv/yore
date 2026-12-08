# The OpenRouter key: what it unblocks, and how to set it

The one thing in this system that only you can provide. Everything else is done and
verified; this is a credential, and inventing one is not possible.

## What it unblocks (exactly)

Only `voice/summarizer.py` reads it. Without a valid key:

- **Voice summaries** fall back to a plain excerpt (the last assistant paragraph) instead
  of a 2-to-4 sentence model-written brief. The voice layer still speaks; the summary is
  just less polished. Verified: the excerpt fallback produces usable text.
- **The WhatsApp agent (hermes-agent)** runs, but its model calls fail, so it cannot
  reason over a request. `hermes-agent.service` is active; a real key makes it useful.

With a valid key, both work fully.

## What it does NOT affect

The observer (yore senses), the event log, the TUI, the daily brief (rule-based, no key),
speech (local Kokoro TTS), the backup, and every project. None of these touch the key.

## How to set it (one command)

```bash
printf 'sk-or-v1-...' > ~/.config/yore/openrouter.key
chmod 600 ~/.config/yore/openrouter.key
systemctl --user restart yore-voice
```

Or, to share one key with the WhatsApp gateway, put it in the existing env file:

```bash
sed -i 's/^OPENROUTER_API_KEY=.*/OPENROUTER_API_KEY=sk-or-v1-.../' ~/.config/hermes/env
systemctl --user restart yore-voice hermes-agent
```

## How it is validated

The key is checked before use: it must start with `sk-or-`, be long, and not be the
`CHANGEME` placeholder. A placeholder is treated as absent (fails fast with a clear
"missing key" message) rather than making a doomed API call. Covered by a test.

## Current state

`~/.config/hermes/env` holds `OPENROUTER_API_KEY=CHANGEME` (a placeholder, correctly
rejected). `~/.config/yore/openrouter.key` does not exist. Everything degrades gracefully
until a real key is added.
