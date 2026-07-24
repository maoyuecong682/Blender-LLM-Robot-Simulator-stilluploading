#!/usr/bin/env python3
"""Generate the stable application-facing robot description from a URDF."""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

try:
    from robot.urdf_parser import parse_urdf
    from robot.build_metadata import build_metadata
    from robot.project_config import load_robot_config, project_path
    from robot.joint_classifier import control_mode
except ModuleNotFoundError:  # Direct execution: python3 robot/generate_robot_description.py
    from urdf_parser import parse_urdf
    from build_metadata import build_metadata
    from project_config import load_robot_config, project_path
    from joint_classifier import control_mode

PROJECT_ROOT = Path(__file__).resolve().parents[1]

DEFAULT_URDF = project_path("urdf")
DEFAULT_OUTPUT = project_path("description")


def semantics(joint_name: str) -> dict[str, str]:
    """Derive stable body semantics from joint naming convention.

    Best-effort heuristic: strips ``_joint`` suffix, detects ``left_`` /
    ``right_`` prefix for *side*, and classifies *part* from common
    humanoid joint stems.  Unknown stems fall back to ``part="body"``,
    ``side="center"``.
    """
    stem = joint_name.removeprefix("joint_").removesuffix("_joint")
    tokens = stem.split("_")
    side = "center"
    for candidate in ("left", "right"):
        if candidate in tokens:
            side = candidate
            tokens.remove(candidate)
            break
    stem = "_".join(tokens)

    if any(token in {"leg", "hip", "knee", "ankle"} for token in tokens):
        part = "leg"
    elif any(token in {"arm", "shoulder", "elbow", "wrist", "hand"} for token in tokens):
        part = "arm"
    elif "waist" in tokens:
        part = "waist"
    elif any(token in {"head", "eye", "ear", "face", "nose", "neck"} for token in tokens):
        part = "head"
    else:
        part = "body"
    return {"part": part, "side": side, "role": stem}


