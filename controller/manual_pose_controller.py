"""Editable manual-pose sessions built on top of :mod:`joint_controller`."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Mapping
import uuid

from controller.joint_controller import (
    DEFAULT_DESCRIPTION_PATH,
    JointController,
    create_blender_controller,
)


POSE_FORMAT_VERSION = 1


class ManualPoseError(ValueError):
    """Base error for manual-pose files and operations."""


class PoseFormatError(ManualPoseError):
    """Raised when a pose file does not follow the manual-pose contract."""


class PoseCompatibilityError(ManualPoseError):
    """Raised when a pose belongs to a different robot description."""


class ManualPoseController:
    """Maintain an editable pose while delegating movement to JointController.

    Robot Description remains immutable. Pose values are absolute joint targets
    relative to each joint's Description-backed URDF zero position.
    """

    @staticmethod
    def _validated_name(name: object) -> str:
        if not isinstance(name, str) or not name.strip():
            raise PoseFormatError("Pose name must be a non-empty string")
        return name

    def __init__(self, joint_controller: JointController) -> None:
        self.joint_controller = joint_controller
        self.robot_id = self._robot_id()
        self.name = "Untitled"
        self.source_path: Path | None = None
        self._values = self._controller_values()
        self._saved_values = self._values.copy()
        self._dirty = False

    def _robot_id(self) -> str:
        robot = self.joint_controller.description.get("robot")
        robot_id = robot.get("id") if isinstance(robot, dict) else None
        if not isinstance(robot_id, str) or not robot_id:
            raise PoseFormatError("Robot Description must contain robot.id")
        return robot_id

    def _controller_values(self) -> dict[str, float]:
        return {
            name: self.joint_controller.get_joint_value(name)
            for name in self.joint_controller.joints
        }

    @property
    def dirty(self) -> bool:
        return self._dirty

    @property
    def display_name(self) -> str:
        return f"{self.name} *" if self.dirty else self.name

    @property
    def values(self) -> dict[str, float]:
        return self._values.copy()

    @property
    def checkpoint_values(self) -> dict[str, float]:
        """Return the last saved/loaded pose targets for behavior dispatch."""
        return self._saved_values.copy()

    def validate_values(self, values: Mapping[str, float], *, clamp: bool = False) -> dict[str, float]:
        """Expose the BehaviorExecutor joint-manager validation contract."""
        return self.joint_controller.validate_values(values, clamp=clamp)

    def apply_validated_values(self, values: Mapping[str, float]) -> None:
        """Apply a validated Behavior and keep the editable pose in sync."""
        self.joint_controller.apply_validated_values(values)
        for name in values:
            self._values[name] = self.joint_controller.get_joint_value(name)
        self._dirty = self._values != self._saved_values

    def get_joint_value(self, joint_name: str) -> float:
        # Let JointController provide the standard unknown-joint error.
        if joint_name not in self._values:
            self.joint_controller.get_joint_value(joint_name)
        return self._values[joint_name]

    def set_joint_value(
        self,
        joint_name: str,
        value: float,
        *,
        clamp: bool = False,
    ) -> None:
        self.set_joint_values({joint_name: value}, clamp=clamp)

    def set_joint_values(
        self,
        values: Mapping[str, float],
        *,
        clamp: bool = False,
    ) -> None:
        self.joint_controller.set_joint_values(values, clamp=clamp)
        # Read back values because clamp may have changed the submitted targets.
        for name in values:
            self._values[name] = self.joint_controller.get_joint_value(name)
        self._dirty = self._values != self._saved_values

    def new_pose(self, name: str = "Untitled") -> None:
        """Start a clean session at the Description defaults."""
        name = self._validated_name(name)
        defaults = {
            joint_name: float(spec["default"])
            for joint_name, spec in self.joint_controller.joints.items()
        }
        self.joint_controller.set_joint_values(defaults)
        self.name = name
        self.source_path = None
        self._values = defaults
        self._saved_values = defaults.copy()
        self._dirty = False

    def reset_joint(self, joint_name: str) -> None:
        self.joint_controller.reset_joint(joint_name)
        self._values[joint_name] = self.joint_controller.get_joint_value(joint_name)
        self._dirty = self._values != self._saved_values

    def reset_pose(self) -> None:
        """Restore values from the last new, load, or save checkpoint."""
        self.joint_controller.set_joint_values(self._saved_values)
        self._values = self._saved_values.copy()
        self._dirty = False

    def reset_all(self) -> None:
        """Restore all Description defaults while keeping this session open."""
        defaults = {
            joint_name: float(spec["default"])
            for joint_name, spec in self.joint_controller.joints.items()
        }
        self.joint_controller.set_joint_values(defaults)
        self._values = defaults
        self._dirty = self._values != self._saved_values

    def to_document(self) -> dict:
        return {
            "format_version": POSE_FORMAT_VERSION,
            "robot_id": self.robot_id,
            "name": self.name,
            "units": {"angle": "radian"},
            "joints": self._values.copy(),
        }

    def save(self, path: Path) -> None:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        self._validated_name(self.name)
        rendered = json.dumps(self.to_document(), ensure_ascii=False, indent=2) + "\n"
        temporary = path.with_name(f".{path.name}.{uuid.uuid4().hex}.tmp")
        try:
            temporary.write_text(rendered, encoding="utf-8")
            os.replace(temporary, path)
        finally:
            temporary.unlink(missing_ok=True)
        self.source_path = path.resolve()
        self._saved_values = self._values.copy()
        self._dirty = False

    def load(self, path: Path, *, clamp: bool = False) -> None:
        path = Path(path)
        try:
            document = json.loads(path.read_text(encoding="utf-8"))
        except FileNotFoundError as error:
            raise PoseFormatError(f"Pose file not found: {path}") from error
        except json.JSONDecodeError as error:
            raise PoseFormatError(f"Invalid pose JSON: {path}: {error}") from error

        values = self._validated_document(document)
        # JointController validates the complete batch before moving the robot.
        self.joint_controller.set_joint_values(values, clamp=clamp)
        applied = {
            name: self.joint_controller.get_joint_value(name)
            for name in self.joint_controller.joints
        }
        self.name = document["name"]
        self.source_path = path.resolve()
        self._values = applied
        self._saved_values = applied.copy()
        self._dirty = False

    def _validated_document(self, document: object) -> Mapping[str, float]:
        if not isinstance(document, dict):
            raise PoseFormatError("Pose document must be a JSON object")
        if document.get("format_version") != POSE_FORMAT_VERSION:
            raise PoseFormatError(
                f"Unsupported pose format_version: {document.get('format_version')!r}"
            )
        if document.get("robot_id") != self.robot_id:
            raise PoseCompatibilityError(
                f"Pose robot_id {document.get('robot_id')!r} does not match "
                f"{self.robot_id!r}"
            )
        self._validated_name(document.get("name"))
        units = document.get("units")
        if not isinstance(units, dict) or units.get("angle") != "radian":
            raise PoseFormatError("Pose angle unit must be radian")
        values = document.get("joints")
        if not isinstance(values, dict) or set(values) != set(self.joint_controller.joints):
            raise PoseFormatError("Pose joints must exactly match the current robot")
        return values


def create_blender_manual_pose_controller(
    description_path: Path = DEFAULT_DESCRIPTION_PATH,
) -> ManualPoseController:
    """Create a manual-pose session backed by the Blender joint interface."""
    return ManualPoseController(create_blender_controller(description_path))
