import argparse
import os
import re
import signal
import subprocess
import sys
import tempfile
import time

DATA = os.path.expanduser("~/.local/share/kokoro")
MODEL = os.path.join(DATA, "kokoro-v1.0.int8.onnx")
VOICES = os.path.join(DATA, "voices-v1.0.bin")

os.environ.setdefault("OMP_NUM_THREADS", "3")


def _exit_on_term(signum, frame):
    # Raise so the playback finally-block resumes ducked music on SIGTERM (barge-in).
    raise SystemExit(0)


signal.signal(signal.SIGTERM, _exit_on_term)
signal.signal(signal.SIGINT, _exit_on_term)

import soundfile as sf
import numpy as np
from kokoro_onnx import Kokoro


def chunk(text, limit=400):
    parts = re.split(r"(?<=[.!?])\s+", text.strip())
    out, cur = [], ""
    for p in parts:
        if len(cur) + len(p) + 1 <= limit:
            cur = f"{cur} {p}".strip()
        else:
            if cur:
                out.append(cur)
            cur = p
    if cur:
        out.append(cur)
    return out


def duck_pause():
    try:
        r = subprocess.run(["playerctl", "status"], capture_output=True,
                           text=True, timeout=2)
        if r.returncode == 0 and r.stdout.strip() == "Playing":
            subprocess.run(["playerctl", "pause"], timeout=2)
            return True
    except Exception:
        pass
    return False


def duck_resume():
    try:
        subprocess.run(["playerctl", "play"], timeout=2)
    except Exception:
        pass


def main():
    ap = argparse.ArgumentParser(description="On-demand Kokoro TTS (af_heart default)")
    ap.add_argument("text", nargs="*", help="Text to speak (or pipe via stdin)")
    ap.add_argument("-v", "--voice", default="af_heart")
    ap.add_argument("-s", "--speed", type=float, default=1.0)
    ap.add_argument("-o", "--out", help="Save wav instead of playing")
    ap.add_argument("--no-play", action="store_true")
    a = ap.parse_args()

    text = " ".join(a.text).strip()
    if not text and not sys.stdin.isatty():
        text = sys.stdin.read().strip()
    if not text:
        ap.error("no text given")

    kokoro = Kokoro(MODEL, VOICES)
    wavs = []
    for part in chunk(text):
        samples, sr = kokoro.create(part, voice=a.voice, speed=a.speed, lang="en-us")
        peak = np.max(np.abs(samples)) if len(samples) else 0
        if peak > 0:
            samples = samples / peak * 0.99
        wavs.append((samples, sr))

    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as f:
        tmp = f.name
    with sf.SoundFile(tmp, "w", samplerate=wavs[0][1], channels=1) as out:
        for samples, _ in wavs:
            out.write(samples)

    if a.out:
        os.replace(tmp, a.out)
        print(a.out)
    elif a.no_play:
        print(tmp)
    else:
        was_playing = duck_pause()
        try:
            subprocess.run(["pw-play", tmp], check=True)
        finally:
            os.unlink(tmp)
            if was_playing:
                duck_resume()


if __name__ == "__main__":
    main()
