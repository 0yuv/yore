# omni-log-tui

Textual viewer for the omni event log.

## Run

    nix develop
    python main.py

## Keys

- `/` focus filter, `f` cycle source filter, `G` jump to end, `q` quit
- Left pane: human `summary` lines, live tail every 2s
- Right pane: details/meta for selected event
