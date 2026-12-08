#!/usr/bin/env python3
"""yore-watch: the senses. Change-triggered probes on three clock tiers write one
append-only event log. See docs/THESIS.md for why every data point is kept.

Each probe is gated by config (`~/.local/share/yore/watch.json`, `probes` map); a
probe that throws never kills the loop.
"""
import datetime
import json
import os
import subprocess
import time

LOG_DIR = os.path.expanduser("~/.local/share/yore")
LOG = os.path.join(LOG_DIR, "events.jsonl")
# Global kill-switch: when this file exists, no events are written by any process.
LOGGING_OFF = os.path.join(LOG_DIR, "logging-off")
CONFIG = os.path.join(LOG_DIR, "watch.json")

FAST = 5
MEDIUM = 15
SLOW = 60
DAILY = 86400


def logging_enabled():
    return not os.path.exists(LOGGING_OFF)


def config():
    try:
        with open(CONFIG) as f:
            cfg = json.load(f)
        return cfg if isinstance(cfg, dict) else {}
    except (OSError, ValueError):
        return {}


def probe_on(name):
    return (config().get("probes") or {}).get(name, True)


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


def read_file(path):
    try:
        with open(path) as f:
            return f.read().strip()
    except OSError:
        return ""


seen = {}


def changed(key, val):
    if seen.get(key) != val:
        seen[key] = val
        return True
    return False


def safe(fn):
    """Run one probe; swallow errors so one bad signal never stops the loop."""
    try:
        if probe_on(fn.__name__):
            fn()
    except Exception:
        pass


# ---------------------------------------------------------------- fast tier

def p_notifications():
    notif = read_json(os.path.expanduser("~/.cache/notif-state.json"))
    n = (notif.get("count", 0), notif.get("latest", ""))
    if changed("notif", n) and n[0]:
        emit("notifications", "update", f"{n[0]} notification(s), latest: {n[1][:80]}",
             {"count": n[0], "latest": n[1]})


def p_music():
    status = run("playerctl", "status")
    meta = run("playerctl", "metadata", "--format", "{{artist}} - {{title}}")
    if changed("music", (status, meta)) and status in ("Playing", "Paused"):
        emit("music", status.lower(), f"Music {status.lower()}: {meta[:80]}",
             {"status": status, "track": meta})


def p_idle():
    awake = os.path.exists(os.path.expanduser("~/.local/state/hypr/indicators/stay-awake"))
    if changed("idle", awake):
        emit("idle", "toggle", f"Stay-awake {'on' if awake else 'off'}", {"stay_awake": awake})


def p_mic():
    mic = read_json(os.path.expanduser("~/.cache/ai-mic-state.json"))
    m = (mic.get("mode"), mic.get("recording"), mic.get("always_on"))
    if changed("mic", m):
        emit("mic", "state", f"Mic: mode={m[0]} recording={m[1]} always_on={m[2]}",
             {"mode": m[0], "recording": m[1], "always_on": m[2]})


def p_focus():
    ws = run("hyprctl", "activeworkspace", "-j")
    win = run("hyprctl", "activewindow", "-j")
    try:
        wstitle = json.loads(ws).get("name", "") if ws else ""
        wintitle = json.loads(win).get("title", "")[:80] if win else ""
        klass = json.loads(win).get("class", "") if win else ""
    except ValueError:
        wstitle, wintitle, klass = "", "", ""
    if changed("focus", (wstitle, wintitle)) and (wintitle or wstitle):
        emit("hyprland", "focus", f"Focus: [{wstitle}] {wintitle}",
             {"workspace": wstitle, "window": wintitle, "class": klass})


def p_power_source():
    online = read_file("/sys/class/power_supply/AC/online") or read_file("/sys/class/power_supply/ACAD/online")
    if online not in ("0", "1"):
        return
    src = "ac" if online == "1" else "battery"
    if changed("power_source", src):
        emit("power", "source", f"Power source: {src}", {"source": src})


