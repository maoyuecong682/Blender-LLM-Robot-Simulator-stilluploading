"""Unit tests for editable, robot-specific manual-pose sessions."""

from __future__ import annotations

import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest


PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from controller.joint_controller import JointController, UnknownJointError
from controller.manual_pose_controller import (
    ManualPoseController,
    PoseCompatibilityError,
    PoseFormatError,
)


class RecordingInterface:
    def __init__(self) -> None:
        self.calls: list[dict[str, float]] = []

    def set_joint_values(self, values, joints) -> None:
        self.calls.append(dict(values))


class ManualPoseControllerTest(unittest.TestCase):
    def setUp(self) -> None:
        self.interface = RecordingInterface()
        self.joints = JointController(self.interface)
        self.pose = ManualPoseController(self.joints)
        self.joint = "left_elbow_joint"

    def test_session_starts_clean_at_controller_values(self) -> None:
        self.assertEqual(self.pose.name, "Untitled")
        self.assertFalse(self.pose.dirty)
        self.assertEqual(self.pose.get_joint_value(self.joint), 0.0)
        self.assertEqual(len(self.pose.values), self.joints.description["joint_count"])

    def test_edit_delegates_to_joint_controller_and_marks_dirty(self) -> None:
        self.pose.set_joint_value(self.joint, 1.0)

        self.assertEqual(self.interface.calls[-1], {self.joint: 1.0})
        self.assertEqual(self.pose.get_joint_value(self.joint), 1.0)
        self.assertTrue(self.pose.dirty)
        self.assertEqual(self.pose.display_name, "Untitled *")

    def test_single_joint_edit_preserves_other_joint_state(self) -> None:
        other_joint = "right_elbow_joint"
        other_pose_before = self.pose.get_joint_value(other_joint)
        other_controller_before = self.joints.get_joint_value(other_joint)

        self.pose.set_joint_value(self.joint, 1.0)

        self.assertEqual(self.interface.calls[-1], {self.joint: 1.0})
        self.assertEqual(self.pose.get_joint_value(other_joint), other_pose_before)
        self.assertEqual(
            self.joints.get_joint_value(other_joint), other_controller_before
        )

    def test_invalid_batch_preserves_all_layers(self) -> None:
        pose_before = self.pose.values
        controller_before = {
            name: self.joints.get_joint_value(name)
            for name in self.joints.joints
        }

        with self.assertRaises(UnknownJointError):
            self.pose.set_joint_values({self.joint: 1.0, "missing_joint": 0.0})

        self.assertEqual(self.interface.calls, [])
        self.assertEqual(self.pose.values, pose_before)
        self.assertEqual(
            {
                name: self.joints.get_joint_value(name)
                for name in self.joints.joints
            },
            controller_before,
        )
        self.assertFalse(self.pose.dirty)

    def test_clamped_value_is_read_back(self) -> None:
        upper = self.joints.joints[self.joint]["limits"]["upper"]
        self.pose.set_joint_value(self.joint, upper + 1.0, clamp=True)
        self.assertEqual(self.pose.get_joint_value(self.joint), upper)

    def test_reset_pose_restores_last_checkpoint(self) -> None:
        self.pose.set_joint_value(self.joint, 1.0)
        self.pose.reset_pose()

        self.assertEqual(self.pose.get_joint_value(self.joint), 0.0)
        self.assertFalse(self.pose.dirty)

    def test_save_and_load_round_trip(self) -> None:
        with TemporaryDirectory() as directory:
            path = Path(directory) / "arms.json"
            self.pose.name = "Arms"
            self.pose.set_joint_value(self.joint, 1.0)
            self.pose.save(path)

            self.assertFalse(self.pose.dirty)
            self.pose.set_joint_value(self.joint, 0.5)
            self.pose.load(path)

            self.assertEqual(self.pose.name, "Arms")
            self.assertEqual(self.pose.get_joint_value(self.joint), 1.0)
            self.assertFalse(self.pose.dirty)
            document = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(document["robot_id"], self.pose.robot_id)
            self.assertEqual(len(document["joints"]), 29)

    def test_other_robot_pose_is_rejected_before_movement(self) -> None:
        with TemporaryDirectory() as directory:
            path = Path(directory) / "other.json"
            document = self.pose.to_document()
            document["robot_id"] = "labubu"
            path.write_text(json.dumps(document), encoding="utf-8")
            call_count = len(self.interface.calls)

            with self.assertRaises(PoseCompatibilityError):
                self.pose.load(path)
            self.assertEqual(len(self.interface.calls), call_count)

    def test_incomplete_pose_is_rejected(self) -> None:
        with TemporaryDirectory() as directory:
            path = Path(directory) / "incomplete.json"
            document = self.pose.to_document()
            document["joints"].pop(self.joint)
            path.write_text(json.dumps(document), encoding="utf-8")

            with self.assertRaises(PoseFormatError):
                self.pose.load(path)

    def test_new_pose_restores_description_defaults(self) -> None:
        self.pose.set_joint_value(self.joint, 1.0)
        self.pose.new_pose("Fresh")

        self.assertEqual(self.pose.name, "Fresh")
        self.assertEqual(self.pose.get_joint_value(self.joint), 0.0)
        self.assertFalse(self.pose.dirty)


if __name__ == "__main__":
    unittest.main()
