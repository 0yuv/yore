#!/usr/bin/env python3
import datetime
import json
import os
import subprocess
import time

LOG_DIR = os.path.expanduser("~/.local/share/yore")
LOG = os.path.join(LOG_DIR, "events.jsonl")
# Global kill-switch: when this file exists, no events are written by any process.
LOGGING_OFF = os.path.join(LOG_DIR, "logging-off")


def logging_enabled():
    return not os.path.exists(LOGGING_OFF)

FAST = 5
MEDIUM = 15
SLOW = 60


def run(*args, timeout=3):
    try:
        out = subprocess.run(args, capture_output=True, text=True, timeout=timeout)
        return out.stdout.strip() if out.returncode == 0 else ""
    except Exception:
        return ""


def emit(source, type_, summary, details=None, meta=None):
    if not logging_enabled():
        return
    os.makedirs(LOG_DIR, exist_ok=True)
    rec = {
        "ts": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "source": source,
        "type": type_,
        "summary": summary,
        "details": details or {},
        "meta": meta or {},
    }
    with open(LOG, "a") as f:
        f.write(json.dumps(rec) + "\n")


def read_json(path):
    try:
        with open(path) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


seen = {}


def changed(key, val):
    if seen.get(key) != val:
        seen[key] = val
        return True
    return False


def fast():
    notif = read_json(os.path.expanduser("~/.cache/notif-state.json"))
    n = (notif.get("count", 0), notif.get("latest", ""))
    if changed("notif", n) and n[0]:
        emit("notifications", "update", f"{n[0]} notification(s), latest: {n[1][:80]}",
             {"count": n[0], "latest": n[1]})

    status = run("playerctl", "status")
    meta = run("playerctl", "metadata", "--format", "{{artist}} - {{title}}")
    if changed("music", (status, meta)) and status in ("Playing", "Paused"):
        emit("music", status.lower(), f"Music {status.lower()}: {meta[:80]}",
             {"status": status, "track": meta})

    awake = os.path.exists(os.path.expanduser("~/.local/state/hypr/indicators/stay-awake"))
    if changed("idle", awake):
        emit("idle", "toggle", f"Stay-awake {'on' if awake else 'off'}", {"stay_awake": awake})

    mic = read_json(os.path.expanduser("~/.cache/ai-mic-state.json"))
    m = (mic.get("mode"), mic.get("recording"), mic.get("always_on"))
    if changed("mic", m):
        emit("mic", "state", f"Mic: mode={m[0]} recording={m[1]} always_on={m[2]}",
             {"mode": m[0], "recording": m[1], "always_on": m[2]})

    ws = run("hyprctl", "activeworkspace", "-j")
    win = run("hyprctl", "activewindow", "-j")
    try:
        wstitle = json.loads(ws).get("name", "") if ws else ""
        wintitle = json.loads(win).get("title", "")[:80] if win else ""
    except ValueError:
        wstitle, wintitle = "", ""
    if changed("focus", (wstitle, wintitle)) and wintitle:
        emit("hyprland", "focus", f"Focus: [{wstitle}] {wintitle}",
             {"workspace": wstitle, "window": wintitle})


def medium():
    failed = run("systemctl", "--user", "list-units", "--failed", "--no-legend")
    if changed("failed", failed) and failed:
        emit("systemd", "failed", f"Failed units: {failed[:160]}", {"raw": failed[:500]})

    sun = run("pgrep", "-a", "sunshine")
    if changed("sunshine", bool(sun)):
        emit("sunshine", "state", f"Sunshine {'running' if sun else 'stopped'}",
             {"running": bool(sun)})

    sync = run("systemctl", "is-active", "syncthing.service")
    if changed("syncthing", sync):
        emit("syncthing", "state", f"Syncthing {sync}", {"state": sync})

    net = run("nmcli", "-t", "-f", "NAME", "connection", "show", "--active")
    if changed("network", net):
        emit("network", "connections", f"Active connections: {net[:160]}", {"raw": net[:300]})

    bat = run("cat", "/sys/class/power_supply/BAT0/capacity")
    charging = run("cat", "/sys/class/power_supply/BAT0/status")
    if changed("battery", (bat, charging)) and bat:
        emit("battery", "level", f"Battery {bat}% ({charging.strip()})",
             {"capacity": bat, "status": charging.strip()})


def slow():
    top = run("ps", "aux", "--sort=-%mem")
    lines = [l[:120] for l in top.splitlines()[1:11] if l]
    if lines:
        emit("processes", "top", f"Top mem: {lines[0].split(None, 10)[-1][:60]}",
             {"top10": lines})

    clients = run("hyprctl", "clients", "-j")
    try:
        wins = json.loads(clients) if clients else []
        brave = sum(1 for w in wins if "brave" in w.get("class", "").lower())
        total = len(wins)
    except ValueError:
        total, brave = 0, 0
    if changed("windows", (total, brave)):
        emit("hyprland", "windows", f"{total} windows open ({brave} brave)",
             {"total": total, "brave": brave})


def main():
    t_fast = t_med = t_slow = 0.0
    while True:
        now = time.monotonic()
        if now - t_fast >= FAST:
            fast()
            t_fast = now
        if now - t_med >= MEDIUM:
            medium()
            t_med = now
        if now - t_slow >= SLOW:
            slow()
            t_slow = now
        time.sleep(1)


if __name__ == "__main__":
    main()
