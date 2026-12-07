# yore speech

On-demand local TTS. Kokoro-82M int8, `af_heart` voice. No daemon: loads the model,
synthesizes, plays, exits.

## Usage

Installed via Home Manager as `~/bin/yore-say`:

    yore-say hello world
    echo "status update" | yore-say
    yore-say -v af_sarah -s 1.1 "faster, different voice"
    yore-say -o out.wav "save instead of playing"

## Layout

- `yore-say.py`: synthesis logic (the actual model calls)
- `yore-say`: thin bash wrapper that sets the runtime environment and calls the above
- `~/.local/share/kokoro/`: model (`kokoro-v1.0.int8.onnx`, 109M),
  voices (`voices-v1.0.bin`, 27M), uv venv

## Cost

~400-800MB RSS while a synth runs, RTF ~1.0 on a Ryzen 3 7320U. Capped at 3 threads so
Brave, terminals, and Sunshine stay usable. Long text is chunked into sentences
automatically.

## Audio ducking

Before playing, `yore-say` pauses any `playerctl` playback so speech is audible;
afterwards it resumes only if it was the one who paused. Save (`-o`) and `--no-play`
paths never touch playback.
