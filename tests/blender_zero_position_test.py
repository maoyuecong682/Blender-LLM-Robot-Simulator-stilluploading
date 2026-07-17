"""Blender integration regression test for description-backed joint zero positions."""

from __future__ import annotations

from pathlib import Path
import sys

import bpy
from mathutils import Euler, Matrix, Vector


PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from controller.joint_controller import create_blender_controller


JOINT_NAME = "left_shoulder_pitch_joint"


def matrix_error(actual: Matrix, expected: Matrix) -> float:
    return max(
        abs(a - b)
        for actual_row, expected_row in zip(actual, expected)
        for a, b in zip(actual_row, expected_row)
    )


def expected_matrix(spec: dict, value: float) -> Matrix:
    origin = spec["origin"]
    rest = Matrix.Translation(Vector(origin["xyz"])) @ Euler(
        origin["rpy"], "XYZ"
    ).to_matrix().to_4x4()
    rotation = Matrix.Rotation(value, 4, Vector(spec["axis"]).normalized())
    return rest @ rotation


def main() -> None:
    first = create_blender_controller()
    first.set_joint_value(JOINT_NAME, 0.5)

    # A new controller must recover zero from Robot Description, not from 0.5.
    second = create_blender_controller()
    second.set_joint_value(JOINT_NAME, 0.2)

    spec = second.joints[JOINT_NAME]
    obj = bpy.data.objects[spec["blender_object"]]
    error = matrix_error(obj.matrix_local, expected_matrix(spec, 0.2))
    if error > 1e-6:
        raise AssertionError(f"Absolute joint target accumulated; matrix error={error}")

    second.reset_joint(JOINT_NAME)
    reset_error = matrix_error(obj.matrix_local, expected_matrix(spec, spec["default"]))
    if reset_error > 1e-6:
        raise AssertionError(f"Reset did not restore URDF zero; matrix error={reset_error}")

    print("PASS: controller recreation preserves the description-backed zero position")


if __name__ == "__main__":
    main()
