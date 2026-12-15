"""yore voice: event ingestion, state, speech queue, and status."""
import fcntl
import json
import os
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

HOME = Path.home()
DIR = Path(os.path.realpath(__file__)).parent
STATE_DIR = HOME / ".local/share/yore/voice"
INBOX = STATE_DIR / "inbox.jsonl"
CTL = STATE_DIR / "ctl.jsonl"
STATE_F = STATE_DIR / "state.json"
OFFSETS_F = STATE_DIR / "offsets.json"
HISTORY = STATE_DIR / "history.jsonl"
BAR = STATE_DIR / "bar.json"
CONFIG_F = DIR / "config.json"
YORE_DIR = Path(os.path.realpath(__file__)).parent.parent  # repo root

WAYBAR_SIGNAL = "RTMIN+7"


def say_bin():
    p = HOME / "bin/yore-say"
    return str(p) if p.exists() else (shutil.which("yore-say") or "say")


def now_iso():
    return time.strftime("%Y-%m-%dT%H:%M:%S%z")


def load_json(path, default):
    try:
        with open(path) as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def announce_enabled():
    cfg = load_json(CONFIG_F, {})
    return cfg.get("announce", True) if isinstance(cfg, dict) else True


def summarize_mode():
    # "confirm" (default): announce and wait for a yes/no.
    # "auto": speak the short brief as soon as a turn finishes.
    cfg = load_json(CONFIG_F, {})
    if not isinstance(cfg, dict):
        return "confirm"
    mode = cfg.get("mode", "confirm")
    return mode if mode in ("auto", "confirm") else "confirm"


