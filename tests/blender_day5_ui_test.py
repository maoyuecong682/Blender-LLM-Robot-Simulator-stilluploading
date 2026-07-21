"""Blender background smoke test for the Day 5 Robot Control panel."""

from __future__ import annotations

from pathlib import Path
import sys

import bpy


PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from ui import robot_control_panel


def assert_layers_consistent(state, joint_name: str, obj, expected: float) -> None:
    current = robot_control_panel.session()
    lower, upper = robot_control_panel.joint_range(joint_name)
    expected_slider = (expected - lower) / (upper - lower)
    observed = {
        "UI target": state.target,
        "UI slider target": lower + state.joint_slider * (upper - lower),
        "ManualPoseController": current.get_joint_value(joint_name),
        "JointController": current.joint_controller.get_joint_value(joint_name),
        "Blender target": float(obj["joint_target"]),
    }
    for layer, value in observed.items():
        if abs(value - expected) > 1e-6:
            raise AssertionError(
                f"{layer} is inconsistent for {joint_name}: {value} != {expected}"
            )
    if abs(state.joint_slider - expected_slider) > 1e-6:
        raise AssertionError("UI slider is inconsistent with the applied target")


def main() -> None:
    robot_control_panel.register()
    state = bpy.context.scene.robot_control

    if not hasattr(bpy.types, "ROBOTCONTROL_PT_panel"):
        raise AssertionError("Robot Control panel was not registered")

    joint_name = "left_elbow_joint"
    state.joint = joint_name
    state.live_update = True

    obj = bpy.data.objects["left_elbow_link"]
    limits = robot_control_panel.session().joint_controller.joints[joint_name]["limits"]
    lower, upper = float(limits["lower"]), float(limits["upper"])
    for slider in (0.0, 0.25, 0.5, 0.75, 1.0):
        state.joint_slider = slider
        expected = lower + slider * (upper - lower)
        assert_layers_consistent(state, joint_name, obj, expected)

    waist_joint = "waist_yaw_joint"
    state.joint = waist_joint
    waist_limits = robot_control_panel.session().joint_controller.joints[waist_joint]["limits"]
    waist_expected = (float(waist_limits["lower"]) + float(waist_limits["upper"])) / 2.0
    state.joint_slider = 0.5
    waist_obj = bpy.data.objects["waist_yaw_link"]
    assert_layers_consistent(state, waist_joint, waist_obj, waist_expected)

    state.joint = joint_name
    if abs(state.joint_slider - 1.0) > 1e-6:
        raise AssertionError("Switching back did not restore the current slider position")

    result = bpy.ops.robot_control.reset_joint()
    default = float(robot_control_panel.session().joint_controller.joints[joint_name]["default"])
    expected_slider = (default - lower) / (upper - lower)
    if "FINISHED" not in result or abs(float(obj["joint_target"]) - default) > 1e-6:
        raise AssertionError("Reset Joint did not restore the Description default")
    if abs(state.joint_slider - expected_slider) > 1e-6:
        raise AssertionError("Reset Joint did not synchronize the normalized slider")
    assert_layers_consistent(state, joint_name, obj, default)

    robot_control_panel.unregister()
    print("PASS: Day 5 panel registration, live tuning, and reset")


if __name__ == "__main__":
    main()