def p_network_ssid():
    out = run("nmcli", "-t", "-f", "IN-USE,SSID", "dev", "wifi")
    active = ""
    for line in out.splitlines():
        if line.startswith("*"):
            active = line.split(":", 1)[1] if ":" in line else line[1:]
            break
    if changed("ssid", active):
        emit("network", "wifi", f"Wi-Fi: {active or 'disconnected'}",
             {"ssid": active, "connected": bool(active)})


def p_bluetooth_devices():
    out = run("bluetoothctl", "devices", "Connected", timeout=4)
    names = [l.split("Device", 1)[-1].strip() for l in out.splitlines() if l.strip()]
    key = tuple(sorted(names))
    if changed("bt_dev", key):
        emit("bluetooth", "connected", f"Bluetooth: {', '.join(names) or 'none'}",
             {"devices": names})


def p_display():
    mons = run("hyprctl", "monitors", "-j")
    try:
        arr = json.loads(mons) if mons else []
        shape = tuple((m.get("name"), m.get("width"), m.get("height"), m.get("scale"))
                      for m in arr)
    except ValueError:
        shape = ()
    if shape and changed("display", shape):
        desc = ", ".join(f"{n} {w}x{h}@{s}" for n, w, h, s in shape)
        emit("display", "layout", f"Displays: {desc}", {"monitors": [list(t) for t in shape]})


def p_volume_brightness():
    vol = run("wpctl", "get-volume", "@DEFAULT_AUDIO_SINK@")
    volv = vol.split(" ")[1] if " " in vol else ""
    brt = (read_file("/sys/class/backlight/amdgpu_bl1/brightness")
           or read_file("/sys/class/backlight/amdgpu_bl0/brightness"))
    if changed("av", (volv, brt)) and (volv or brt):
        # metadata only (levels), never content
        emit("audio", "level", f"Volume {volv or '?'} brightness {brt or '?'}",
             {"volume": volv, "brightness": brt})


# ---------------------------------------------------------------- medium tier

def p_failed_units():
    failed = run("systemctl", "--user", "list-units", "--failed", "--no-legend")
    if changed("failed", failed) and failed:
        emit("systemd", "failed", f"Failed units: {failed[:160]}", {"raw": failed[:500]})


def p_sunshine():
    sun = run("pgrep", "-a", "sunshine")
    if changed("sunshine", bool(sun)):
        emit("sunshine", "state", f"Sunshine {'running' if sun else 'stopped'}",
             {"running": bool(sun)})


def p_syncthing():
    sync = run("systemctl", "is-active", "syncthing.service")
    if changed("syncthing", sync):
        emit("syncthing", "state", f"Syncthing {sync}", {"state": sync})


def p_battery():
    bat = run("cat", "/sys/class/power_supply/BAT0/capacity")
    charging = run("cat", "/sys/class/power_supply/BAT0/status")
    if changed("battery", (bat, charging)) and bat:
        emit("battery", "level", f"Battery {bat}% ({charging.strip()})",
             {"capacity": bat, "status": charging.strip()})


