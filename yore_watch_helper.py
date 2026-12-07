import datetime
import json
import os

# Global kill-switch shared with the poller and the voice layer.
LOG_DIR = os.path.expanduser("~/.local/share/yore")
LOGGING_OFF = os.path.join(LOG_DIR, "logging-off")


def logging_enabled():
    return not os.path.exists(LOGGING_OFF)


def emit_standalone(source, type_, summary, details=None, meta=None):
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
    with open(os.path.join(LOG_DIR, "events.jsonl"), "a") as f:
        f.write(json.dumps(rec) + "\n")
