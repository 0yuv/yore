# Changelog

All notable changes to yore. Format follows Keep a Changelog; versions use semver.

## [Unreleased]

### Added
- `yore-dash` shows live speech-to-text partials: while `ai-mic` is recording it rewrites
  `~/.cache/ai-mic-live.txt` and the now table gains a `transcript` row with the newest
  words. Preview only — nothing is logged from it, and the row goes away when ai-mic
  clears the file on start/stop. The final whole-recording transcript is still the only
  text that reaches the mode route and `~/.local/share/yore/ai-mic.jsonl`.

## [0.5.0] - 2026-12-12

### Added
- `docs/THESIS.md`: the quantified-self thesis. Track and store every observable data
  point of the human-machine system, append-only, local-only, with a kill-switch.
- Expanded senses: 27 probes across three tiers (power source, network, bluetooth,
  display layout, disk, memory, CPU, thermal, journal errors, git activity across
  `~/dev`, doc edits, syncthing REST, backup state, and more), each individually
  gated by `~/.local/share/yore/watch.json`.
- Daily rollups: additive digests under `~/.local/share/yore/rollups/` that never
  replace raw events.
- `yore brief`: a rule-based status line (no model, no key) and `yore brief --speak`.
  A morning brief fires once per day and an optional hourly brief; both ride the voice
  queue.

### Changed
- The voice layer is runtime-agnostic: sessions carry a `runtime` field, the hook takes
  `--runtime <name>`, and the daemon core names no specific runtime. The Command Code
  hook passes its own name.

### Added
- `yore logging on|off|clear|status`: a global kill-switch for event storage. When off,
  a marker file (`~/.local/share/yore/logging-off`) makes both the poller and the voice
  layer drop events silently, across processes and restarts. `clear` truncates the log
  in place.

## [0.4.0] - 2026-12-07

### Added
- `yore tui`: a full-screen Textual app with six screens (Now, Voice, Log, Hands,
  Services, Settings), keyboard-first (`1`-`6`, `q`, `r`). Replaces the separate
  log viewer, which is absorbed into the Log screen.
- `yorelib`: a pure, stdlib-only data layer so the app's logic is unit-testable without
  Textual installed.
- Test suite: `pytest` over `yorelib` (event parsing, filtering, voice state, alerts,
  hands sessions, time formatting) plus headless TUI tests that mount and switch every
  screen and guard the snapshot formatting.
- Packaging: a root `flake.nix` (`nix run` launches the TUI), a `Makefile`
  (`test`, `lint`, `run`, `install`, `dev`), and `pyproject.toml`.

### Changed
- The bar presence is now a launcher, not the program: the Waybar module opens the app.
- `yore` gained the `tui` verb.

### Fixed
- Rich markup was collapsing the space after a styled span, gluing words together in
  several panes; all status lines now render with correct spacing, with a test guarding
  it.

## [0.3.0] - 2026-12-07

### Changed
- One banner. `overseer/` became `voice/` (`yore-voice`, `voiced.py`,
  `yore-voice-preview`), `say/` became `speech/` (`yore-say`), and `cctask` became
  `hands/yore-hands`. Every old brand string, directory name, and cross-directory state
  path is gone. State lives under `~/.local/share/yore/{voice,hands}`; the key path is
  `~/.config/yore/`.
- The README is the product page.

### Added
- `yore-voice toggle`: one command to mute or unmute alerts; also a menu entry, a
  Waybar right-click, and a tooltip hint. Mute persists across restarts.

## [0.2.0]

### Changed
- Consolidated the four layers (senses, voice, speech, hands) under one repository.

## [0.1.0]

### Added
- Initial observer: tiered poller, append-only event log, query CLI, dashboard.
