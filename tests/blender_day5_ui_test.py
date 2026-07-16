"""Blender background smoke test for the Day 5 Robot Control panel."""

from __future__ import annotations

from pathlib import Path
import sys

import bpy


PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from ui import robot_control_panel


def main() -> None:
    robot_control_panel.register()
    state = bpy.context.scene.robot_control

    if not hasattr(bpy.types, "ROBOTCONTROL_PT_panel"):
        raise AssertionError("Robot Control panel was not registered")

    joint_name = "left_elbow_joint"
    state.joint = joint_name
    state.live_update = True
    state.target = 1.0

    obj = bpy.data.objects["left_elbow_link"]
    if abs(float(obj["joint_target"]) - 1.0) > 1e-6:
        raise AssertionError("Live slider update did not reach BlenderInterface")

    result = bpy.ops.robot_control.reset_joint()
    if "FINISHED" not in result or abs(float(obj["joint_target"])) > 1e-6:
        raise AssertionError("Reset Joint did not restore the Description default")

    robot_control_panel.unregister()
    print("PASS: Day 5 panel registration, live tuning, and reset")


if __name__ == "__main__":
    main()
