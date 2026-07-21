"""Save, change, and reload a Pose against real Blender objects."""

from __future__ import annotations

from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import bpy

PROJECT_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(PROJECT_ROOT))

from controller.manual_pose_controller import create_blender_manual_pose_controller
from tests.support.robot_context import RobotTestContext


def main() -> None:
    context = RobotTestContext.load()
    pose = create_blender_manual_pose_controller(context.description_path)
    names = context.names[:2]
    saved = {name: context.value_at(name, 0.65) for name in names}
    changed = {name: context.value_at(name, 0.35) for name in names}

    with TemporaryDirectory() as directory:
        path = Path(directory) / "blender_pose.json"
        pose.name = "Blender Integration"
        pose.set_joint_values(saved)
        pose.save(path)
        pose.set_joint_values(changed)
        pose.load(path)

        for name, expected in saved.items():
            spec = context.joints[name]
            obj = bpy.data.objects[spec["blender_object"]]
            observed = (
                pose.get_joint_value(name),
                pose.joint_controller.get_joint_value(name),
                float(obj["joint_target"]),
            )
            if any(abs(value - expected) > 1e-6 for value in observed):
                raise AssertionError(f"Pose load did not synchronize Blender layers for {name}: {observed}")

        calls_before = {name: float(bpy.data.objects[context.joints[name]["blender_object"]]["joint_target"]) for name in names}
        path.write_text("{", encoding="utf-8")
        try:
            pose.load(path)
        except ValueError:
            pass
        else:
            raise AssertionError("Invalid Pose JSON was accepted")
        calls_after = {name: float(bpy.data.objects[context.joints[name]["blender_object"]]["joint_target"]) for name in names}
        if calls_after != calls_before:
            raise AssertionError("Invalid Pose JSON moved Blender objects")

    print(f"PASS: Blender Pose save/load synchronization for {len(names)} joints")


if __name__ == "__main__":
    main()
