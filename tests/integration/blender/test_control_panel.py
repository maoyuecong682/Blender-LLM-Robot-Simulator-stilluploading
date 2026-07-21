"""Blender smoke test for the control panel using active-robot semantics."""

from __future__ import annotations

from pathlib import Path
import sys

import bpy

PROJECT_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(PROJECT_ROOT))

from tests.support.robot_context import RobotTestContext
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
            raise AssertionError(f"{layer} is inconsistent for {joint_name}: {value} != {expected}")
    if abs(state.joint_slider - expected_slider) > 1e-6:
        raise AssertionError(f"UI slider is inconsistent for {joint_name}")


def select_with_available_filters(state, name: str, spec: dict) -> None:
    supported_parts = {"arm", "leg", "waist", "head"}
    supported_sides = {"left", "right", "center"}
    state.body_part = spec.get("part") if spec.get("part") in supported_parts else "all"
    state.side = spec.get("side") if spec.get("side") in supported_sides else "all"
    state.joint = name


def main() -> None:
    context = RobotTestContext.load()
    robot_control_panel.register()
    state = bpy.context.scene.robot_control
    if not hasattr(bpy.types, "ROBOTCONTROL_PT_panel"):
        raise AssertionError("Robot Control panel was not registered")

    joint_name = context.first_name()
    spec = context.joints[joint_name]
    state.body_part = state.side = "all"
    state.joint = joint_name
    state.live_update = True
    obj = bpy.data.objects[spec["blender_object"]]
    lower, upper = robot_control_panel.joint_range(joint_name)
    for slider in (0.0, 0.25, 0.5, 0.75, 1.0):
        state.joint_slider = slider
        assert_layers_consistent(state, joint_name, obj, lower + slider * (upper - lower))

    other_name = context.different_filter_joint(joint_name)
    if other_name is not None:
        other_spec = context.joints[other_name]
        select_with_available_filters(state, other_name, other_spec)
        state.joint_slider = 0.5
        other_obj = bpy.data.objects[other_spec["blender_object"]]
        assert_layers_consistent(state, other_name, other_obj, context.value_at(other_name, 0.5))
        select_with_available_filters(state, joint_name, spec)
        if abs(state.joint_slider - 1.0) > 1e-6:
            raise AssertionError("Switching joints did not restore the current target")

    result = bpy.ops.robot_control.reset_joint()
    default = float(spec["default"])
    if "FINISHED" not in result or abs(float(obj["joint_target"]) - default) > 1e-6:
        raise AssertionError("Reset Joint did not restore the Description default")
    assert_layers_consistent(state, joint_name, obj, default)
    robot_control_panel.unregister()
    print(f"PASS: generic control panel behavior using {joint_name}")


if __name__ == "__main__":
    main()
