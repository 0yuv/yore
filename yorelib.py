"""yorelib: pure, stdlib-only data layer for yore and its TUI.

Everything here is importable without Textual so it unit-tests with plain python3.
The TUI (yore-tui.py) is a thin view over these functions.
"""
from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path

DATA_DIR = Path(os.environ.get("YORE_DATA_DIR", str(Path.home() / ".local/share/yore")))
EVENTS = DATA_DIR / "events.jsonl"
VOICE_DIR = DATA_DIR / "voice"
HANDS_DIR = DATA_DIR / "hands"
CONFIG_F = Path(os.environ.get("YORE_CONFIG_DIR", str(Path.home() / ".config/yore"))) / "config.json"


# ---------------------------------------------------------------- events

def read_events(path: Path = EVENTS, tail: int | None = None) -> list[dict]:
    """Return event records newest-last. Malformed lines are skipped, never fatal."""
    try:
        with open(path) as f:
            lines = f.readlines()
    except OSError:
        return []
    if tail is not None:
        lines = lines[-tail:]
    out = []
    for line in lines:
        line = line.strip()
        if not line:
            continue
        try:
            rec = json.loads(line)
        except ValueError:
            continue
        if isinstance(rec, dict) and "summary" in rec:
            out.append(rec)
    return out


def filter_events(events, source=None, query=None):
    """Filter by exact source and/or a case-insensitive substring over source+summary."""
    q = (query or "").lower().strip()
    for e in events:
        if source and source != "all" and e.get("source") != source:
            continue
        if q and q not in (str(e.get("summary", "")) + str(e.get("source", ""))).lower():
            continue
        yield e


def event_sources(events) -> list[str]:
    return sorted({str(e.get("source", "")) for e in events if e.get("source")})


def format_event(e: dict) -> str:
    ts = str(e.get("ts", ""))
    stamp = ts[5:19].replace("T", " ") if len(ts) >= 19 else ts
    return f"{stamp}  {e.get('source', '?'):<12} {e.get('summary', '')}"


def source_counts(events) -> dict[str, int]:
    counts: dict[str, int] = {}
    for e in events:
        s = str(e.get("source", "?"))
        counts[s] = counts.get(s, 0) + 1
    return dict(sorted(counts.items(), key=lambda kv: -kv[1]))


# ---------------------------------------------------------------- voice state

def read_json(path: Path, default):
    try:
        with open(path) as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def voice_state() -> dict:
    s = read_json(VOICE_DIR / "state.json", {})
    if not isinstance(s, dict):
        s = {}
    s.setdefault("muted", False)
    s.setdefault("pending", [])
    s.setdefault("sessions", {})
    return s


def pending_items() -> list[dict]:
    return [p for p in (voice_state().get("pending") or []) if isinstance(p, dict)]


def summary_history(limit: int = 20) -> list[dict]:
    try:
        with open(VOICE_DIR / "history.jsonl") as f:
            lines = f.readlines()[-limit:]
    except OSError:
        return []
    out = []
    for line in lines:
        try:
            rec = json.loads(line)
        except ValueError:
            continue
        if isinstance(rec, dict):
            out.append(rec)
    return out


def config() -> dict:
    cfg = read_json(CONFIG_F, {})
    return cfg if isinstance(cfg, dict) else {}


def brief(events=None) -> str:
    """Rule-based status line from the recent event window. No model, no key."""
    evs = events if events is not None else read_events(tail=400)

    def latest(source, type_=None):
        for e in reversed(evs):
            if e.get("source") == source and (type_ is None or e.get("type") == type_):
                return e
        return None

    parts = []
    bat = latest("battery")
    if bat:
        parts.append(str(bat.get("summary", "")).replace("Battery ", "battery "))
    pwr = latest("power")
    if pwr and "battery" in str(pwr.get("summary", "")).lower():
        parts.append("on battery")
    net = latest("network", "wifi")
    if net:
        parts.append("wifi " + ("up" if (net.get("details") or {}).get("connected") else "down"))
    focus = latest("hyprland", "focus")
    if focus and (focus.get("details") or {}).get("class"):
        parts.append("focused on " + str(focus["details"]["class"])[:24])
    fails = [e for e in evs if e.get("type") == "failed"]
    if fails:
        parts.append("a failed service needs a look")
    return ("Right now: " + ", ".join(parts) + ".") if parts else "Nothing notable in the recent record."


def alerts_on() -> bool:
    """Alerts are on when not muted and announce is enabled."""
    return (not voice_state().get("muted")) and bool(config().get("announce", True))


# ---------------------------------------------------------------- hands

def hands_sessions() -> list[dict]:
    """Recent headless task sessions, newest first."""
    out = []
    try:
        entries = list(HANDS_DIR.glob("*.session"))
    except OSError:
        return []
    for p in entries:
        try:
            mtime = p.stat().st_mtime
        except OSError:
            continue
        out.append({
            "slug": p.stem,
            "session_id": (p.read_text().strip() or "")[:12],
            "mtime": mtime,
        })
    out.sort(key=lambda d: -d["mtime"])
    return out


def human_age(ts: float | str | None) -> str:
    """'3m', '2h', '5d' from an epoch or ISO timestamp. Blank when unknown."""
    if ts is None:
        return ""
    try:
        if isinstance(ts, str):
            dt = datetime.fromisoformat(ts)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            secs = (datetime.now(timezone.utc) - dt).total_seconds()
        else:
            secs = datetime.now().timestamp() - ts
    except (ValueError, TypeError):
        return ""
    secs = max(0, int(round(secs)))
    if secs < 60:
        return f"{secs}s"
    if secs < 3600:
        return f"{secs // 60}m"
    if secs < 86400:
        return f"{secs // 3600}h"
    return f"{secs // 86400}d"


# ---------------------------------------------------------------- services

_WATCH_DESC = "yore-watch (senses: desktop event observer)"


def service_status(run=os.system) -> dict:
    """Best-effort service state without importing dbus.

    Returns {'watch': 'active'|'inactive'|'unknown', 'voice': ...}.
    Uses `systemctl --user is-active`, which prints one word and exits 0/3/4.
    """
    import subprocess

    def q(unit: str) -> str:
        try:
            r = subprocess.run(
                ["systemctl", "--user", "is-active", unit],
                capture_output=True, text=True, timeout=3,
            )
            return (r.stdout or "").strip() or "unknown"
        except Exception:
            return "unknown"

    return {"watch": q("yore-watch"), "voice": q("yore-voice")}
