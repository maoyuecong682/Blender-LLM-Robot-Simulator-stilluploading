"""Drive the current Blender scene from the continuous motion evaluator."""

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
_HANDLER_TAG = "robot_continuous_motion_v1"
_runtime = None


def _arguments() -> argparse.Namespace:
    arguments = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("motion", nargs="?", type=Path, default=DEFAULT_MOTION)
    parser.add_argument("--description", type=Path, default=project_path("description"))
    parser.add_argument("--loop", action="store_true")
    return parser.parse_args(arguments)


def _scene_seconds(scene) -> float:
    fps = float(scene.render.fps) / float(scene.render.fps_base)
    return (float(scene.frame_current) - float(scene.frame_start)) / fps


def _remove_existing_handler() -> None:
    for handler in tuple(bpy.app.handlers.frame_change_post):
        if getattr(handler, _HANDLER_TAG, False):
            bpy.app.handlers.frame_change_post.remove(handler)


def install(motion_path: Path, description_path: Path, *, loop: bool = False):
    """Validate and install exactly one frame-change handler."""
    global _runtime
    data = json.loads(Path(motion_path).read_text(encoding="utf-8"))
    description = json.loads(Path(description_path).read_text(encoding="utf-8"))
    urdf_path = PROJECT_ROOT / data["robot"]["urdf"]
    validate_motion(data, robot_description=description, urdf_path=urdf_path)
    trajectory = load_motion(motion_path)
    controller = create_blender_controller(description_path)
    _runtime = (trajectory, controller, loop)

    def apply_motion(scene, _depsgraph=None) -> None:
        active_motion, active_controller, should_loop = _runtime
        active_controller.set_joint_values(
            active_motion.evaluate(_scene_seconds(scene), loop=should_loop)
        )

    setattr(apply_motion, _HANDLER_TAG, True)
    _remove_existing_handler()
    bpy.app.handlers.frame_change_post.append(apply_motion)
    apply_motion(bpy.context.scene)
    return apply_motion


def main() -> None:
    args = _arguments()
    install(args.motion.resolve(), args.description.resolve(), loop=args.loop)
    print(f"Continuous motion installed: {args.motion} (loop={args.loop})")


if __name__ == "__main__":
    main()
