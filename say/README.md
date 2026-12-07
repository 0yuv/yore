# say

On-demand local TTS. Kokoro-82M int8, `af_heart` female voice.
No daemon — loads model, synths, plays, exits.

## Usage

Installed via Home Manager as `~/bin/say`:

    say hello world
    echo "status update" | say
    say -v af_sarah -s 1.1 "faster, different voice"
    say -o out.wav "save instead of playing"

## Layout

- `say.py` — synth logic (lives here in dev)
- `~/.local/share/kokoro/` — model (`kokoro-v1.0.int8.onnx`, 109M),
  voices (`voices-v1.0.bin`, 27M), uv venv
- `~/.config/home-manager/scripts/say.sh` — thin wrapper (source of truth,
  deployed to `~/bin/say` via `home.file`)

## Cost

~400-800MB RSS while synth runs, RTF ~1.0 on Ryzen 3 7320U.
Capped at 3 threads so Brave / terminals / Sunshine stay usable.
Long text is chunked into sentences automatically.

## Audio ducking

Before playing, `say` pauses any `playerctl` playback so speech is audible;
afterwards it resumes only if it was the one who paused. Save (`-o`) and
`--no-play` paths never touch playback.