def atomic_write_json(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    with open(tmp, "w") as f:
        json.dump(obj, f)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def append_locked(path, rec):
    path.parent.mkdir(parents=True, exist_ok=True)
    line = json.dumps(rec) + "\n"
    with open(path, "a") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        f.write(line)
        f.flush()
        os.fsync(f.fileno())
        fcntl.flock(f, fcntl.LOCK_UN)


def send_ctl(action):
    action.setdefault("ts", now_iso())
    append_locked(CTL, action)


def default_state():
    return {"muted": False, "seq": 0, "sessions": {}, "pending": []}


def load_state():
    s = load_json(STATE_F, None)
    if not isinstance(s, dict):
        s = default_state()
    base = default_state()
    base.update(s)
    return base


def _offset_current(path):
    try:
        return path.stat().st_size
    except OSError:
        return 0


def load_offsets():
    o = load_json(OFFSETS_F, None)
    if not isinstance(o, dict):
        return {"inbox": _offset_current(INBOX), "ctl": _offset_current(CTL)}
    return {"inbox": o.get("inbox", 0), "ctl": o.get("ctl", 0)}


def read_new(path, offset):
    try:
        size = path.stat().st_size
    except OSError:
        return offset, []
    if size < offset:
        offset = 0
    if size == offset:
        return offset, []
    with open(path, "rb") as f:
        f.seek(offset)
        chunk = f.read()
    last_nl = chunk.rfind(b"\n")
    if last_nl == -1:
        return offset, []
    complete = chunk[:last_nl]
    new_offset = offset + last_nl + 1
    out = []
    for raw in complete.split(b"\n"):
        if not raw.strip():
            continue
        try:
            out.append(json.loads(raw))
        except ValueError:
            continue
    return new_offset, out


def last_assistant_text(transcript_path, retries=6, delay=0.25):
    best = ""
    for attempt in range(retries):
        try:
            with open(transcript_path) as f:
                lines = f.readlines()
        except OSError:
            time.sleep(delay)
            continue
        for raw in reversed(lines):
            try:
                d = json.loads(raw)
            except ValueError:
                continue
            if d.get("type") != "message":
                continue
            msg = d.get("message") or {}
            if msg.get("role") != "assistant":
                continue
            blocks = msg.get("content")
            texts = []
            if isinstance(blocks, list):
                for b in blocks:
                    if isinstance(b, dict) and b.get("type") == "text" and b.get("text"):
                        texts.append(b["text"])
            elif isinstance(blocks, str):
                texts.append(blocks)
            text = "\n".join(texts).strip()
            if text:
                return text
        best = best or ""
        if attempt < retries - 1:
            time.sleep(delay)
    return best


def strip_markup(s):
    import re
    s = re.sub(r"```.*?```", "", s, flags=re.S)
    s = re.sub(r"`([^`]*)`", r"\1", s)
    s = re.sub(r"^#{1,6}\s*", "", s, flags=re.M)
    s = re.sub(r"[*_]{1,3}", "", s)
    s = re.sub(r"^\s*[-*+]\s+", "", s, flags=re.M)
    s = re.sub(r"^\s*\d+\.\s+", "", s, flags=re.M)
    s = re.sub(r"\[(.*?)\]\((.*?)\)", r"\1", s)
    s = re.sub(r"<[^>]+>", "", s)
    s = re.sub(r"\s+", " ", s)
    return s.strip()


def excerpt(text, max_sentences=2, cap=420):
    import re
    cleaned = strip_markup(text or "")
    if not cleaned:
        return ""
    parts = re.split(r"(?<=[.!?])\s+", cleaned)
    out = ""
    picked = 0
    for part in parts:
        part = part.strip()
        if not part:
            continue
        if picked and len(out) + len(part) > cap:
            break
        out = (out + " " + part).strip() if out else part
        picked += 1
        if picked >= max_sentences:
            break
    if len(out) > cap:
        out = out[:cap].rsplit(" ", 1)[0] + "."
    return out


class Speaker:
    def __init__(self, state):
        self.state = state
        self.items = []
        self.cv = threading.Condition()
        self.proc = None
        self.pgid = None
        threading.Thread(target=self._run, daemon=True).start()

    def put(self, kind, text, force=False):
        text = (text or "").strip()
        if not text:
            return
        with self.cv:
            if kind == "announce":
                queued = [i for i in self.items if i[0] == "announce"]
                if len(queued) >= 2:
                    self.items = [i for i in self.items if i[0] != "announce"]
                    text = f"Several agent sessions finished. {text}"
            self.items.append((kind, text, force))
            self.cv.notify()

    def stop(self):
        """Clear queued speech and interrupt the current utterance (barge-in)."""
        import signal as _sig
        with self.cv:
            self.items.clear()
            proc, pgid = self.proc, self.pgid
        if proc is not None and proc.poll() is None:
            try:
                if pgid:
                    os.killpg(pgid, _sig.SIGTERM)
                else:
                    proc.terminate()
            except (ProcessLookupError, PermissionError):
                try:
                    proc.terminate()
                except Exception:
                    pass
            try:
                proc.wait(timeout=3)
            except Exception:
                try:
                    if pgid:
                        os.killpg(pgid, _sig.SIGKILL)
                    else:
                        proc.kill()
                except Exception:
                    pass

    def _run(self):
        while True:
            with self.cv:
                while not self.items:
                    self.cv.wait()
                kind, text, force = self.items.pop(0)
            if not force and self.state.get("muted"):
                continue
            proc = None
            try:
                proc = subprocess.Popen(
                    [say_bin()],
                    stdin=subprocess.PIPE,
                    text=True,
                    start_new_session=True,
                )
                with self.cv:
                    self.proc, self.pgid = proc, proc.pid
                try:
                    proc.communicate(input=text, timeout=180)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.communicate()
            except Exception:
                pass
            finally:
                with self.cv:
                    if self.proc is proc:
                        self.proc, self.pgid = None, None


def emit_yore(type_, summary, details=None):
    try:
        if str(YORE_DIR) not in sys.path:
            sys.path.insert(0, str(YORE_DIR))
        from yore_watch_helper import emit_standalone
        emit_standalone("voice", type_, summary, details or {})
    except Exception:
        pass


def bar_payload(state):
    pending = state.get("pending") or []
    sessions = state.get("sessions") or {}
    working = [s for s in sessions.values() if s.get("active")]
    muted = state.get("muted")
    if muted:
        text, cls = "yore ✕", "muted"
    elif pending:
        text, cls = f"yore {len(pending)}✓", "pending"
    elif working:
        text, cls = "yore …", "working"
    else:
        text, cls = "yore", "idle"
    tip = []
    for p in pending[-5:]:
        tip.append(f"pending: {p.get('project', '?')} ({p.get('ts', '')[11:16]})")
    for s in working:
        tip.append(f"working: {s.get('project', '?')}")
    if muted:
        tip.append("voice muted")
    if not tip:
        tip.append("no agent activity")
    tip.append("right-click: toggle alerts")
    return {"text": text, "tooltip": "\n".join(tip), "class": cls}


def write_bar(state):
    payload = bar_payload(state)
    try:
        atomic_write_json(BAR, payload)
    except OSError:
        return
    pk = shutil.which("pkill") or "/run/current-system/sw/bin/pkill"
    try:
        subprocess.run([pk, f"-{WAYBAR_SIGNAL}", "waybar"], timeout=2, check=False)
    except Exception:
        pass


def status_text(state):
    sessions = state.get("sessions") or {}
    working = [s for s in sessions.values() if s.get("active")]
    pending = state.get("pending") or []
    bits = []
    if working:
        names = sorted({s.get("project", "?") for s in working})
        n = len(working)
        bits.append(f"{n} agent session{'s' if n != 1 else ''} working in {', '.join(names)}")
    if pending:
        names = sorted({p.get("project", "?") for p in pending})
        n = len(pending)
        bits.append(f"{n} response{'s' if n != 1 else ''} finished and waiting for a summary: {', '.join(names)}")
    if not bits:
        bits.append("No agent activity right now")
    if state.get("muted"):
        bits.append("voice is muted")
    return ". ".join(bits).strip() + "."


def pick_pending(state, target):
    pending = state.get("pending") or []
    if not pending:
        return None
    if target in (None, "", "latest"):
        return pending[-1]
    for p in pending:
        if str(p.get("id")) == str(target) or p.get("session_id") == target:
            return p
    return None


def _trim_history():
    try:
        with open(HISTORY) as f:
            lines = f.readlines()[-50:]
        with open(HISTORY, "w") as f:
            f.writelines(lines)
    except OSError:
        pass


def do_summarize(state, speaker, target, announce_lead=True):
    import summarizer
    p = pick_pending(state, target)
    if not p:
        speaker.put("line", "Nothing is pending, so there is nothing to summarize.")
        return
    project = p.get("project") or "your project"
    text = p.get("text") or ""
    if not text:
        text = last_assistant_text(p.get("transcript_path") or "")
    if announce_lead:
        speaker.put("line", f"Summarizing the response from {project}.")
    try:
        summary = summarizer.summarize(text, project)
    except Exception as exc:
        summary = excerpt(text)
        if not summary:
            summary = f"The response in {project} is ready, but the summary service is unavailable."
        print(f"yore-voice: summarize failed: {exc}", file=sys.stderr)
    speaker.put("summary", summary)
    append_locked(HISTORY, {
        "ts": now_iso(), "project": project, "session_id": p.get("session_id"),
        "summary": summary, "text": text[:20000],
    })
    _trim_history()
    state["pending"] = [x for x in state["pending"] if x.get("id") != p.get("id")]
    emit_yore("summarized", f"summarized {project}", {"session_id": p.get("session_id")})


def do_dismiss(state, speaker, target):
    p = pick_pending(state, target)
    if not p:
        speaker.put("line", "Nothing pending to dismiss.")
        return
    state["pending"] = [x for x in state["pending"] if x.get("id") != p.get("id")]
    speaker.put("line", "Dismissed.")
    emit_yore("dismissed", f"dismissed {p.get('project', '?')}", {"session_id": p.get("session_id")})


CHAT = STATE_DIR / "chat.jsonl"
CHAT_SYSTEM = (
    "You are yore, a quiet spoken voice assistant on the user's Linux desktop. "
    "Answer in plain spoken English, no markdown, no code blocks, no bullet lists unless asked. "
    "Be concise: one to three sentences for chat, a little more only when the task needs it. "
    "A live desktop status snapshot (battery, wifi, focused window, recent failures) is provided as "
    "context; use it for status questions and say when something is unknown. Never reveal keys or secrets. "
    "Real system changes go through the confirmed hands/agent path, not voice alone."
)


def _load_chat_messages(limit=10):
    try:
        lines = CHAT.read_text().splitlines()[-(limit * 2):]
    except OSError:
        return []
    out = []
    for line in lines:
        try:
            rec = json.loads(line)
        except ValueError:
            continue
        role = rec.get("role")
        content = (rec.get("content") or "").strip()
        if role in ("user", "assistant") and content:
            out.append({"role": role, "content": content})
    return out[-(limit * 2):]


def _append_chat(role, content):
    content = (content or "").strip()
    if not content:
        return
    append_locked(CHAT, {"ts": now_iso(), "role": role, "content": content})
    try:
        lines = CHAT.read_text().splitlines()
        if len(lines) > 120:
            CHAT.write_text("\n".join(lines[-100:]) + "\n")
    except OSError:
        pass


def do_chat(state, speaker, text):
    text = (text or "").strip()
    if not text:
        return
    _append_chat("user", text)
    messages = [{"role": "system", "content": CHAT_SYSTEM}]
    try:
        messages.append({"role": "system", "content": "Desktop status: " + compose_brief()})
    except Exception:
        pass
    messages.extend(_load_chat_messages())
    try:
        import summarizer
        reply = summarizer.chat(messages)
    except Exception as exc:
        print(f"yore-voice: chat failed: {exc}", file=sys.stderr)
        reply = ("My model key is missing or the provider is unavailable. "
                 "Add an OpenRouter key to ~/.config/yore/openrouter.key and restart yore-voice.")
    reply = (reply or "").strip() or "I did not get a reply from the model."
    _append_chat("assistant", reply)
    speaker.put("chat", reply)
    emit_yore("chat", text[:120], {"reply": reply[:200]})


def parse_intent(text):
    t = (text or "").lower().strip()
    if not t:
        return "unknown"
    if "unmute" in t or "un-mute" in t or "unmuted" in t:
        return "unmute"
    if "mute" in t:
        return "mute"
    if any(k in t for k in ("again", "repeat", "say that")):
        return "reread"
    yes = any(k in t for k in ("yes", "yeah", "yep", "sure", "go ahead", "summar", "tell me", "okay", "ok ", "do it", "please", "read it", "let's hear", "lets hear"))
    no = any(k in t for k in ("no ", "nope", "skip", "dismiss", "cancel", "never mind", "not now", "later"))
    status = any(k in t for k in ("status", "going on", "what happened", "where are", "update", "busy", "working", "what's up", "whats up"))
    if no and not yes:
        return "dismiss"
    if status and not yes:
        return "speak_status"
    if yes:
        return "summarize"
    return "unknown"


def last_summary():
    rec = None
    for raw in load_json_lines(HISTORY):
        rec = raw
    return rec


def load_json_lines(path):
    try:
        with open(path) as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    yield json.loads(line)
                except ValueError:
                    continue
    except OSError:
        return


def handle_ctl(state, speaker, a):
    kind = a.get("action")
    if kind == "stop_speaking":
        speaker.stop()
        return
    if kind == "summarize":
        do_summarize(state, speaker, a.get("target"))
    elif kind == "dismiss":
        do_dismiss(state, speaker, a.get("target"))
    elif kind == "speak_status":
        speaker.put("line", status_text(state))
    elif kind == "mute":
        state["muted"] = True
    elif kind == "unmute":
        state["muted"] = False
        speaker.put("line", "Listening.", force=True)
    elif kind == "toggle_mute":
        state["muted"] = not state.get("muted")
        if not state["muted"]:
            speaker.put("line", "Alerts on.", force=True)
    elif kind == "voice":
        intent = parse_intent(a.get("text", ""))
        if intent == "summarize":
            do_summarize(state, speaker, "latest")
        elif intent == "dismiss":
            do_dismiss(state, speaker, "latest")
        elif intent == "speak_status":
            speaker.put("line", status_text(state))
        elif intent == "mute":
            state["muted"] = True
        elif intent == "unmute":
            state["muted"] = False
            speaker.put("line", "Listening.", force=True)
        elif intent == "reread":
            rec = last_summary()
            speaker.put("summary", rec["summary"] if rec else "I have not read a summary yet.")
        else:
            do_chat(state, speaker, a.get("text", ""))


def handle_event(state, speaker, ev):
    name = ev.get("event")
    sid = ev.get("session_id") or ""
    project = ev.get("project") or "?"
    cwd = ev.get("cwd") or ""
    sessions = state.setdefault("sessions", {})
    if name == "session_start":
        sessions[sid] = {"project": project, "cwd": cwd, "active": False, "last_ts": ev.get("ts")}
        emit_yore("session", f"{ev.get('runtime', 'agent')} session in {project}", {"session_id": sid, "runtime": ev.get("runtime", "agent")})
    elif name == "tool_use":
        s = sessions.setdefault(sid, {"project": project, "cwd": cwd, "active": False})
        if not s.get("active"):
            s["active"] = True
            s["last_ts"] = ev.get("ts")
            emit_yore("working", f"{ev.get('runtime', 'agent')} working in {project}", {"session_id": sid, "runtime": ev.get("runtime", "agent")})
    elif name == "turn_end":
        s = sessions.setdefault(sid, {"project": project, "cwd": cwd, "active": False})
        s["active"] = False
        last_ts = s.get("turn_end_ts")
        s["last_ts"] = ev.get("ts")
        ts = ev.get("ts") or now_iso()
        try:
            import datetime
            prev = datetime.datetime.fromisoformat(last_ts) if last_ts else None
            cur = datetime.datetime.fromisoformat(ts)
            if prev and cur.tzinfo and prev.tzinfo and (cur - prev).total_seconds() < 2:
                return
        except Exception:
            pass
        s["turn_end_ts"] = ts
        text = last_assistant_text(ev.get("transcript_path") or "")
        state["seq"] = int(state.get("seq", 0)) + 1
        rec = {
            "id": state["seq"], "session_id": sid, "project": project, "cwd": cwd,
            "transcript_path": ev.get("transcript_path"), "ts": ts, "text": text,
        }
        state.setdefault("pending", []).append(rec)
        state["pending"] = state["pending"][-20:]
        emit_yore("turn_end", f"{ev.get('runtime', 'agent')} finished in {project}", {"session_id": sid, "pending": len(state["pending"]), "runtime": ev.get("runtime", "agent")})
        if text and announce_enabled():
            if summarize_mode() == "auto":
                # Speak the brief immediately. While muted, keep it pending
                # (silent, no API spend) so the Waybar menu can replay it.
                if not state.get("muted"):
                    do_summarize(state, speaker, rec["id"], announce_lead=False)
            else:
                speaker.put("announce", f"{project} finished. Want a summary?")


def cmd_hook(runtime="agent"):
    """Hook adapter. Any agent runtime pipes its event JSON here; the runtime
    name labels the session so the daemon stays generic."""
    raw = ""
    try:
        raw = sys.stdin.read()
        payload = json.loads(raw) if raw.strip() else {}
    except Exception:
        payload = {}
    ev = payload.get("hook_event_name", "")
    name = {"SessionStart": "session_start", "PreToolUse": "tool_use", "Stop": "turn_end"}.get(ev)
    if not name:
        return
    cwd = payload.get("cwd") or ""
    rec = {
        "ts": now_iso(),
        "event": name,
        "session_id": payload.get("session_id", ""),
        "transcript_path": payload.get("transcript_path", ""),
        "cwd": cwd,
        "runtime": runtime,
        "project": os.path.basename(cwd.rstrip("/")) or "?",
    }
    try:
        append_locked(INBOX, rec)
    except Exception:
        pass


def compose_brief():
    """Rule-based status from the event log, shared by the periodic brief."""
    evs = []
    log = HOME / ".local/share/yore/events.jsonl"
    try:
        with open(log) as f:
            for line in f.readlines()[-400:]:
                try:
                    evs.append(json.loads(line))
                except ValueError:
                    continue
    except OSError:
        pass

    def latest(src, typ=None):
        for e in reversed(evs):
            if e.get("source") == src and (typ is None or e.get("type") == typ):
                return e
        return None

    parts = []
    b = latest("battery")
    if b:
        parts.append(str(b.get("summary", "")).replace("Battery ", "battery "))
    n = latest("network", "wifi")
    if n:
        parts.append("wifi " + ("up" if (n.get("details") or {}).get("connected") else "down"))
    f = latest("hyprland", "focus")
    if f and (f.get("details") or {}).get("class"):
        parts.append("focused on " + str(f["details"]["class"])[:24])
    if any(e.get("type") == "failed" for e in evs):
        parts.append("a failed service needs a look")
    return ("Right now: " + ", ".join(parts) + ".") if parts else "Quiet right now."


def brief_due(state, cfg):
    """Morning brief on first turn after a date change; hourly if enabled."""
    import datetime
    now = datetime.datetime.now()
    kind = None
    if cfg.get("brief_morning", True):
        if state.get("last_brief_day") != now.date().isoformat():
            kind = "morning"
            state["last_brief_day"] = now.date().isoformat()
    if cfg.get("brief_hourly", False):
        last = state.get("last_brief_hour", 0)
        if now.timestamp() - last >= 3600:
            kind = kind or "hourly"
            state["last_brief_hour"] = now.timestamp()
    return kind


def run_daemon():
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    for p in (INBOX, CTL, HISTORY):
        p.touch(exist_ok=True)
    state = load_state()
    offsets = load_offsets()
    atomic_write_json(OFFSETS_F, offsets)
    speaker = Speaker(state)
    last_state = ""
    last_bar = ""
    last_offsets = dict(offsets)
    write_bar(state)
    while True:
        changed = False
        offsets["inbox"], evs = read_new(INBOX, offsets["inbox"])
        for ev in evs:
            changed = True
            try:
                handle_event(state, speaker, ev)
            except Exception as exc:
                print(f"yore-voice: event error: {exc}", file=sys.stderr)
        offsets["ctl"], cmds = read_new(CTL, offsets["ctl"])
        for a in cmds:
            changed = True
            try:
                handle_ctl(state, speaker, a)
            except Exception as exc:
                print(f"yore-voice: ctl error: {exc}", file=sys.stderr)
        if offsets != last_offsets:
            atomic_write_json(OFFSETS_F, offsets)
            last_offsets = dict(offsets)
        cur_state = json.dumps(state, sort_keys=True, default=str)
        if changed or cur_state != last_state:
            atomic_write_json(STATE_F, state)
            last_state = cur_state
        cfg = load_json(CONFIG_F, {})
        kind = brief_due(state, cfg if isinstance(cfg, dict) else {})
        if kind and not state.get("muted"):
            changed = True
            speaker.put("line", compose_brief(), force=False)
        payload = bar_payload(state)
        cur_bar = json.dumps(payload, sort_keys=True)
        if cur_bar != last_bar:
            last_bar = cur_bar
            write_bar(state)
        time.sleep(0.5)
