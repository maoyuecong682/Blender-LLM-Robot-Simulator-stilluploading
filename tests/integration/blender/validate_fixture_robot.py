"""Validate motion matrices for a generated fixture scene."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

import bpy
from mathutils import Euler, Matrix, Vector

PROJECT_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(PROJECT_ROOT))

from controller.blender_interface import BlenderInterface
from controller.joint_controller import JointController


def error(actual, expected):
    return max(abs(a - b) for row_a, row_b in zip(actual, expected) for a, b in zip(row_a, row_b))


def expected_matrix(spec, value):
    rest = Matrix.Translation(Vector(spec["origin"]["xyz"])) @ Euler(
        spec["origin"]["rpy"], "XYZ"
    ).to_matrix().to_4x4()
    axis = Vector(spec["axis"]).normalized()
    motion = Matrix.Translation(axis * value) if spec["type"] == "prismatic" else Matrix.Rotation(value, 4, axis)
    return rest @ motion


def main():
    arguments = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument("--description", required=True, type=Path)
    args = parser.parse_args(arguments)
    description = json.loads(args.description.read_text(encoding="utf-8"))
    controller = JointController(BlenderInterface(), args.description)
    for name, spec in description["joints"].items():
        lower, upper = spec["limits"]["lower"], spec["limits"]["upper"]
        target = lower + 0.7 * (upper - lower)
        controller.set_joint_value(name, target)
        obj = bpy.data.objects[spec["blender_object"]]
        if error(obj.matrix_local, expected_matrix(spec, target)) > 1e-6:
            raise AssertionError(f"Fixture joint motion mismatch: {name}")
        controller.reset_joint(name)
        if error(obj.matrix_local, expected_matrix(spec, spec["default"])) > 1e-6:
            raise AssertionError(f"Fixture joint reset mismatch: {name}")
    print(f"PASS: fixture scene {description['robot']['id']} ({description['joint_count']} joints)")


if __name__ == "__main__":
    main()
