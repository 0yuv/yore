"""Tests for yorelib. Stdlib only; run with `python3 -m pytest` or `make test`."""
import json
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import yorelib  # noqa: E402


def _write(path: Path, lines):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n")


def test_read_events_skips_garbage_and_keeps_valid(tmp_path):
    log = tmp_path / "events.jsonl"
    _write(log, [
        json.dumps({"ts": "2026-12-07T09:00:00", "source": "battery", "summary": "82%"}),
        "not json at all",
        json.dumps({"no_summary": True}),
        json.dumps({"ts": "2026-12-07T09:01:00", "source": "music", "summary": "playing"}),
    ])
    evs = yorelib.read_events(log)
    assert len(evs) == 2
    assert evs[0]["source"] == "battery"


def test_read_events_missing_file_is_empty_not_error(tmp_path):
    assert yorelib.read_events(tmp_path / "nope.jsonl") == []


def test_tail_limits_count(tmp_path):
    log = tmp_path / "events.jsonl"
    _write(log, [json.dumps({"ts": "t", "source": "s", "summary": str(i)}) for i in range(100)])
    assert len(yorelib.read_events(log, tail=10)) == 10


def test_filter_by_source_and_query():
    evs = [
        {"source": "battery", "summary": "82%"},
        {"source": "music", "summary": "playing song"},
        {"source": "battery", "summary": "charging"},
    ]
    assert [e["summary"] for e in yorelib.filter_events(evs, source="battery")] == ["82%", "charging"]
    assert [e["summary"] for e in yorelib.filter_events(evs, query="PLAY")] == ["playing song"]
    assert len(list(yorelib.filter_events(evs, source="all"))) == 3


def test_event_sources_sorted_unique():
    evs = [{"source": "b"}, {"source": "a"}, {"source": "b"}]
    assert yorelib.event_sources(evs) == ["a", "b"]


def test_source_counts_descending():
    evs = [{"source": "a"}] * 3 + [{"source": "b"}] * 1
    assert list(yorelib.source_counts(evs).items()) == [("a", 3), ("b", 1)]


def test_format_event_trims_timestamp():
    e = {"ts": "2026-12-07T09:05:33+00:00", "source": "battery", "summary": "82%"}
    line = yorelib.format_event(e)
    assert "12-07 09:05:33" in line and "battery" in line and "82%" in line


def test_voice_state_defaults(tmp_path, monkeypatch):
    monkeypatch.setattr(yorelib, "VOICE_DIR", tmp_path / "voice")
    s = yorelib.voice_state()
    assert s["muted"] is False and s["pending"] == []


def test_pending_items_filters_non_dicts(tmp_path, monkeypatch):
    vd = tmp_path / "voice"
    vd.mkdir()
    (vd / "state.json").write_text(json.dumps({"pending": [{"id": 1}, "junk", {"id": 2}]}))
    monkeypatch.setattr(yorelib, "VOICE_DIR", vd)
    assert [p["id"] for p in yorelib.pending_items()] == [1, 2]


def test_summary_history_tail(tmp_path, monkeypatch):
    vd = tmp_path / "voice"
    vd.mkdir()
    lines = [json.dumps({"summary": str(i)}) for i in range(30)]
    (vd / "history.jsonl").write_text("\n".join(lines) + "\n")
    monkeypatch.setattr(yorelib, "VOICE_DIR", vd)
    assert len(yorelib.summary_history(limit=5)) == 5


def test_alerts_on_combines_mute_and_config(tmp_path, monkeypatch):
    vd = tmp_path / "voice"
    vd.mkdir()
    cfg_f = tmp_path / "config.json"
    monkeypatch.setattr(yorelib, "VOICE_DIR", vd)
    monkeypatch.setattr(yorelib, "CONFIG_F", cfg_f)

    (vd / "state.json").write_text(json.dumps({"muted": False}))
    cfg_f.write_text(json.dumps({"announce": True}))
    assert yorelib.alerts_on() is True

    (vd / "state.json").write_text(json.dumps({"muted": True}))
    assert yorelib.alerts_on() is False

    (vd / "state.json").write_text(json.dumps({"muted": False}))
    cfg_f.write_text(json.dumps({"announce": False}))
    assert yorelib.alerts_on() is False


def test_human_age():
    import time
    now = time.time()
    assert yorelib.human_age(None) == ""
    assert yorelib.human_age(now) == "0s"
    assert yorelib.human_age(now - 130) == "2m"
    assert yorelib.human_age(now - 7300) == "2h"
    assert yorelib.human_age(now - 2 * 86400) == "2d"


def test_hands_sessions_newest_first(tmp_path, monkeypatch):
    hd = tmp_path / "hands"
    hd.mkdir()
    (hd / "proj-a.session").write_text("sess-aaaa")
    os.utime(hd / "proj-a.session", (1000, 1000))
    (hd / "proj-b.session").write_text("sess-bbbb")
    os.utime(hd / "proj-b.session", (2000, 2000))
    monkeypatch.setattr(yorelib, "HANDS_DIR", hd)
    sessions = yorelib.hands_sessions()
    assert [s["slug"] for s in sessions] == ["proj-b", "proj-a"]
