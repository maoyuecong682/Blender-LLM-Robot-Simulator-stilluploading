"""Strict validation for deterministic quintic motion files."""

from __future__ import annotations

import hashlib
import math
from math import comb
from pathlib import Path
from typing import Mapping


class MotionValidationError(ValueError):
    """Raised when a motion violates its format or robot contract."""


def _number(value: object, label: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise MotionValidationError(f"{label} must be numeric")
    result = float(value)
    if not math.isfinite(result):
        raise MotionValidationError(f"{label} must be finite")
    return result


def _endpoint(coefficients: list[float], derivative: int, at_end: bool, duration: float) -> float:
    values = list(coefficients)
    for _ in range(derivative):
        values = [(index + 1) * value for index, value in enumerate(values[1:])]
    raw = sum(values) if at_end else values[0]
    return raw / duration**derivative


def _bernstein_bounds(coefficients: list[float]) -> tuple[float, float]:
    degree = len(coefficients) - 1
    controls = [
        sum(coefficients[k] * comb(index, k) / comb(degree, k) for k in range(index + 1))
        for index in range(degree + 1)
    ]
    return min(controls), max(controls)


def validate_motion(
    data: Mapping[str, object],
    *,
    robot_description: Mapping[str, object] | None = None,
    urdf_path: str | Path | None = None,
    tolerance: float = 1e-9,
) -> None:
    """Validate schema, coverage, C2 continuity, limits, and optional identity."""
    if not isinstance(data, Mapping):
        raise MotionValidationError("Motion root must be an object")
    if data.get("format") != "robot-motion-quintic" or data.get("version") != 1:
        raise MotionValidationError("Unsupported motion format or version")
    if data.get("time_unit") != "second" or data.get("angle_unit") != "radian":
        raise MotionValidationError("Only second/radian units are supported")
    if data.get("float_model") != "IEEE-754 binary64":
        raise MotionValidationError("float_model must be IEEE-754 binary64")
    if data.get("interval_rule") != "left_closed_right_open_final_closed":
        raise MotionValidationError("Unsupported interval_rule")
    duration = _number(data.get("duration"), "duration")
    if duration <= 0.0:
        raise MotionValidationError("duration must be positive")
    joints = data.get("joints")
    if not isinstance(joints, list) or not joints or any(not isinstance(x, str) for x in joints):
        raise MotionValidationError("joints must be a non-empty string array")
    if len(joints) != len(set(joints)):
        raise MotionValidationError("joints must be unique")
    robot = data.get("robot")
    if not isinstance(robot, Mapping) or not isinstance(robot.get("id"), str):
        raise MotionValidationError("robot identity is missing")
    digest = robot.get("urdf_sha256")
    if not isinstance(digest, str) or len(digest) != 64:
        raise MotionValidationError("robot.urdf_sha256 must be a SHA-256 hex digest")
    try:
        int(digest, 16)
    except ValueError as error:
        raise MotionValidationError("robot.urdf_sha256 must be hexadecimal") from error
    playback = data.get("playback")
    if not isinstance(playback, Mapping) or playback.get("before") != "hold":
        raise MotionValidationError("playback.before must be hold")
    if playback.get("after") not in {"hold", "loop"}:
        raise MotionValidationError("playback.after must be hold or loop")

    segments = data.get("segments")
    if not isinstance(segments, list) or not segments:
        raise MotionValidationError("segments must be a non-empty array")
    previous = None
    for index, segment in enumerate(segments):
        if not isinstance(segment, Mapping):
            raise MotionValidationError(f"segment {index} must be an object")
        t0 = _number(segment.get("t0"), f"segment {index}.t0")
        t1 = _number(segment.get("t1"), f"segment {index}.t1")
        if t1 <= t0:
            raise MotionValidationError(f"segment {index} has a non-positive duration")
        expected_t0 = 0.0 if previous is None else float(previous["t1"])
        if abs(t0 - expected_t0) > tolerance:
            raise MotionValidationError(f"segment {index} does not exactly cover the timeline")
        coefficient_map = segment.get("coefficients")
        if not isinstance(coefficient_map, Mapping) or set(coefficient_map) != set(joints):
            raise MotionValidationError(f"segment {index} must contain every declared joint exactly once")
        for name in joints:
            raw = coefficient_map[name]
            if not isinstance(raw, list) or len(raw) != 6:
                raise MotionValidationError(f"segment {index}.{name} must have six coefficients")
            coefficients = [_number(value, f"segment {index}.{name}") for value in raw]
            if previous is not None:
                prior = [float(value) for value in previous["coefficients"][name]]
                for derivative in range(3):
                    left = _endpoint(prior, derivative, True, float(previous["t1"]) - float(previous["t0"]))
                    right = _endpoint(coefficients, derivative, False, t1 - t0)
                    if abs(left - right) > tolerance:
                        raise MotionValidationError(
                            f"{name} is not C2 continuous at t={t0} (derivative {derivative})"
                        )
        previous = segment
    if abs(float(segments[-1]["t1"]) - duration) > tolerance:
        raise MotionValidationError("segments must end at duration")

    markers = data.get("markers", [])
    if not isinstance(markers, list):
        raise MotionValidationError("markers must be an array")
    for index, marker in enumerate(markers):
        if not isinstance(marker, Mapping) or not isinstance(marker.get("label"), str):
            raise MotionValidationError(f"marker {index} must have a string label")
        marker_time = _number(marker.get("time"), f"marker {index}.time")
        if not 0.0 <= marker_time <= duration:
            raise MotionValidationError(f"marker {index} is outside the motion duration")

    if playback.get("loop_compatible"):
        first, last = segments[0], segments[-1]
        first_duration = float(first["t1"]) - float(first["t0"])
        last_duration = float(last["t1"]) - float(last["t0"])
        for name in joints:
            first_coefficients = [float(value) for value in first["coefficients"][name]]
            last_coefficients = [float(value) for value in last["coefficients"][name]]
            for derivative in range(3):
                start = _endpoint(first_coefficients, derivative, False, first_duration)
                end = _endpoint(last_coefficients, derivative, True, last_duration)
                if abs(start - end) > tolerance:
                    raise MotionValidationError(
                        f"{name} is not C2 continuous across the declared loop boundary"
                    )

    if robot_description is not None:
        description_joints = robot_description.get("joints")
        if not isinstance(description_joints, Mapping) or set(joints) != set(description_joints):
            raise MotionValidationError("motion joints do not exactly match Robot Description")
        build = robot_description.get("_build", {})
        if robot.get("id") != build.get("robot_id") or digest != build.get("urdf_sha256"):
            raise MotionValidationError("motion robot identity does not match Robot Description")
        for index, segment in enumerate(segments):
            for name in joints:
                spec = description_joints[name]
                if not spec.get("position_limited", True):
                    continue
                coefficients = [float(value) for value in segment["coefficients"][name]]
                low, high = _bernstein_bounds(coefficients)
                limits = spec["limits"]
                if low < float(limits["lower"]) - tolerance or high > float(limits["upper"]) + tolerance:
                    raise MotionValidationError(f"segment {index}.{name} may exceed position limits")
    if urdf_path is not None:
        actual = hashlib.sha256(Path(urdf_path).read_bytes()).hexdigest()
        if actual != digest:
            raise MotionValidationError("motion URDF SHA-256 does not match the supplied URDF")