def p_wifi_signal():
    out = run("nmcli", "-t", "-f", "IN-USE,SIGNAL", "dev", "wifi")
    val = ""
    for line in out.splitlines():
        if line.startswith("*"):
            val = line.split(":", 1)[1] if ":" in line else ""
            break
    if val.isdigit() and changed("wifi_sig", int(val) // 10):
        emit("network", "signal", f"Wi-Fi signal {val}%", {"signal": int(val)})


def p_disk():
    out = run("df", "-h", "--output=pcent,avail", "/")
    lines = out.splitlines()
    val = " ".join(lines[1].split()) if len(lines) > 1 else ""
    if val and changed("disk", val.split()[0] if val else ""):
        emit("disk", "usage", f"Root disk {val}", {"df": val})


def p_memory():
    out = run("free", "-m")
    line = [l for l in out.splitlines() if l.lower().startswith("mem:")]
    if not line:
        return
    parts = line[0].split()
    total, avail = parts[1], parts[-1]
    if total.isdigit() and avail.isdigit() and changed("mem", int(avail) // 200):
        emit("memory", "usage", f"RAM {int(total) - int(avail)}/{total} MB used",
             {"total": total, "avail": avail})


def p_cpu_load():
    load = os.getloadavg()
    if changed("load", round(load[0])):
        emit("cpu", "load", f"Load {load[0]:.2f} {load[1]:.2f} {load[2]:.2f}",
             {"1m": load[0], "5m": load[1], "15m": load[2]})


def p_temperature():
    for hw in ("hwmon2", "hwmon1", "hwmon0"):
        t = read_file(f"/sys/class/hwmon/{hw}/temp1_input")
        if t.isdigit():
            c = int(t) / 1000.0
            if changed("temp", round(c)):
                emit("thermal", "temp", f"CPU {c:.0f}C", {"celsius": round(c, 1)})
            return


def p_top_cpu():
    out = run("ps", "aux", "--sort=-%cpu")
    procs = []
    for l in out.splitlines()[1:4]:
        f = l.split(None, 10)
        if len(f) >= 11:
            procs.append({"cpu": f[2], "cmd": f[10][:60]})
    if procs and changed("topcpu", procs[0]["cmd"]):
        emit("processes", "cpu", f"Top CPU: {procs[0]['cmd']} ({procs[0]['cpu']}%)",
             {"top3": procs})


def p_journal_errors():
    out = run("journalctl", "--user", "-p", "err", "-n", "5", "--no-pager", "-o", "cat", timeout=6)
    if changed("jerr", out) and out:
        emit("journal", "errors", f"Recent errors: {out.splitlines()[-1][:80]}",
             {"raw": out[:800]})


# ---------------------------------------------------------------- slow tier

def p_top_mem():
    out = run("ps", "aux", "--sort=-%mem")
    lines = [l[:120] for l in out.splitlines()[1:11] if l]
    if lines and changed("topmem", lines[0]):
        emit("processes", "top", f"Top mem: {lines[0].split(None, 10)[-1][:60]}",
             {"top10": lines})


def p_windows():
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


def p_git_activity():
    """New commits and dirty trees across ~/dev repos, read-only."""
    dev = os.path.expanduser("~/dev")
    try:
        repos = [d for d in os.listdir(dev) if os.path.isdir(os.path.join(dev, d, ".git"))]
    except OSError:
        return
    state, prev = {}, seen.get("git_prev") or {}
    for name in repos:
        path = os.path.join(dev, name)
        head = run("git", "-C", path, "rev-parse", "--short", "HEAD")
        dirty = bool(run("git", "-C", path, "status", "--porcelain"))
        state[name] = (head, dirty)
        if head and prev.get(name, ("", None))[0] not in ("", head):
            subj = run("git", "-C", path, "log", "-1", "--format=%s")
            if subj:
                emit("git", "commit", f"{name}: {subj[:100]}", {"repo": name, "subject": subj})
        if dirty and not (prev.get(name) or (None, False))[1]:
            emit("git", "dirty", f"{name}: uncommitted changes", {"repo": name})
    seen["git_prev"] = state
    seen["git"] = tuple((k, v[0]) for k, v in sorted(state.items()))


def p_doc_edits():
    """Newest edit in the knowledge dirs (vault, learn)."""
    for root in (os.path.expanduser("~/dev/portfolio/vault"),
                 os.path.expanduser("~/dev/portfolio/learn")):
        latest, path = 0, ""
        for dp, _, fns in os.walk(root):
            for fn in fns:
                if not fn.endswith(".md"):
                    continue
                fp = os.path.join(dp, fn)
                try:
                    m = os.stat(fp).st_mtime
                except OSError:
                    continue
                if m > latest:
                    latest, path = m, fp
        if path and changed("doc:" + root, round(latest)):
            emit("docs", "edit", f"Edited: {os.path.basename(path)}",
                 {"path": path, "mtime": round(latest)})


def p_backup_state():
    log = os.path.expanduser("~/.local/share/backup-sequence/last-run.log")
    tail = run("tail", "-1", log)
    if changed("backup", tail) and tail:
        emit("backup", "state", f"Backup: {tail[:100]}", {"tail": tail})


def p_syncthing_api():
    """Local Syncthing REST when available (read-only). Never touches the folder."""
    import re
    xml = read_file(os.path.expanduser("~/.local/state/syncthing/config.xml"))
    m = re.search(r"<apikey>([^<]+)</apikey>", xml) if "apikey" in xml else None
    if not m:
        return
    status = run("curl", "-sf", "-H", f"X-API-Key: {m.group(1)}",
                 "http://127.0.0.1:8384/rest/system/status", timeout=4)
    try:
        up = json.loads(status).get("uptime") if status else None
    except ValueError:
        up = None
    if isinstance(up, int) and changed("st_up", up // 300):
        emit("syncthing", "uptime", f"Syncthing up {up // 3600}h", {"uptime_s": up})


# ---------------------------------------------------------------- rollups

def write_rollup():
    """Daily digest from yesterday's events so a morning brief can read it.

    Raw events are never replaced; this is an additive, queryable summary.
    """
    if not config().get("rollups", True) or not logging_enabled():
        return
    try:
        with open(LOG) as f:
            lines = f.readlines()
    except OSError:
        return
    yesterday = (datetime.datetime.now(datetime.timezone.utc)
                 - datetime.timedelta(days=1)).date().isoformat()
    counts, notable, n = {}, [], 0
    for line in lines:
        try:
            e = json.loads(line)
        except ValueError:
            continue
        if not str(e.get("ts", "")).startswith(yesterday):
            continue
        n += 1
        s = e.get("source", "?")
        counts[s] = counts.get(s, 0) + 1
        if e.get("type") in ("commit", "failed", "source", "edit", "temp"):
            notable.append(f"{str(e.get('ts', ''))[11:16]} {s}: {e.get('summary', '')}")
    if n == 0:
        return
    out_dir = os.path.join(LOG_DIR, "rollups", yesterday[:7])
    os.makedirs(out_dir, exist_ok=True)
    md = [f"# {yesterday}", "", f"{n} events", ""]
    md += [f"- {s}: {c}" for s, c in sorted(counts.items(), key=lambda kv: -kv[1])]
    if notable:
        md += ["", "## Notable"] + [f"- {x}" for x in notable[-40:]]
    with open(os.path.join(out_dir, f"{yesterday}.md"), "w") as f:
        f.write("\n".join(md) + "\n")
    with open(os.path.join(out_dir, f"{yesterday}.json"), "w") as f:
        json.dump({"date": yesterday, "total": n, "counts": counts,
                   "notable": notable[-100:]}, f, indent=2)


FAST_PROBES = (p_notifications, p_music, p_idle, p_mic, p_focus, p_power_source,
               p_network_ssid, p_bluetooth_devices, p_display, p_volume_brightness)
MEDIUM_PROBES = (p_failed_units, p_sunshine, p_syncthing, p_battery, p_wifi_signal,
                 p_disk, p_memory, p_cpu_load, p_temperature, p_top_cpu, p_journal_errors)
SLOW_PROBES = (p_top_mem, p_windows, p_git_activity, p_doc_edits, p_backup_state,
               p_syncthing_api)


def main():
    t_fast = t_med = t_slow = t_daily = 0.0
    while True:
        now = time.monotonic()
        if now - t_fast >= FAST:
            for fn in FAST_PROBES:
                safe(fn)
            t_fast = now
        if now - t_med >= MEDIUM:
            for fn in MEDIUM_PROBES:
                safe(fn)
            t_med = now
        if now - t_slow >= SLOW:
            for fn in SLOW_PROBES:
                safe(fn)
            t_slow = now
        if now - t_daily >= DAILY or t_daily == 0.0:
            try:
                write_rollup()
            except Exception:
                pass
            t_daily = now
        time.sleep(1)


if __name__ == "__main__":
    main()
