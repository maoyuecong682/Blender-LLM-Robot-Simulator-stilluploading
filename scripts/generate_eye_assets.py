"""Generate the two Eye Clip Manager v0.1 clips with Pillow."""

from __future__ import annotations

import json
from pathlib import Path

from PIL import Image, ImageDraw


PROJECT_ROOT = Path(__file__).resolve().parents[1]
CLIP_ROOT = PROJECT_ROOT / "assets/eyes/clips"
SIZE = (256, 128)
FPS = 12


def eye_image(openness: float, *, horizontal_offset: int = 0) -> Image.Image:
    image = Image.new("RGB", SIZE, "black")
    draw = ImageDraw.Draw(image)
    center_x, center_y = SIZE[0] // 2 + horizontal_offset, SIZE[1] // 2
    half_width = 58
    half_height = max(3, round(34 * openness))
    draw.ellipse(
        (center_x - half_width, center_y - half_height,
         center_x + half_width, center_y + half_height),
        fill="white",
    )
    return image


def write_meta(directory: Path, document: dict[str, object]) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "meta.json").write_text(
        json.dumps(document, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def generate_normal_idle() -> None:
    directory = CLIP_ROOT / "normal_idle"
    directory.mkdir(parents=True, exist_ok=True)
    eye_image(1.0, horizontal_offset=-2).save(directory / "left.png")
    eye_image(0.94, horizontal_offset=2).save(directory / "right.png")
    write_meta(directory, {
        "clip_name": "normal_idle",
        "type": "static",
        "fps": FPS,
        "loop": True,
        "left_source": "assets/eyes/clips/normal_idle/left.png",
        "right_source": "assets/eyes/clips/normal_idle/right.png",
        "description": "双眼普通待机状态",
    })


def generate_blink_once() -> None:
    directory = CLIP_ROOT / "blink_once"
    left_openness = (1.0, 0.5, 0.08, 0.08, 0.5, 1.0, 1.0)
    # The right eye remains open for two frames before following the blink.
    right_openness = (0.94, 0.94, 0.94, 0.47, 0.08, 0.47, 0.94)
    for side, values, offset in (
        ("left", left_openness, -2),
        ("right", right_openness, 2),
    ):
        frame_directory = directory / side
        frame_directory.mkdir(parents=True, exist_ok=True)
        for index, openness in enumerate(values):
            eye_image(openness, horizontal_offset=offset).save(
                frame_directory / f"frame_{index:03d}.png"
            )
    write_meta(directory, {
        "clip_name": "blink_once",
        "type": "sequence",
        "fps": FPS,
        "loop": False,
        "left_source": "assets/eyes/clips/blink_once/left",
        "right_source": "assets/eyes/clips/blink_once/right",
        "description": "左右眼带轻微时间差的一次眨眼",
    })


def main() -> None:
    generate_normal_idle()
    generate_blink_once()
    print(f"Generated Eye Clip Manager v0.1 assets under {CLIP_ROOT}")


if __name__ == "__main__":
    main()
