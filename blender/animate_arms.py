"""Create a simple 100-frame Unitree G1 arm animation in Blender.

Open ``blender/initial_import.blend``, switch to the Scripting workspace,
open this file, and press Run Script.
"""

from __future__ import annotations

from pathlib import Path
import sys

import bpy


def script_path() -> Path:
    """Return this script's path in normal Python and Blender Text modes."""
    if "__file__" in globals():
        return Path(__file__).resolve()

    text = bpy.data.texts.get("animate_arms.py")
    if text is not None and text.filepath:
        return Path(bpy.path.abspath(text.filepath)).resolve()

    raise RuntimeError(
        "Cannot locate animate_arms.py. Load it into Blender's Text Editor first."
    )


PROJECT_ROOT = script_path().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from controller.joint_controller import create_blender_controller


ARM_OBJECTS = (
    "left_shoulder_pitch_link",
    "left_elbow_link",
    "right_shoulder_pitch_link",
    "right_elbow_link",
)

POSES = {
    1: {
        "left_shoulder_pitch_joint": 0.0,
        "left_elbow_joint": 0.0,
        "right_shoulder_pitch_joint": 0.0,
        "right_elbow_joint": 0.0,
    },
    25: {
        "left_shoulder_pitch_joint": 0.8,
        "left_elbow_joint": 0.5,
        "right_shoulder_pitch_joint": 0.8,
        "right_elbow_joint": 0.5,
    },
    50: {
        "left_shoulder_pitch_joint": 1.2,
        "left_elbow_joint": 1.5,
        "right_shoulder_pitch_joint": 1.2,
        "right_elbow_joint": 1.5,
    },
    75: {
        "left_shoulder_pitch_joint": 0.3,
        "left_elbow_joint": 1.5,
        "right_shoulder_pitch_joint": 1.0,
        "right_elbow_joint": 0.3,
    },
    100: {
        "left_shoulder_pitch_joint": 0.0,
        "left_elbow_joint": 0.0,
        "right_shoulder_pitch_joint": 0.0,
        "right_elbow_joint": 0.0,
    },
}


def arm_objects():
    objects = []
    for name in ARM_OBJECTS:
        obj = bpy.data.objects.get(name)
        if obj is None:
            raise RuntimeError(f"Robot object not found: {name}")
        objects.append(obj)
    return objects


def insert_transform_keyframe(objects, frame: int) -> None:
    for obj in objects:
        obj.keyframe_insert(data_path="location", frame=frame)
        obj.keyframe_insert(data_path="rotation_euler", frame=frame)
        obj.keyframe_insert(data_path="scale", frame=frame)


def main() -> None:
    objects = arm_objects()
    controller = create_blender_controller()

    # This demo owns the animation tracks on these four link objects.
    for obj in objects:
        obj.animation_data_clear()

    for frame, pose in POSES.items():
        bpy.context.scene.frame_set(frame)
        controller.set_joint_values(pose)
        insert_transform_keyframe(objects, frame)

    scene = bpy.context.scene
    scene.frame_start = min(POSES)
    scene.frame_end = max(POSES)
    scene.frame_set(scene.frame_start)
    bpy.context.view_layer.update()

    print("G1 arm animation created: frames 1-100. Press Space to play.")


if __name__ == "__main__":
    main()
