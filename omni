#!/usr/bin/env python3
import datetime
import json
import os
import subprocess
import sys

LOG = os.path.expanduser("~/.local/share/omni/events.jsonl")


def events(n=200):
    try:
        with open(LOG) as f:
            lines = f.readlines()[-n:]
    except OSError:
        return []
    out = []
    for l in lines:
        try:
            out.append(json.loads(l))
        except ValueError:
            pass
    return out


def cmd_status():
    evs = events(50)
    print(f"{len(evs)} recent events")
    for e in evs[-10:]:
        print(f"{e['ts'][11:19]} [{e['source']}] {e['summary']}")


def cmd_tail(n=20):
    for e in events(n):
        print(f"{e['ts']} [{e['source']}/{e['type']}] {e['summary']}")


def cmd_log(text):
    from omni_watch_helper import emit_standalone
    emit_standalone("manual", "note", text)


def cmd_ask(q):
    evs = events(200)
    ql = q.lower()

    def latest(source, type_=None):
        for e in reversed(evs):
            if e["source"] == source and (type_ is None or e["type"] == type_):
                return e
        return None

    if "music" in ql or "playing" in ql:
        e = latest("music")
        ans = e["summary"] if e else "No music activity logged."
    elif "error" in ql or "fail" in ql:
        fails = [e for e in evs if e["type"] == "failed"]
        ans = fails[-1]["summary"] if fails else "No failures logged."
    elif "battery" in ql:
        e = latest("battery")
        ans = e["summary"] if e else "No battery data."
    elif "window" in ql or "running" in ql or "open" in ql:
        e = latest("hyprland", "windows")
        ans = e["summary"] if e else "No window data."
    elif "notif" in ql:
        e = latest("notifications")
        ans = e["summary"] if e else "No notifications logged."
    elif "status" in ql or "summary" in ql or "going on" in ql:
        last_hour = [e for e in evs if e["ts"] > hour_ago()]
        top = {}
        for e in last_hour:
            top[e["source"]] = top.get(e["source"], 0) + 1
        bits = ", ".join(f"{k}: {v}" for k, v in sorted(top.items()))
        ans = f"{len(last_hour)} events in the last hour. {bits}." if last_hour else "Nothing logged in the last hour."
    else:
        ans = f"I logged {len(evs)} recent events. Ask about status, music, errors, battery, windows, or notifications."
    print(ans)


def hour_ago():
    return (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(hours=1)).isoformat()


def main():
    if len(sys.argv) < 2:
        print("usage: omni <ask|log|tail|status> [...]")
        sys.exit(1)
    c = sys.argv[1]
    if c == "ask":
        cmd_ask(" ".join(sys.argv[2:]))
    elif c == "log":
        cmd_log(" ".join(sys.argv[2:]))
    elif c == "tail":
        n = int(sys.argv[2]) if len(sys.argv) > 2 else 20
        cmd_tail(n)
    elif c == "status":
        cmd_status()
    else:
        print(f"unknown: {c}")
        sys.exit(1)


if __name__ == "__main__":
    main()
