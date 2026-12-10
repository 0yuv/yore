"""yore-tui: the yore app. Six screens over the local stack.

Run:  yore tui    (or: python3 yore-tui.py)
Keys: 1-6 switch screens, q quit, r refresh. Monochrome + one accent.
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

HERE = Path(os.path.realpath(__file__)).parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from textual.app import App, ComposeResult  # noqa: E402
from textual.binding import Binding  # noqa: E402
from textual.containers import Horizontal, Vertical  # noqa: E402
from textual.screen import Screen  # noqa: E402
from textual.widgets import (  # noqa: E402
    DataTable, Footer, Header, Input, Label, RichLog, Static, TabbedContent, TabPane,
)

import yorelib  # noqa: E402
from rich.markup import escape  # noqa: E402

ACCENT = "#8ab4f8"
DIM = "#6f767e"


def abbrev(path) -> str:
    """Show a path relative to the home dir as ~/... for tidy display."""
    s = str(path)
    h = str(Path.home())
    return "~" + s[len(h):] if s.startswith(h) else s


def _run(cmd: list[str]) -> str:
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
        return (r.stdout or "").strip()
    except Exception as exc:  # pragma: no cover - environment dependent
        return f"(unavailable: {exc})"


class NowPane(Vertical):
    def compose(self):
        yield Static("", id="snapshot")
        yield RichLog(id="now-events", highlight=False, markup=True)

    def refresh_now(self):
        evs = yorelib.read_events(tail=300)
        st = yorelib.voice_state()
        svc = yorelib.service_status()
        working = [s for s in (st.get("sessions") or {}).values() if s.get("active")]
        counts = yorelib.source_counts(yorelib.read_events(tail=2000))
        top = ", ".join(f"{k}:{v}" for k, v in list(counts.items())[:6])
        dot = "  \u00b7  "
        fields = [
            f"alerts {'on' if yorelib.alerts_on() else 'off'}",
            f"pending {len(yorelib.pending_items())}",
            f"working {len(working)}",
            f"senses {svc['watch']}",
            f"voice {svc['voice']}",
        ]
        snap = dot.join(fields) + f"\n{yorelib.brief()}\nrecent sources: {top}"
        self.query_one("#snapshot", Static).update(snap)
        log = self.query_one("#now-events", RichLog)
        log.clear()
        for e in evs[-40:]:
            ts = str(e.get("ts", ""))[5:19].replace("T", " ")
            src = escape(str(e.get('source','?')))
            log.write(f"[{DIM}]{ts}[/]  [b]{src:<12} [/]{escape(str(e.get('summary','')))}")


class VoicePane(Vertical):
    def compose(self):
        yield Static("", id="voice-head")
        yield DataTable(id="pending")
        yield Static(f"[b]Recent summaries[/]", classes="section")
        yield RichLog(id="history", highlight=False, markup=True)

    def refresh_voice(self):
        st = yorelib.voice_state()
        head = (
            f"alerts {'on' if yorelib.alerts_on() else 'off'}"
            f"  \u00b7  mode {yorelib.config().get('mode', 'confirm')}"
            f"  \u00b7  {'muted' if st.get('muted') else 'speaking'}"
        )
        self.query_one("#voice-head", Static).update(head)
        table = self.query_one("#pending", DataTable)
        table.clear(columns=True)
        table.add_columns("id", "project", "when", "exc")
        for p in yorelib.pending_items()[-30:]:
            table.add_row(
                str(p.get("id", "?")),
                str(p.get("project", "?")),
                str(p.get("ts", ""))[5:16].replace("T", " "),
                (str(p.get("text", "")) or "")[:48],
            )
        hist = self.query_one("#history", RichLog)
        hist.clear()
        for rec in yorelib.summary_history(limit=15):
            hist.write(f"[{DIM}]{str(rec.get('ts',''))[5:16].replace('T',' ')}[/]  [b]{escape(str(rec.get('project','?'))):<12}[/]  "
                       f"{escape(str(rec.get('summary',''))[:100])}")


class LogPane(Vertical):
    def __init__(self):
        super().__init__()
        self.source = "all"
        self.query = ""

    def compose(self):
        yield Input(placeholder="filter by text (source cycles with f)", id="log-filter")
        yield Static("", id="log-status")
        yield DataTable(id="log-table")

    def on_input_changed(self, msg: Input.Changed):
        self.query = msg.value
        self.refresh_log()

    def refresh_log(self):
        evs = list(yorelib.filter_events(yorelib.read_events(tail=3000), self.source, self.query))
        table = self.query_one("#log-table", DataTable)
        table.clear(columns=True)
        table.add_columns("time", "source", "summary")
        for e in evs[-500:]:
            table.add_row(
                str(e.get("ts", ""))[5:19].replace("T", " "),
                str(e.get("source", "?")),
                str(e.get("summary", ""))[:120],
            )
        self.query_one("#log-status", Static).update(
            f"source {self.source}  \u00b7  {len(evs)} events")


class HandsPane(Vertical):
    def compose(self):
        yield Static("[b]New headless task[/]  (prefix a dir: /path/to/proj :: task)", classes="section")
        yield Input(placeholder="/path/to/project :: what to build", id="task-input")
        yield Static("", id="hands-status")
        yield DataTable(id="hands-table")

    def on_input_submitted(self, msg: Input.Submitted):
        raw = msg.value.strip()
        if not raw:
            return
        status = self.query_one("#hands-status", Static)
        parts = raw.split("::", 1)
        if len(parts) == 2:
            cwd, task = parts[0].strip(), parts[1].strip()
        else:
            cwd, task = str(Path.home()), raw
        binds = Path.home() / "bin/yore-hands"
        hands = str(binds) if binds.exists() else "yore-hands"
        status.update(f"[{DIM}]queued in {cwd}: {task[:60]}[/]")
        try:
            subprocess.Popen([hands, "--dir", cwd, task],
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            status.update(f"[{ACCENT}]started[/] {task[:60]}  (see yore hands sessions)")
        except Exception as exc:
            status.update(f"[red]failed to start: {exc}[/]")
        msg.input.value = ""

    def refresh_hands(self):
        table = self.query_one("#hands-table", DataTable)
        table.clear(columns=True)
        table.add_columns("project", "session", "age")
        for s in yorelib.hands_sessions()[:30]:
            table.add_row(s["slug"], s["session_id"], yorelib.human_age(s["mtime"]))


class ServicesPane(Vertical):
    def compose(self):
        yield Static("", id="svc-status")
        yield Static(
            "  w   toggle yore-watch (senses)\n"
            "  v   restart yore-voice\n"
            "  a   toggle alerts (mute speech)\n"
            "changes are applied live; nothing leaves the machine",
            classes="section",
        )
        yield RichLog(id="svc-log", highlight=False, markup=True)

    def refresh_services(self):
        svc = yorelib.service_status()
        self.query_one("#svc-status", Static).update(
            f"senses  [{ACCENT}]{svc['watch']}[/]\n"
            f"voice   [{ACCENT}]{svc['voice']}[/]\n"
            f"alerts  {'on' if yorelib.alerts_on() else 'off'}\n"
            f"data    {abbrev(yorelib.DATA_DIR)}"
        )

    def _log(self, msg):
        self.query_one("#svc-log", RichLog).write(msg)

    def on_key(self, event):
        if event.key == "w":
            _run(["systemctl", "--user", "toggle", "yore-watch"])
            self._log("toggled yore-watch")
            self.refresh_services()
        elif event.key == "v":
            out = _run(["systemctl", "--user", "restart", "yore-voice"])
            self._log(f"restarted yore-voice {out}".strip())
            self.refresh_services()
        elif event.key == "a":
            hands = Path.home() / "bin/yore-voice"
            _run([str(hands), "toggle"])
            self._log("toggled alerts")
            self.refresh_services()


class SettingsPane(Vertical):
    def compose(self):
        yield Static("", id="settings-body")
        yield RichLog(id="settings-log", highlight=False, markup=True)

    def refresh_settings(self):
        cfg = yorelib.config()
        lines = [
            f"[b]alerts[/]      {'on' if yorelib.alerts_on() else 'off'}   (press a to toggle)",
            f"[b]mode[/]        {cfg.get('mode', 'confirm')}",
            f"[b]announce[/]    {cfg.get('announce', True)}",
            f"[b]model[/]       {cfg.get('openrouter_model', '(default)')}",
            f"[b]data dir[/]    {abbrev(yorelib.DATA_DIR)}",
            f"[b]config[/]      {abbrev(yorelib.CONFIG_F)}",
            "",
            f"[{DIM}]keys: 1-6 screens · q quit · r refresh · ? help[/]",
        ]
        self.query_one("#settings-body", Static).update("\n".join(lines))


class YoreApp(App):
    CSS = f"""
    Screen {{ background: #0b0d12; }}
    #snapshot, #voice-head, #log-status, #svc-status, #settings-body {{
        padding: 1 2; color: #e8eaed;
    }}
    .section {{ padding: 1 2 0 2; color: {ACCENT}; }}
    DataTable {{ height: 1fr; }}
    RichLog {{ height: 1fr; border-top: solid #1c2028; padding: 0 2; }}
    Input {{ margin: 1 2; }}
    TabbedContent {{ height: 1fr; }}
    """
    TITLE = "yore"
    SUB_TITLE = "local stack"

    BINDINGS = [
        Binding("q", "quit", "Quit"),
        Binding("r", "refresh", "Refresh"),
        Binding("1", "tab('now')", "Now", show=False),
        Binding("2", "tab('voice')", "Voice", show=False),
        Binding("3", "tab('log')", "Log", show=False),
        Binding("4", "tab('hands')", "Hands", show=False),
        Binding("5", "tab('services')", "Services", show=False),
        Binding("6", "tab('settings')", "Settings", show=False),
    ]

    def compose(self) -> ComposeResult:
        yield Header()
        with TabbedContent(initial="now"):
            with TabPane("Now", id="now"):
                yield NowPane()
            with TabPane("Voice", id="voice"):
                yield VoicePane()
            with TabPane("Log", id="log"):
                yield LogPane()
            with TabPane("Hands", id="hands"):
                yield HandsPane()
            with TabPane("Services", id="services"):
                yield ServicesPane()
            with TabPane("Settings", id="settings"):
                yield SettingsPane()
        yield Footer()

    def on_mount(self):
        self.action_refresh()
        self.set_interval(3, self.action_refresh)

    def action_tab(self, name: str):
        self.query_one(TabbedContent).active = name

    def action_refresh(self):
        try:
            self.query_one(NowPane).refresh_now()
            self.query_one(VoicePane).refresh_voice()
            self.query_one(LogPane).refresh_log()
            self.query_one(HandsPane).refresh_hands()
            self.query_one(ServicesPane).refresh_services()
            self.query_one(SettingsPane).refresh_settings()
        except Exception:
            pass  # a screen mid-mount during first refresh


def main():
    YoreApp().run()


if __name__ == "__main__":
    main()
