"""Create a short, description-driven animation for the active robot scene."""

from __future__ import annotations

from pathlib import Path
import math
import sys

import bpy

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from controller.joint_controller import create_blender_controller

KEYFRAMES = (1, 25, 50, 75, 100)


def demo_joint_names(controller) -> list[str]:
    """Prefer arm joints, falling back to any controllable joints."""
    selected = [
        name for name, spec in controller.joints.items()
        if spec.get("part") == "arm"
    ]
    return (selected or list(controller.joints))[:6]


def target_at(spec: dict, phase: float, offset: float) -> float:
    lower = float(spec["limits"]["lower"])
    upper = float(spec["limits"]["upper"])
    default = float(spec["default"])
    amplitude = min(default - lower, upper - default, (upper - lower) * 0.25)
    return default + amplitude * math.sin(phase + offset)


def main() -> None:
    controller = create_blender_controller()
    names = demo_joint_names(controller)
    if not names:
        raise RuntimeError("Robot Description contains no controllable joints")

    objects = []
    for name in names:
        object_name = controller.joints[name]["blender_object"]
        obj = bpy.data.objects.get(object_name)
        if obj is None:
            raise RuntimeError(f"Robot object not found: {object_name}")
        obj.animation_data_clear()
        objects.append(obj)

    for frame_index, frame in enumerate(KEYFRAMES):
        phase = frame_index * math.pi / 2
        pose = {
            name: target_at(controller.joints[name], phase, index * 0.65)
            for index, name in enumerate(names)
        }
        bpy.context.scene.frame_set(frame)
        controller.set_joint_values(pose)
        for obj in objects:
            obj.keyframe_insert(data_path="location", frame=frame)
            obj.keyframe_insert(data_path="rotation_euler", frame=frame)
            obj.keyframe_insert(data_path="scale", frame=frame)

    scene = bpy.context.scene
    scene.frame_start, scene.frame_end = min(KEYFRAMES), max(KEYFRAMES)
    scene.frame_set(scene.frame_start)
    bpy.context.view_layer.update()
    print(f"Robot demo animation created for {len(names)} joints")


if __name__ == "__main__":
    main()
