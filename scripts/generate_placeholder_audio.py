"""Generate three small, audible placeholder WAV clips using only stdlib.是完全的临时文件，也许在将来接入text-audio模型时，他可以起到占位的作用。"""

from __future__ import annotations

import json
import math
from pathlib import Path
import struct
import wave


PROJECT_ROOT = Path(__file__).resolve().parents[1]
CLIPS_ROOT = PROJECT_ROOT / "assets/audio/clips"
SAMPLE_RATE = 44_100

CLIPS = {
    "hello": {
        "frequencies": (523.25, 659.25),
        "duration": 2.0,
        "description": "机器人打招呼声音",
    },
    "happy": {
        "frequencies": (659.25, 783.99, 987.77),
        "duration": 2.0,
        "description": "机器人开心反馈声音",
    },
    "error": {
        "frequencies": (293.66, 220.00),
        "duration": 2.0,
        "description": "错误或失败提示音",
    },
}


def envelope(position: float, duration: float) -> float:
    """Short attack/release prevents clicks at clip boundaries."""
    attack = min(0.025, duration / 5)
    release = min(0.08, duration / 4)
    return min(1.0, position / attack, (duration - position) / release)


def generate_wav(path: Path, frequencies: tuple[float, ...], duration: float) -> None:
    frame_count = int(SAMPLE_RATE * duration)
    segment_length = duration / len(frequencies)
    frames = bytearray()
    for index in range(frame_count):
        time = index / SAMPLE_RATE
        frequency = frequencies[min(int(time / segment_length), len(frequencies) - 1)]
        # A quiet fundamental plus a small second harmonic sounds less harsh.
        sample = (
            0.28 * math.sin(2 * math.pi * frequency * time)
            + 0.06 * math.sin(2 * math.pi * frequency * 2 * time)
        )
        value = int(32767 * sample * max(0.0, envelope(time, duration)))
        frames.extend(struct.pack("<h", value))

    with wave.open(str(path), "wb") as output:
        output.setnchannels(1)
        output.setsampwidth(2)
        output.setframerate(SAMPLE_RATE)
        output.writeframes(frames)


def generate_clip(clip_name: str, spec: dict) -> None:
    directory = CLIPS_ROOT / clip_name
    directory.mkdir(parents=True, exist_ok=True)
    wav_path = directory / f"{clip_name}.wav"
    generate_wav(wav_path, spec["frequencies"], spec["duration"])

    meta = {
        "clip_name": clip_name,
        "type": "wav",
        "source": f"assets/audio/clips/{clip_name}/{clip_name}.wav",
        "default_backend": "system",
        "volume": 1.0,
        "loop": False,
        "description": spec["description"],
    }
    (directory / "meta.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"generated {wav_path.relative_to(PROJECT_ROOT)}")


def main() -> None:
    for clip_name, spec in CLIPS.items():
        generate_clip(clip_name, spec)


if __name__ == "__main__":
    main()
