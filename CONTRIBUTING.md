# Contributing to yore

yore is four layers in one repository: senses (the poller and event log), voice
(announcements over finished agent sessions), speech (local TTS), and hands (headless
task running). All of it stays local; nothing leaves the machine except a single
summarizer call you opt into.

## Shape of the code

```
yore                  CLI: tui, brief, ask, log, logging, tail, status
yore-tui.py           the Textual app (six screens)
yorelib.py            pure, stdlib-only data layer the app and tests use
yore-watch.py         the poller; the append-only event log producer
yore_watch_helper.py  the shared append used across processes
voice/                yore-voice, voiced.py (daemon), summarizer.py
speech/               yore-say (+ yore-say.py)
hands/                yore-hands
tests/                pytest: yorelib + headless TUI
```

Keep `yorelib.py` free of Textual imports: that is what makes the logic testable
without a display, and it is a hard rule, not a preference.

## Develop

```bash
nix develop          # python + textual + pytest + ruff
make test            # all tests
make run             # launch the TUI
make lint            # ruff, if present
```

## Rules

- No cloud in the observer. The only outbound call is the summarizer, and only when a
  summary is requested.
- Every event append goes through `yore_watch_helper.emit_standalone` so the schema
  stays one JSON record per line.
- A change that alters the schema or a config value updates the README table and the
  CHANGELOG.
- Tests for anything with branching logic. The TUI is tested headless with
  `app.run_test()`; a screen that mounts but throws on refresh is a failing change.
- Monochrome plus one accent. Fast over flashy.

## Commit messages

Describe the change, not the instructions that produced it. One logical change per
commit where practical.
