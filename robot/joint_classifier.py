"""Shared URDF joint-type classification for build and Blender tools."""

from __future__ import annotations

from enum import Enum
from typing import Mapping


class JointClass(str, Enum):
    """Motion classes used by the simulator independently of URDF spelling."""

    FIXED = "fixed"
    ROTATIONAL = "rotational"
    LINEAR = "linear"
    PLANAR = "planar"
    FLOATING = "floating"


_URDF_TYPE_TO_CLASS = {
    "fixed": JointClass.FIXED,
    "revolute": JointClass.ROTATIONAL,
    "continuous": JointClass.ROTATIONAL,
    "prismatic": JointClass.LINEAR,
    "planar": JointClass.PLANAR,
    "floating": JointClass.FLOATING,
}

# The current controller accepts one scalar position per joint.  Planar and
# floating joints need multi-axis state and therefore cannot be exposed by it.
SCALAR_CONTROL_JOINT_TYPES = frozenset({"revolute", "continuous", "prismatic"})


def classify_joint_type(joint_type: str) -> JointClass:
    """Return the simulator motion class for a standard URDF joint type."""
    try:
        return _URDF_TYPE_TO_CLASS[joint_type]
    except KeyError as exc:
        raise ValueError(f"Unsupported URDF joint type: {joint_type!r}") from exc


def classify_joint(joint: Mapping[str, object]) -> JointClass:
    """Classify a parsed joint dictionary."""
    joint_type = joint.get("type")
    if not isinstance(joint_type, str):
        raise ValueError("Joint is missing a string 'type' field")
    return classify_joint_type(joint_type)


def is_controllable_joint(joint: Mapping[str, object]) -> bool:
    """Whether *joint* belongs in the scalar-position control interface."""
    joint_type = joint.get("type")
    if not isinstance(joint_type, str):
        raise ValueError("Joint is missing a string 'type' field")
    # Classify first so unknown types fail loudly instead of disappearing from
    # the generated control description by accident.
    classify_joint_type(joint_type)
    return joint_type in SCALAR_CONTROL_JOINT_TYPES and joint.get("mimic") is None


def control_mode(joint: Mapping[str, object]) -> str:
    """Return the command-layer mode derived entirely from URDF metadata."""
    joint_type = joint.get("type")
    if not isinstance(joint_type, str):
        raise ValueError("Joint is missing a string 'type' field")
    classify_joint_type(joint_type)
    if joint_type == "fixed":
        return "fixed"
    if joint.get("mimic") is not None:
        return "mimic"
    if joint_type in SCALAR_CONTROL_JOINT_TYPES:
        return "active"
    return "fixed"
