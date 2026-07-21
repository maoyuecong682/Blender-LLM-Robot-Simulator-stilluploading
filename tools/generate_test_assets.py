#!/usr/bin/env python3
"""Generate deterministic eye and audio assets used by tests and demos."""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
import struct
import wave


PROJECT_ROOT = Path(__file__).resolve().parents[1]
EYE_ROOT = PROJECT_ROOT / "tests/fixtures/media/eyes"
AUDIO_ROOT = PROJECT_ROOT / "tests/fixtures/media/audio"
SAMPLE_RATE = 44_100


def write_json(path: Path, document: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(document, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def generate_eyes() -> None:
    try:
        from PIL import Image, ImageDraw
    except ImportError as error:
        raise SystemExit("Eye asset generation requires Pillow: python3 -m pip install Pillow") from error

    size = (256, 128)

    def image(openness: float, offset: int):
        result = Image.new("RGB", size, "black")
        draw = ImageDraw.Draw(result)
        x, y = size[0] // 2 + offset, size[1] // 2
        height = max(3, round(34 * openness))
        draw.ellipse((x - 58, y - height, x + 58, y + height), fill="white")
        return result

    idle = EYE_ROOT / "normal_idle"
    idle.mkdir(parents=True, exist_ok=True)
    image(1.0, -2).save(idle / "left.png")
    image(0.94, 2).save(idle / "right.png")
    write_json(idle / "meta.json", {
        "clip_name": "normal_idle", "type": "static", "fps": 12, "loop": True,
        "left_source": "tests/fixtures/media/eyes/normal_idle/left.png",
        "right_source": "tests/fixtures/media/eyes/normal_idle/right.png",
        "description": "双眼普通待机状态",
    })

    blink = EYE_ROOT / "blink_once"
    sequences = {
        "left": ((1.0, 0.5, 0.08, 0.08, 0.5, 1.0, 1.0), -2),
        "right": ((0.94, 0.94, 0.94, 0.47, 0.08, 0.47, 0.94), 2),
    }
    for side, (values, offset) in sequences.items():
        directory = blink / side
        directory.mkdir(parents=True, exist_ok=True)
        for index, openness in enumerate(values):
            image(openness, offset).save(directory / f"frame_{index:03d}.png")
    write_json(blink / "meta.json", {
        "clip_name": "blink_once", "type": "sequence", "fps": 12, "loop": False,
        "left_source": "tests/fixtures/media/eyes/blink_once/left",
        "right_source": "tests/fixtures/media/eyes/blink_once/right",
        "description": "左右眼带轻微时间差的一次眨眼",
    })


def generate_audio() -> None:
    clips = {
        "hello": ((523.25, 659.25), "机器人打招呼声音"),
        "happy": ((659.25, 783.99, 987.77), "机器人开心反馈声音"),
        "error": ((293.66, 220.0), "错误或失败提示音"),
    }
    duration = 2.0
    for name, (frequencies, description) in clips.items():
        directory = AUDIO_ROOT / name
        directory.mkdir(parents=True, exist_ok=True)
        frames = bytearray()
        for index in range(int(SAMPLE_RATE * duration)):
            time = index / SAMPLE_RATE
            frequency = frequencies[min(int(time / (duration / len(frequencies))), len(frequencies) - 1)]
            envelope = min(1.0, time / 0.025, (duration - time) / 0.08)
            sample = 0.28 * math.sin(2 * math.pi * frequency * time)
            sample += 0.06 * math.sin(4 * math.pi * frequency * time)
            frames.extend(struct.pack("<h", int(32767 * sample * max(0.0, envelope))))
        wav_path = directory / f"{name}.wav"
        with wave.open(str(wav_path), "wb") as output:
            output.setnchannels(1); output.setsampwidth(2); output.setframerate(SAMPLE_RATE)
            output.writeframes(frames)
        write_json(directory / "meta.json", {
            "clip_name": name, "type": "wav",
            "source": f"tests/fixtures/media/audio/{name}/{name}.wav",
            "volume": 1.0, "loop": False, "description": description,
        })


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--eyes", action="store_true", help="Generate only eye assets")
    parser.add_argument("--audio", action="store_true", help="Generate only audio assets")
    args = parser.parse_args()
    selected = args.eyes or args.audio
    if args.eyes or not selected:
        generate_eyes()
    if args.audio or not selected:
        generate_audio()
    print("Generated deterministic test assets")


if __name__ == "__main__":
    main()
