"""Tests for the yore-watch probes and the brief composer (stdlib only)."""
import importlib.util
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def _load(name, filename):
    import importlib.machinery
    path = ROOT / filename
    loader = importlib.machinery.SourceFileLoader(name, str(path))
    spec = importlib.util.spec_from_loader(name, loader)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    loader.exec_module(mod)
    return mod


def test_watch_module_imports_and_has_all_probes():
    w = _load("yore_watch_mod", "yore-watch.py")
    total = len(w.FAST_PROBES) + len(w.MEDIUM_PROBES) + len(w.SLOW_PROBES)
    assert total >= 25
    for fn in w.FAST_PROBES + w.MEDIUM_PROBES + w.SLOW_PROBES:
        assert callable(fn)


def test_changed_only_fires_once_per_value():
    w = _load("yore_watch_mod2", "yore-watch.py")
    assert w.changed("k", 1) is True
    assert w.changed("k", 1) is False
    assert w.changed("k", 2) is True


def test_probe_gate_respects_config(tmp_path, monkeypatch):
    w = _load("yore_watch_mod3", "yore-watch.py")
    cfg = tmp_path / "watch.json"
    cfg.write_text(json.dumps({"probes": {"p_music": False}}))
    monkeypatch.setattr(w, "CONFIG", str(cfg))
    assert w.probe_on("p_music") is False
    assert w.probe_on("p_battery") is True  # unspecified -> on


def test_emit_respects_kill_switch(tmp_path, monkeypatch):
    w = _load("yore_watch_mod4", "yore-watch.py")
    monkeypatch.setattr(w, "LOG_DIR", str(tmp_path))
    monkeypatch.setattr(w, "LOG", str(tmp_path / "events.jsonl"))
    monkeypatch.setattr(w, "LOGGING_OFF", str(tmp_path / "logging-off"))

    w.emit("test", "x", "hello")
    assert (tmp_path / "events.jsonl").exists()
    (tmp_path / "events.jsonl").write_text("")

    (tmp_path / "logging-off").write_text("")
    w.emit("test", "x", "should not appear")
    assert (tmp_path / "events.jsonl").read_text() == ""


def test_write_rollup_produces_digest(tmp_path, monkeypatch):
    w = _load("yore_watch_mod5", "yore-watch.py")
    import datetime
    log = tmp_path / "events.jsonl"
    monkeypatch.setattr(w, "LOG_DIR", str(tmp_path))
    monkeypatch.setattr(w, "LOG", str(log))
    monkeypatch.setattr(w, "LOGGING_OFF", str(tmp_path / "off"))
    monkeypatch.setattr(w, "CONFIG", str(tmp_path / "watch.json"))

    y = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=1)).date().isoformat()
    rec = {"ts": y + "T10:00:00+00:00", "source": "git", "type": "commit",
           "summary": "repo: hi", "details": {}, "meta": {}}
    log.write_text(json.dumps(rec) + "\n")
    w.write_rollup()
    md = tmp_path / "rollups" / y[:7] / f"{y}.md"
    assert md.exists()
    text = md.read_text()
    assert y in text and "git: 1" in text


def test_brief_composes_from_events(tmp_path, monkeypatch):
    y = _load("yore_cli_mod", "yore")
    import datetime
    now = datetime.datetime.now(datetime.timezone.utc).isoformat()
    log = tmp_path / "events.jsonl"
    recs = [
        {"ts": now, "source": "battery", "type": "level", "summary": "Battery 80% (Discharging)"},
        {"ts": now, "source": "hyprland", "type": "focus", "summary": "Focus",
         "details": {"class": "foot"}},
    ]
    log.write_text("\n".join(json.dumps(r) for r in recs) + "\n")
    monkeypatch.setattr(y, "LOG", str(log))
    text = y.cmd_brief()
    assert text.startswith("Right now:")
    assert "80%" in text
    assert "focused on foot" in text


def test_brief_handles_empty_log(tmp_path, monkeypatch):
    y = _load("yore_cli_mod2", "yore")
    monkeypatch.setattr(y, "LOG", str(tmp_path / "missing.jsonl"))
    assert "Nothing notable" in y.cmd_brief()


def test_summarizer_rejects_placeholder_key():
    """A placeholder key must be treated as absent, not sent to the API."""
    import importlib.machinery
    path = ROOT / "voice" / "summarizer.py"
    loader = importlib.machinery.SourceFileLoader("summ_mod", str(path))
    spec = importlib.util.spec_from_loader("summ_mod", loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    assert mod._valid("CHANGEME") is False
    assert mod._valid("") is False
    assert mod._valid("sk-or-v1-" + "a" * 40) is True
