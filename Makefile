# yore — local desktop stack. See README.md.
#
# Common targets:
#   make test     run the unit + TUI tests
#   make lint     ruff (if available)
#   make run      launch the TUI
#   make install  symlink the commands into ~/bin (POSIX, any Linux)
#   make dev      drop into the nix dev shell with textual + pytest

PY ?= python3
BIN ?= $(HOME)/bin
HERE := $(shell pwd)

COMMANDS := yore yore-watch yore-menu yore-tui.sh yore-status-preview.sh \
            yore-dash-open.sh yore-voice yore-voice-preview yore-say yore-hands

.PHONY: test lint run install dev help

help:
	@grep -E '^#   ' Makefile | sed 's/^#   //'

test:
	$(PY) -m pytest tests/ -q

lint:
	@command -v ruff >/dev/null 2>&1 && ruff check . || echo "ruff not installed; skipping"

run:
	$(PY) yore-tui.py

# Symlink every command into $(BIN). The TUI is reached via `yore tui`; a
# convenience `yore-tui` wrapper is created too.
install:
	@mkdir -p $(BIN)
	@ln -sf $(HERE)/yore $(BIN)/yore
	@ln -sf $(HERE)/yore-watch.py $(BIN)/yore-watch
	@ln -sf $(HERE)/yore-menu.sh $(BIN)/yore-menu
	@ln -sf $(HERE)/yore-dash.py $(BIN)/yore-dash
	@ln -sf $(HERE)/yore-dash-open.sh $(BIN)/yore-dash-open
	@ln -sf $(HERE)/yore-status-preview.sh $(BIN)/yore-status-preview
	@ln -sf $(HERE)/voice/yore-voice $(BIN)/yore-voice
	@ln -sf $(HERE)/voice/yore-voice-preview $(BIN)/yore-voice-preview
	@ln -sf $(HERE)/speech/yore-say $(BIN)/yore-say
	@ln -sf $(HERE)/hands/yore-hands $(BIN)/yore-hands
	@printf '#!/usr/bin/env bash\nexec %s/yore tui "$$@"\n' "$(HERE)" > $(BIN)/yore-tui
	@chmod +x $(BIN)/yore-tui
	@echo "installed into $(BIN). Run: yore tui"

dev:
	nix develop --command bash
