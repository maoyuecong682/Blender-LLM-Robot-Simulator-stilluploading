"""Load and evaluate normalized-time quintic joint trajectories."""

from __future__ import annotations

from bisect import bisect_right
import json
import math
from pathlib import Path
from typing import Mapping


class MotionFormatError(ValueError):
    """Raised when motion data cannot be evaluated deterministically."""


class Motion:
    """Immutable-in-practice evaluator for a validated motion document."""

    def __init__(self, data: Mapping[str, object]) -> None:
        if not isinstance(data, Mapping):
            raise MotionFormatError("Motion root must be an object")
        self.data = data
        try:
            self.duration = float(data["duration"])
            self.joint_names = tuple(data["joints"])
            self.segments = tuple(data["segments"])
            self.after = data["playback"]["after"]
            self.before = data["playback"]["before"]
        except (KeyError, TypeError, ValueError) as error:
            raise MotionFormatError("Motion is missing evaluator fields") from error
        if not self.segments:
            raise MotionFormatError("Motion must contain at least one segment")
        self._ends = tuple(float(segment["t1"]) for segment in self.segments)

    def _playback_time(self, time: float, loop: bool | None) -> float:
        if isinstance(time, bool) or not isinstance(time, (int, float)):
            raise MotionFormatError("Evaluation time must be numeric")
        time = float(time)
        if not math.isfinite(time):
            raise MotionFormatError("Evaluation time must be finite")
        should_loop = self.after == "loop" if loop is None else loop
        if should_loop and self.duration > 0.0:
            return time % self.duration
        return min(max(time, 0.0), self.duration)

    def evaluate(self, time: float, *, loop: bool | None = None) -> dict[str, float]:
        """Return all absolute joint angles at *time*.

        Segments are [t0, t1), except the final segment which includes t1.
        Horner evaluation fixes operation order across Python hosts.
        """
        time = self._playback_time(time, loop)
        index = min(bisect_right(self._ends, time), len(self.segments) - 1)
        segment = self.segments[index]
        t0, t1 = float(segment["t0"]), float(segment["t1"])
        u = (time - t0) / (t1 - t0)
        result = {}
        for name in self.joint_names:
            coefficients = segment["coefficients"][name]
            value = float(coefficients[5])
            for coefficient in reversed(coefficients[:5]):
                value = value * u + float(coefficient)
            result[name] = value
        return result


def load_motion(path: str | Path) -> Motion:
    """Load JSON from *path*; structural/robot checks live in validation.py."""
    path = Path(path)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as error:
        raise MotionFormatError(f"Motion file not found: {path}") from error
    except json.JSONDecodeError as error:
        raise MotionFormatError(f"Invalid motion JSON: {path}: {error}") from error
    return Motion(data)
