"""Bake deterministic samples of a continuous motion into Blender F-Curves."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

import bpy

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from controller.joint_controller import create_blender_controller
from motion.trajectory import load_motion
from motion.validation import validate_motion
from robot.project_config import project_path

DEFAULT_MOTION = PROJECT_ROOT / "motions/labubu_10cm/cute_shy_wave.motion.json"


def _arguments() -> argparse.Namespace:
    arguments = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("motion", nargs="?", type=Path, default=DEFAULT_MOTION)
    parser.add_argument("--description", type=Path, default=project_path("description"))
    parser.add_argument("--fps", type=int, default=30)
    parser.add_argument("--output", type=Path)
    return parser.parse_args(arguments)


def bake(motion_path: Path, description_path: Path, fps: int) -> int:
    if fps <= 0:
        raise ValueError("fps must be positive")
    data = json.loads(Path(motion_path).read_text(encoding="utf-8"))
    description = json.loads(Path(description_path).read_text(encoding="utf-8"))
    validate_motion(
        data,
        robot_description=description,
        urdf_path=PROJECT_ROOT / data["robot"]["urdf"],
    )
    trajectory = load_motion(motion_path)
    controller = create_blender_controller(description_path)
    objects = []
    for name in trajectory.joint_names:
        obj = bpy.data.objects.get(controller.joints[name]["blender_object"])
        if obj is None:
            raise RuntimeError(f"Robot object not found for joint: {name}")
        obj.animation_data_clear()
        objects.append(obj)

    scene = bpy.context.scene
    frame_count = round(trajectory.duration * fps)
    scene.render.fps = fps
    scene.render.fps_base = 1.0
    scene.frame_start, scene.frame_end = 0, frame_count
    for frame in range(frame_count + 1):
        controller.set_joint_values(trajectory.evaluate(frame / fps, loop=False))
        for obj in objects:
            obj.keyframe_insert(data_path="location", frame=frame)
            obj.keyframe_insert(data_path="rotation_quaternion", frame=frame)
            obj.keyframe_insert(data_path="scale", frame=frame)
    scene.frame_set(0)
    return frame_count + 1


def main() -> None:
    args = _arguments()
    samples = bake(args.motion.resolve(), args.description.resolve(), args.fps)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=str(args.output.resolve()))
    print(f"Baked {samples} deterministic samples at {args.fps} FPS")


if __name__ == "__main__":
    main()
