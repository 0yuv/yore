#!/usr/bin/env python3
"""yore-dash — simple status dashboard for the yore observer.

Stdlib only. Serves a server-rendered page with meta refresh.
Shows: service states, live system snapshot, recent events with
source filter. Proof that yore is always active.
"""
import html
import json
import os
import subprocess
import sys
import urllib.parse
from http.server import BaseHTTPRequestHandler, HTTPServer

PORT = 8899
LOG = os.path.expanduser("~/.local/share/yore/events.jsonl")

SERVICES = [
    "yore-watch.service",
    "notif-listener.service",
    "waybar-top.service",
    "waybar-bottom.service",
    "syncthing.service",
    "sunshine.service",
]


def local_ts(iso):
    try:
        from datetime import datetime
        return datetime.fromisoformat(iso).astimezone().strftime("%H:%M:%S")
    except (ValueError, TypeError):
        return (iso or "")[11:19]


def local_now():
    from datetime import datetime
    return datetime.now().astimezone().strftime("%H:%M:%S %a %d %b")


def run(*args, timeout=3):
    try:
        out = subprocess.run(args, capture_output=True, text=True,
                             timeout=timeout)
        return out.stdout.strip() if out.returncode == 0 else ""
    except Exception:
        return ""


def service_state(name):
    st = run("systemctl", "--user", "is-active", name)
    if not st:
        st = run("systemctl", "is-active", name)
    return st or "unknown"


def read_json(path):
    try:
        with open(path) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def read_text(path):
    try:
        with open(path) as f:
            return f.read().strip()
    except OSError:
        return ""


def load_events(n=200):
    try:
        with open(LOG) as f:
            lines = f.readlines()[-n:]
    except OSError:
        return []
    out = []
    for line in lines:
        try:
            out.append(json.loads(line))
        except ValueError:
            pass
    return out


def snapshot():
    mic = read_json(os.path.expanduser("~/.cache/ai-mic-state.json"))
    live = read_text(os.path.expanduser("~/.cache/ai-mic-live.txt"))
    notif = read_json(os.path.expanduser("~/.cache/notif-state.json"))
    bat = run("cat", "/sys/class/power_supply/BAT0/capacity")
    charging = run("cat", "/sys/class/power_supply/BAT0/status")
    music_st = run("playerctl", "status")
    music_meta = run("playerctl", "metadata", "--format",
                     "{{artist}} - {{title}}")
    win = run("hyprctl", "activewindow", "-j")
    try:
        wintitle = json.loads(win).get("title", "")[:80] if win else ""
    except ValueError:
        wintitle = ""
    net = run("nmcli", "-t", "-f", "NAME", "connection", "show", "--active")
    failed = run("systemctl", "--user", "list-units", "--failed",
                 "--no-legend")
    return {
        "mic": mic, "live": live, "notif": notif, "bat": bat,
        "charging": charging.strip(), "music_st": music_st,
        "music_meta": music_meta[:80], "wintitle": wintitle,
        "net": net.splitlines()[0] if net else "",
        "failed": failed.strip(),
    }


CSS = """*{box-sizing:border-box}body{background:#0a0a0b;color:#ccc;
font-family:monospace;font-size:13px;margin:0;padding:24px;max-width:900px}
h1{font-size:16px;color:#fff;border-bottom:1px solid #333;padding-bottom:8px}
h2{font-size:13px;color:#888;text-transform:uppercase;margin:24px 0 8px}
table{border-collapse:collapse;width:100%}
td,th{border:1px solid #222;padding:4px 10px;text-align:left}
th{color:#666;font-weight:normal}
.ok{color:#fff}.bad{color:#666}.warn{color:#999}
.ev{border-bottom:1px solid #1a1a1a;padding:3px 0}
.ts{color:#555}.src{color:#888}
a{color:#888}.filters{margin:8px 0}.filters a{margin-right:10px}
.foot{margin-top:24px;color:#444;font-size:11px}"""

PAGE = """<!doctype html><html><head><meta charset="utf-8">
<meta http-equiv="refresh" content="5">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>yore dashboard</title><style>{css}</style></head><body>
<h1>yore — alive {alive} · {n} events</h1>
<h2>services</h2>
<table><tr><th>service</th><th>state</th></tr>{svcs}</table>
<h2>now</h2>
<table>{now}</table>
<h2>recent events</h2>
<div class="filters"><a href="/">all</a>{filters}</div>
<div>{events}</div>
<div class="foot">yore-watch tiered poller · refreshes every 5s ·
log at ~/.local/share/yore/events.jsonl</div>
</body></html>"""


def render(source_filter=""):
    evs = load_events(200)
    sources = sorted({e.get("source", "?") for e in evs})
    if source_filter:
        evs = [e for e in evs if e.get("source") == source_filter]
    recent = evs[-30:][::-1]

    svc_rows = ""
    for s in SERVICES:
        st = service_state(s)
        cls = "ok" if st == "active" else ("warn" if st else "bad")
        short = s.removesuffix(".service")
        svc_rows += (f"<tr><td>{html.escape(short)}</td>"
                     f'<td class="{cls}">{html.escape(st)}</td></tr>')

    snap = snapshot()
    mic = snap["mic"]
    notif = snap["notif"]
    rows = [
        ("clock", local_now()),
        ("mic", f"{mic.get('mode', '?')} · rec={mic.get('recording')} · "
                f"always_on={mic.get('always_on')}"),
    ]
    # Live STT partials, only while ai-mic is publishing them.
    if snap["live"]:
        rows.append(("transcript", snap["live"][-160:]))
    rows += [
        ("notifications", f"{notif.get('count', 0)} · "
                          f"{notif.get('latest', '')[:60]} · "
                          f"dnd={notif.get('dnd')}"),
        ("battery", f"{snap['bat']}% ({snap['charging']})"),
        ("music", f"{snap['music_st']} · {snap['music_meta'][:60]}"),
        ("focus", snap["wintitle"][:80]),
        ("network", snap["net"][:60]),
        ("failed units", snap["failed"][:120] or "none"),
    ]
    now_rows = "".join(f"<tr><td>{html.escape(k)}</td>"
                       f"<td>{html.escape(str(v))}</td></tr>"
                       for k, v in rows)

    filt = "".join(f'<a href="/?source={html.escape(s)}">'
                   f"{html.escape(s)}</a>" for s in sources)

    ev_html = ""
    for e in recent:
        ev_html += (f'<div class="ev"><span class="ts">'
                    f"{html.escape(local_ts(e.get('ts', '')))}</span> "
                    f'<span class="src">[{html.escape(e.get("source", "?"))}'
                    f"/{html.escape(e.get('type', '?'))}]</span> "
                    f"{html.escape(e.get('summary', ''))}</div>")
    if not ev_html:
        ev_html = '<div class="ev">no events yet</div>'

    alive = "yes" if service_state("yore-watch.service") == "active" else "NO"
    return PAGE.format(css=CSS, alive=alive, n=len(evs), svcs=svc_rows,
                       now=now_rows, filters=filt, events=ev_html)


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        q = urllib.parse.urlparse(self.path).query
        src = urllib.parse.parse_qs(q).get("source", [""])[0]
        body = render(src).encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def main():
    port = int(sys.argv[1]) if len(sys.argv) > 1 else PORT
    srv = HTTPServer(("127.0.0.1", port), Handler)
    print(f"yore-dash on 127.0.0.1:{port}", flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    main()