##生成robot_description.json的入口
def build_description(
    urdf_path: Path,##调用同一个urdf路径
    display_name: str | None = None,
    build_meta: dict | None = None,
) -> dict:
    """Build the robot description dictionary from *urdf_path*.

    Parameters
    ----------
    urdf_path:
        Absolute path to the source URDF.
    display_name:
        Human-readable robot name.  Defaults to the URDF ``<robot name>``
        attribute when ``None``.
    build_meta:
        Pre-computed ``_build`` metadata.  When ``None``, metadata is
        computed from *urdf_path* inside this function.
    """
    parsed = parse_urdf(urdf_path)
    joints = {}
    active_joint_list = []
    for joint in parsed["joints"]:
        mode = control_mode(joint)
        limits = dict(joint["limits"] or {})
        position_limited = joint["type"] != "continuous"
        if joint["type"] == "continuous":
            # Continuous joints accept any finite target. This finite display
            # range exists only for UI sliders and deterministic tests.
            limits.setdefault("lower", -math.pi)
            limits.setdefault("upper", math.pi)
        if mode in {"active", "mimic"} and not {"lower", "upper"} <= limits.keys():
            raise ValueError(
                f"Movable joint has no finite position limits: {joint['name']}"
            )
        spec = {
            "joint_name": joint["name"],
            "joint_type": joint["type"],
            "control_mode": mode,
            "type": joint["type"],
            "blender_object": joint["child"],
            "parent": joint["parent"],
            "child": joint["child"],
            **semantics(joint["name"]),
            "axis": joint["axis"],
            "origin": joint["origin"],
            "default": 0.0,
            "position_limited": position_limited,
            "limit": limits or None,
            "limits": limits or None,
        }
        mimic = joint["mimic"]
        if mimic is not None:
            spec.update({
                "mimic_source": mimic["joint"],
                "multiplier": mimic["multiplier"],
                "offset": mimic["offset"],
            })
        joints[joint["name"]] = spec
        if mode == "active":
            active_joint_list.append(joint["name"])

    if build_meta is None:
        build_meta = build_metadata(parsed["name"], urdf_path, PROJECT_ROOT)

    return {
        "_build": build_meta,
        "format_version": 3,
        "robot": {
            "id": parsed["name"],
            "display_name": display_name if display_name is not None else parsed["name"],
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
        "joint_count": len(joints),
        "active_joint_count": len(active_joint_list),
        "active_joint_list": active_joint_list,
        "joints": joints,
    }


def validate(description: dict) -> None:
    """Raise ``ValueError`` if *description* is structurally invalid."""
    # ----- _build -----------------------------------------------------------
    build = description.get("_build")
    if not isinstance(build, dict):
        raise ValueError("Missing or invalid _build section")
    required_meta = {"robot_id", "urdf_path", "urdf_sha256", "generator_version", "generated_at"}
    missing_meta = required_meta - set(build.keys())
    if missing_meta:
        raise ValueError(f"_build missing keys: {sorted(missing_meta)}")

    # ----- joints -----------------------------------------------------------
    joints = description["joints"]
    if not isinstance(joints, dict) or not joints:
        raise ValueError("joints must be a non-empty dict")
    if description["joint_count"] != len(joints):
        raise ValueError("joint_count does not match joints")
    active_joint_list = description.get("active_joint_list")
    if not isinstance(active_joint_list, list) or len(active_joint_list) != len(set(active_joint_list)):
        raise ValueError("active_joint_list must be a unique list")
    if description.get("active_joint_count") != len(active_joint_list):
        raise ValueError("active_joint_count does not match active_joint_list")

    for name, joint in joints.items():
        if joint.get("joint_name") != name:
            raise ValueError(f"joint_name does not match key: {name}")
        if joint.get("joint_type") != joint.get("type"):
            raise ValueError(f"joint_type/type mismatch: {name}")
        if not isinstance(joint.get("parent"), str) or not joint["parent"]:
            raise ValueError(f"Missing or invalid parent: {name}")
        if not isinstance(joint.get("child"), str) or not joint["child"]:
            raise ValueError(f"Missing or invalid child: {name}")
        if not isinstance(joint.get("blender_object"), str) or not joint["blender_object"]:
            raise ValueError(f"Missing or invalid blender_object: {name}")

        limits = joint.get("limits")
        mode = joint.get("control_mode")
        if mode not in {"active", "mimic", "fixed"}:
            raise ValueError(f"Invalid control_mode: {name}")
        if (name in active_joint_list) != (mode == "active"):
            raise ValueError(f"active_joint_list/control_mode mismatch: {name}")
        if mode in {"active", "mimic"}:
            if not isinstance(limits, dict):
                raise ValueError(f"Missing limits: {name}")
            lower = limits["lower"]
            upper = limits["upper"]
            if lower > upper:
                raise ValueError(f"Invalid limits: {name}")
            if lower > joint["default"] or joint["default"] > upper:
                raise ValueError(f"Default value is outside limits: {name}")
        elif limits is not None:
            raise ValueError(f"Fixed joint must have null limits: {name}")
        if not isinstance(joint.get("position_limited"), bool):
            raise ValueError(f"Missing position_limited flag: {name}")

        axis = joint.get("axis")
        if not isinstance(axis, list) or len(axis) != 3:
            raise ValueError(f"Invalid axis: {name}")
        if mode in {"active", "mimic"} and not any(axis):
            raise ValueError(f"Movable joint has zero axis: {name}")
        if mode == "mimic":
            source = joint.get("mimic_source")
            if source not in joints:
                raise ValueError(f"Mimic source does not exist: {name}")
            for field in ("multiplier", "offset"):
                value = joint.get(field)
                if not isinstance(value, (int, float)) or not math.isfinite(value):
                    raise ValueError(f"Invalid mimic {field}: {name}")

        origin = joint.get("origin")
        if not isinstance(origin, dict):
            raise ValueError(f"Missing origin: {name}")
        if len(origin.get("xyz", [])) != 3 or len(origin.get("rpy", [])) != 3:
            raise ValueError(f"Invalid origin: {name}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("urdf", nargs="?", type=Path, default=DEFAULT_URDF)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--display-name", type=str, default=None,
                        help="Human-readable robot name")
    parser.add_argument("--check", action="store_true",
                        help="Check output is current without writing")
    args = parser.parse_args()

    urdf_path = args.urdf.resolve()
    display_name = args.display_name
    if display_name is None and urdf_path == DEFAULT_URDF.resolve():
        configured_name = load_robot_config().get("display_name")
        display_name = configured_name if isinstance(configured_name, str) else None
    description = build_description(urdf_path, display_name=display_name)
    validate(description)
    rendered = json.dumps(description, ensure_ascii=False, indent=2) + "\n"
    if args.check:
        if not args.output.exists():
            raise SystemExit(f"Missing: {args.output}")
        existing = json.loads(args.output.read_text(encoding="utf-8"))
        # generated_at is a timestamp — ignore it for the comparison
        description["_build"]["generated_at"] = ""
        existing.get("_build", {})["generated_at"] = ""
        if existing != description:
            raise SystemExit(f"Out of date: {args.output}")
        print(f"Valid and current: {args.output} ({description['joint_count']} joints)")
        return
    args.output.write_text(rendered, encoding="utf-8")
    print(
        f"Wrote {args.output}: {description['joint_count']} joints, "
        f"{description['active_joint_count']} active"
    )


if __name__ == "__main__":
    main()
