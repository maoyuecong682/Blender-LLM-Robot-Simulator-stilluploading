#!/usr/bin/env python3
"""Generate the stable application-facing robot description from a URDF."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from urdf_parser import parse_urdf


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_URDF = PROJECT_ROOT / "urdf/unitree_g1/g1_29dof_mode_11.urdf"
DEFAULT_OUTPUT = PROJECT_ROOT / "robot/robot_description.json"


def semantics(joint_name: str) -> dict[str, str]:
    """Derive stable body semantics from the G1 joint naming convention."""
    side = "center"
    stem = joint_name.removesuffix("_joint")
    if stem.startswith("left_"):
        side, stem = "left", stem.removeprefix("left_")
    elif stem.startswith("right_"):
        side, stem = "right", stem.removeprefix("right_")

    if stem.startswith(("hip_", "knee", "ankle_")):
        part = "leg"
    elif stem.startswith(("shoulder_", "elbow", "wrist_")):
        part = "arm"
    elif stem.startswith("waist_"):
        part = "waist"
    else:
        part = "body"
    return {"part": part, "side": side, "role": stem}


def build_description(urdf_path: Path) -> dict:
    parsed = parse_urdf(urdf_path)
    movable = [joint for joint in parsed["joints"] if joint["type"] != "fixed"]
    joints = {}
    for joint in movable:
        if not joint["limits"] or not {"lower", "upper"} <= joint["limits"].keys():
            raise ValueError(f"Movable joint has no finite position limits: {joint['name']}")
        joints[joint["name"]] = {
            "type": joint["type"],
            "blender_object": joint["child"],
            **semantics(joint["name"]),
            "axis": joint["axis"],
            "origin": joint["origin"],
            "default": 0.0,
            "limits": joint["limits"],
        }

    return {
        "format_version": 2,
        "robot": {
            "id": parsed["name"],
            "display_name": "Unitree G1 29-DOF",
            "source": {
                "type": "urdf",
                "path": urdf_path.resolve().relative_to(PROJECT_ROOT).as_posix(),
            },
            "root_link": parsed["root_links"][0],
        },
        "units": {
            "angle": "radian",
            "length": "meter",
            "effort": "newton_meter",
            "angular_velocity": "radian_per_second",
        },
        "replacement": {
            "interface": "robot_description",
            "note": "Replace this file with a description generated for the 38cm Labubu robot.",
        },
        "joint_count": len(joints),
        "joints": joints,
    }


def validate(description: dict) -> None:
    joints = description["joints"]
    if description["joint_count"] != len(joints):
        raise ValueError("joint_count does not match joints")
    for name, joint in joints.items():
        lower = joint["limits"]["lower"]
        upper = joint["limits"]["upper"]
        if lower > joint["default"] or joint["default"] > upper:
            raise ValueError(f"Default value is outside limits: {name}")
        if len(joint["axis"]) != 3 or not any(joint["axis"]):
            raise ValueError(f"Invalid axis: {name}")
        origin = joint.get("origin")
        if not isinstance(origin, dict):
            raise ValueError(f"Missing origin: {name}")
        if len(origin.get("xyz", [])) != 3 or len(origin.get("rpy", [])) != 3:
            raise ValueError(f"Invalid origin: {name}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("urdf", nargs="?", type=Path, default=DEFAULT_URDF)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--check", action="store_true", help="Check output is current without writing")
    args = parser.parse_args()

    description = build_description(args.urdf.resolve())
    validate(description)
    rendered = json.dumps(description, ensure_ascii=False, indent=2) + "\n"
    if args.check:
        if not args.output.exists() or args.output.read_text(encoding="utf-8") != rendered:
            raise SystemExit(f"Out of date: {args.output}")
        print(f"Valid and current: {args.output} ({description['joint_count']} joints)")
        return
    args.output.write_text(rendered, encoding="utf-8")
    print(f"Wrote {args.output}: {description['joint_count']} controllable joints")


if __name__ == "__main__":
    main()
