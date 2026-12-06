import datetime
import json
import os


def emit_standalone(source, type_, summary, details=None, meta=None):
    log_dir = os.path.expanduser("~/.local/share/yore")
    os.makedirs(log_dir, exist_ok=True)
    rec = {
        "ts": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "source": source,
        "type": type_,
        "summary": summary,
        "details": details or {},
        "meta": meta or {},
    }
    with open(os.path.join(log_dir, "events.jsonl"), "a") as f:
        f.write(json.dumps(rec) + "\n")
