"""Blender regression test for every controllable joint in the active robot."""

from __future__ import annotations

from pathlib import Path
import sys

import bpy
from mathutils import Euler, Matrix, Vector

PROJECT_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(PROJECT_ROOT))

from controller.joint_controller import create_blender_controller
from tests.support.robot_context import RobotTestContext


def matrix_error(actual: Matrix, expected: Matrix) -> float:
    return max(abs(a - b) for row_a, row_b in zip(actual, expected) for a, b in zip(row_a, row_b))


def expected_matrix(spec: dict, value: float) -> Matrix:
    origin = spec["origin"]
    rest = Matrix.Translation(Vector(origin["xyz"])) @ Euler(
        origin["rpy"], "XYZ"
    ).to_matrix().to_4x4()
    axis = Vector(spec["axis"]).normalized()
    if spec["type"] == "prismatic":
        motion = Matrix.Translation(axis * value)
    else:
        motion = Matrix.Rotation(value, 4, axis)
    return rest @ motion


def main() -> None:
    context = RobotTestContext.load()
    scene_hash = bpy.context.scene.get("_build_urdf_sha256")
    description_hash = context.description["_build"]["urdf_sha256"]
    if scene_hash != description_hash:
        raise AssertionError("Blender scene and Robot Description use different URDF builds")
    tested = 0
    for name, spec in context.joints.items():
        first_target = context.value_at(name, 0.65)
        second_target = context.value_at(name, 0.35)
        first = create_blender_controller(context.description_path)
        first.set_joint_value(name, first_target)

        # Recreating the controller must not adopt the current pose as zero.
        second = create_blender_controller(context.description_path)
        second.set_joint_value(name, second_target)
        obj = bpy.data.objects[spec["blender_object"]]
        error = matrix_error(obj.matrix_local, expected_matrix(spec, second_target))
        if error > 1e-6:
            raise AssertionError(f"{name}: absolute target accumulated; matrix error={error}")

        second.reset_joint(name)
        reset_error = matrix_error(obj.matrix_local, expected_matrix(spec, spec["default"]))
        if reset_error > 1e-6:
            raise AssertionError(f"{name}: reset did not restore URDF zero; matrix error={reset_error}")
        tested += 1

    print(f"PASS: absolute motion and URDF zero for {tested} configurable joints")


if __name__ == "__main__":
    main()
