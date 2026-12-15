"""yore voice summarizer: turn a finished agent response into a short spoken brief."""
import json
import os
import urllib.error
import urllib.request
from pathlib import Path

HOME = Path.home()
DIR = Path(os.path.realpath(__file__)).parent
CONFIG_F = DIR / "config.json"
KEY_F = HOME / ".config/yore/openrouter.key"
# A second home for the key: the Hermes gateway env file, so one key serves both
# the voice layer and the agent without duplication.
HERMES_ENV = HOME / ".config/hermes/env"
ENDPOINT = "https://openrouter.ai/api/v1/chat/completions"
DEFAULT_MODEL = "google/gemma-4-31b-it:free"
MAX_INPUT_CHARS = 8000

SYSTEM = (
    "You are yore, a spoken status briefer for a developer's AI coding agents. "
    "You receive the final response an agent produced after working on a task. "
    "Say what was actually done and what the human should do next, in plain spoken English. "
    "Rules: no markdown, no code blocks, no bullet points, no headings, no file paths unless essential. "
    "Write 2 to 4 short sentences, under 90 words. "
    "Start with the outcome, not 'the agent' or 'the assistant'. Be concrete. "
    "If there are decisions or approvals the human needs to make, name them last."
)


def _config():
    try:
        with open(CONFIG_F) as f:
            cfg = json.load(f)
            return cfg if isinstance(cfg, dict) else {}
    except (OSError, ValueError):
        return {}


def _valid(k: str) -> bool:
    """A real OpenRouter key starts with sk-or- and is long. Placeholders are absent."""
    return bool(k) and k.startswith("sk-or-") and len(k) > 20 and "CHANGEME" not in k


def _api_key():
    env = os.environ.get("OPENROUTER_API_KEY")
    if _valid(env or ""):
        return env.strip()
    for f in (KEY_F, HERMES_ENV):
        try:
            for line in f.read_text().splitlines():
                line = line.strip()
                if not line or line.startswith("#"):
                    continue
                if line.startswith("OPENROUTER_API_KEY="):
                    k = line.split("=", 1)[1].strip().strip('"').strip("'")
                    return k if _valid(k) else ""
                if f == KEY_F:
                    k = line  # the dedicated file is the bare key
                    return k if _valid(k) else ""
        except OSError:
            continue
    return ""


def summarize(text, project=""):
    text = (text or "").strip()
    if not text:
        raise ValueError("no assistant text to summarize")
    key = _api_key()
    if not key:
        raise RuntimeError(f"missing OpenRouter key at {KEY_F}")
    cfg = _config()
    model = cfg.get("openrouter_model") or DEFAULT_MODEL
    user = f"Project: {project}\n\nAgent's final response:\n\n{text[:MAX_INPUT_CHARS]}"
    body = json.dumps({
        "model": model,
        "messages": [
            {"role": "system", "content": SYSTEM},
            {"role": "user", "content": user},
        ],
        "temperature": 0.3,
        "max_tokens": 220,
    }).encode()
    req = urllib.request.Request(
        ENDPOINT, data=body, method="POST",
        headers={
            "Authorization": f"Bearer {key}",
            "Content-Type": "application/json",
            "HTTP-Referer": "https://localhost/yore",
            "X-Title": "yore",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            data = json.load(resp)
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode(errors="replace")[:300]
        raise RuntimeError(f"OpenRouter HTTP {exc.code}: {detail}") from exc
    choices = data.get("choices") or []
    if not choices:
        raise RuntimeError(f"OpenRouter returned no choices: {json.dumps(data)[:300]}")
    content = (choices[0].get("message") or {}).get("content") or ""
    content = content.strip()
    if not content:
        raise RuntimeError("OpenRouter returned an empty summary")
    return content


def chat(messages, *, model=None, temperature=0.6, max_tokens=400, timeout=60):
    """General OpenAI-compatible chat completion for the voice brain.

    Reuses the same key/config as summarize(). `base_url` in config.json points
    this at any OpenAI-compatible gateway (LiteLLM/Gemini/Groq/Ollama); unset
    means OpenRouter. `messages` is a list of {role, content}.
    """
    key = _api_key()
    if not key:
        raise RuntimeError(f"missing OpenRouter key at {KEY_F}")
    cfg = _config()
    base = (cfg.get("base_url") or "").strip().rstrip("/")
    if not base:
        base = ENDPOINT.rsplit("/chat/completions", 1)[0]
    url = base + "/chat/completions"
    model = model or cfg.get("chat_model") or cfg.get("openrouter_model") or DEFAULT_MODEL
    body = json.dumps({
        "model": model,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
    }).encode()
    req = urllib.request.Request(
        url, data=body, method="POST",
        headers={
            "Authorization": f"Bearer {key}",
            "Content-Type": "application/json",
            "HTTP-Referer": "https://localhost/yore",
            "X-Title": "yore",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.load(resp)
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode(errors="replace")[:300]
        raise RuntimeError(f"OpenRouter HTTP {exc.code}: {detail}") from exc
    choices = data.get("choices") or []
    if not choices:
        raise RuntimeError(f"no choices: {json.dumps(data)[:300]}")
    content = (choices[0].get("message") or {}).get("content") or ""
    return content.strip()
