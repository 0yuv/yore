"""Headless tests for the yore TUI (requires textual)."""
import asyncio
import importlib.util
import os
import sys
from pathlib import Path

import pytest

textual = pytest.importorskip("textual")

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def _load_app_module():
    spec = importlib.util.spec_from_file_location("yore_tui_mod", ROOT / "yore-tui.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules["yore_tui_mod"] = mod
    spec.loader.exec_module(mod)
    return mod


def test_all_screens_mount_and_switch():
    mod = _load_app_module()

    async def go():
        app = mod.YoreApp()
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause()
            for name in ("now", "voice", "log", "hands", "services", "settings"):
                app.action_tab(name)
                await pilot.pause()
            assert app.query_one("TabbedContent").active in (
                "now", "voice", "log", "hands", "services", "settings"
            )

    asyncio.run(go())


def test_snapshot_has_no_eaten_spaces():
    """Regression: Rich markup used to collapse spaces after closing tags."""
    mod = _load_app_module()

    async def go():
        app = mod.YoreApp()
        async with app.run_test(size=(140, 40)) as pilot:
            await pilot.pause()
            app.action_tab("now")
            await pilot.pause()
            text = str(app.query_one("#snapshot").render())
            # Fields must be separated by real spaces, not glued together.
            assert "alerts on" in text or "alerts off" in text
            assert "pending " in text
            assert "senses " in text

    asyncio.run(go())
