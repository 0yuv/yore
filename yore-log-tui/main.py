"""yore-log-tui — human-readable viewer for ~/.local/share/yore/events.jsonl.

Run: nix develop, then python main.py. q quits, / filters, f cycles source filter.
"""
import json
import os

from textual.app import App, ComposeResult
from textual.containers import Horizontal
from textual.widgets import Footer, Header, Input, RichLog, Static

LOG = os.path.expanduser("~/.local/share/yore/events.jsonl")


def load():
    try:
        with open(LOG) as f:
            lines = f.readlines()
    except OSError:
        return []
    out = []
    for l in lines[-500:]:
        try:
            out.append(json.loads(l))
        except ValueError:
            pass
    return out


class YoreLogTUI(App):
    CSS = """
    #list { width: 60%; border-right: solid #333333; }
    #detail { width: 40%; padding: 1 2; }
    """

    BINDINGS = [
        ("q", "quit", "Quit"),
        ("f", "cycle_source", "Source filter"),
        ("G", "scroll_end", "End"),
    ]

    def __init__(self):
        super().__init__()
        self.query = ""
        self.source = "all"

    def compose(self) -> ComposeResult:
        yield Header()
        yield Input(placeholder="filter (/ to focus)", id="filter")
        with Horizontal():
            yield RichLog(id="list", highlight=True, markup=True)
            yield Static("select an event", id="detail")
        yield Footer()

    def on_mount(self):
        self.refresh_list()
        self.set_interval(2, self.refresh_list)

    def action_cycle_source(self):
        sources = ["all"] + sorted({e["source"] for e in load()})
        i = sources.index(self.source) if self.source in sources else 0
        self.source = sources[(i + 1) % len(sources)]
        self.refresh_list()

    def on_input_changed(self, msg: Input.Changed):
        self.query = msg.value.lower()
        self.refresh_list()

    def refresh_list(self):
        lst = self.query_one("#list", RichLog)
        lst.clear()
        for e in load():
            if self.source != "all" and e["source"] != self.source:
                continue
            if self.query and self.query not in (e["summary"] + e["source"]).lower():
                continue
            ts = e["ts"][5:19].replace("T", " ")
            lst.write(f"[dim]{ts}[/] [bold]{e['source']}[/] {e['summary']}")


if __name__ == "__main__":
    YoreLogTUI().run()
