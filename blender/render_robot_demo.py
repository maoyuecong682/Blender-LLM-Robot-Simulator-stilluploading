"""Build and render a reproducible description-driven robot demonstration.

Run through ``demo/render_robot_demo.sh`` so tests run before rendering.
"""

from __future__ import annotations

import argparse
from pathlib import Path
import sys

import bpy


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))
if str(PROJECT_ROOT / "blender") not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT / "blender"))

import animate_robot_demo
import setup_demo_camera


DEFAULT_OUTPUT = PROJECT_ROOT / "demo/output/robot_control_demo.mp4"


def parse_arguments() -> argparse.Namespace:
    """Read render options passed after Blender's ``--`` separator."""
    arguments = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument("output", nargs="?", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument(
        "--quick",
        action="store_true",
        help="Render three 640x360 frames to verify the complete pipeline quickly",
    )
    return parser.parse_args(arguments)


def configure_render(path: Path, *, quick: bool) -> None:
    scene = bpy.context.scene
    path.parent.mkdir(parents=True, exist_ok=True)

    # Workbench gives a quick, deterministic technical preview without lights.
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.display.shading.light = "STUDIO"
    scene.display.shading.studio_light = "paint.sl"
    scene.display.shading.show_shadows = True
    scene.display.shading.show_cavity = True
    scene.display.shading.cavity_type = "WORLD"
    scene.display.shading.background_type = "THEME"

    scene.render.resolution_x = 1280
    scene.render.resolution_y = 720
    scene.render.resolution_percentage = 100
    scene.render.fps = 24
    if quick:
        scene.render.resolution_x = 640
        scene.render.resolution_y = 360
        # Three frames at 1 FPS produce a broadly playable three-second clip.
        # At 24 FPS the old smoke clip lasted only 0.125 seconds.
        scene.render.fps = 1
        scene.frame_end = min(scene.frame_start + 2, scene.frame_end)
    scene.render.image_settings.file_format = "FFMPEG"
    scene.render.ffmpeg.format = "MPEG4"
    scene.render.ffmpeg.codec = "H264"
    scene.render.ffmpeg.constant_rate_factor = "MEDIUM"
    scene.render.ffmpeg.ffmpeg_preset = "GOOD"
    scene.render.ffmpeg.audio_codec = "NONE"
    scene.render.filepath = str(path)


def main() -> None:
    args = parse_arguments()
    path = args.output.expanduser()
    if not path.is_absolute():
        path = (PROJECT_ROOT / path).resolve()
    animate_robot_demo.main()
    setup_demo_camera.main()
    configure_render(path, quick=args.quick)

    print(f"Rendering robot demo to {path}")
    bpy.ops.render.render(animation=True)
    if not path.exists() or path.stat().st_size == 0:
        raise RuntimeError(f"Blender did not create the expected video: {path}")
    container = path.read_bytes()
    if b"ftyp" not in container or b"mdat" not in container or b"moov" not in container:
        raise RuntimeError(f"Video container was not finalized correctly: {path}")
    print(f"PASS: rendered {path} ({path.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
