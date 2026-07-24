"""Select test data dynamically from the active Robot Description and URDF."""

from __future__ import annotations

import json
import hashlib
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from robot.project_config import project_path


@dataclass(frozen=True)
class RobotTestContext:
    urdf_path: Path
    description_path: Path
    description: dict

    @classmethod
    def load(cls) -> "RobotTestContext":
        description_path = project_path("description")
        description = json.loads(description_path.read_text(encoding="utf-8"))
        joints = description.get("joints")
        if not isinstance(joints, dict) or not joints:
            raise RuntimeError("Active Robot Description has no controllable joints")
        urdf_path = project_path("urdf")
        actual_hash = hashlib.sha256(urdf_path.read_bytes()).hexdigest()
        if description.get("_build", {}).get("urdf_sha256") != actual_hash:
            raise RuntimeError("Robot Description is stale; run robot/build_robot_assets.py")
        return cls(urdf_path, description_path, description)

    @property
    def joints(self) -> dict[str, dict]:
        return {
            name: self.description["joints"][name]
            for name in self.description["active_joint_list"]
        }

    @property
    def names(self) -> list[str]:
        return list(self.joints)

    def first_name(self, predicate: Callable[[dict], bool] | None = None) -> str:
        for name, spec in self.joints.items():
            if predicate is None or predicate(spec):
                return name
        raise RuntimeError("Active robot has no joint matching the test capability")

    def two_names(self) -> tuple[str, str]:
        if len(self.names) < 2:
            raise RuntimeError("Active robot needs two controllable joints for this test")
        return self.names[0], self.names[1]

    def value_at(self, name: str, fraction: float) -> float:
        limits = self.joints[name]["limits"]
        lower, upper = float(limits["lower"]), float(limits["upper"])
        return lower + float(fraction) * (upper - lower)

    def safe_value(self, name: str) -> float:
        """Return an interior value that normally differs from the default."""
        spec = self.joints[name]
        default = float(spec["default"])
        candidates = (self.value_at(name, 0.65), self.value_at(name, 0.35))
        return next((value for value in candidates if abs(value - default) > 1e-6), default)

    def different_filter_joint(self, name: str) -> str | None:
        source = self.joints[name]
        for candidate, spec in self.joints.items():
            if candidate != name and (
                spec.get("part") != source.get("part")
                or spec.get("side") != source.get("side")
            ):
                return candidate
        return None
