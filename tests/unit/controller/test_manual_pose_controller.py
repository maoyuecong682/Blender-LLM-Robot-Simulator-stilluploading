"""Unit tests for editable, robot-specific manual-pose sessions."""

from __future__ import annotations

import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch


PROJECT_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(PROJECT_ROOT))

from controller.joint_controller import JointController, UnknownJointError
from controller.manual_pose_controller import (
    ManualPoseController,
    PoseCompatibilityError,
    PoseFormatError,
)
from tests.support.robot_context import RobotTestContext


class RecordingInterface:
    def __init__(self) -> None:
        self.calls: list[dict[str, float]] = []

    def set_joint_values(self, values, joints) -> None:
        self.calls.append(dict(values))


class ManualPoseControllerTest(unittest.TestCase):
    def setUp(self) -> None:
        self.interface = RecordingInterface()
        self.context = RobotTestContext.load()
        self.joints = JointController(self.interface, self.context.description_path)
        self.pose = ManualPoseController(self.joints)
        self.joint = self.context.first_name()
        self.target = self.context.safe_value(self.joint)

    def test_session_starts_clean_at_controller_values(self) -> None:
        self.assertEqual(self.pose.name, "Untitled")
        self.assertFalse(self.pose.dirty)
        self.assertEqual(self.pose.get_joint_value(self.joint), self.joints.joints[self.joint]["default"])
        self.assertEqual(len(self.pose.values), self.joints.description["active_joint_count"])

    def test_edit_delegates_to_joint_controller_and_marks_dirty(self) -> None:
        self.pose.set_joint_value(self.joint, self.target)

        self.assertEqual(self.interface.calls[-1], {self.joint: self.target})
        self.assertEqual(self.pose.get_joint_value(self.joint), self.target)
        self.assertTrue(self.pose.dirty)
        self.assertEqual(self.pose.display_name, "Untitled *")

    def test_single_joint_edit_preserves_other_joint_state(self) -> None:
        try:
            first, second = self.context.two_names()
        except RuntimeError as error:
            self.skipTest(str(error))
        self.joint, other_joint = first, second
        other_pose_before = self.pose.get_joint_value(other_joint)
        other_controller_before = self.joints.get_joint_value(other_joint)

        target = self.context.safe_value(self.joint)
        self.pose.set_joint_value(self.joint, target)

        self.assertEqual(self.interface.calls[-1], {self.joint: target})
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
            self.pose.set_joint_values({self.joint: self.target, "missing_joint": 0.0})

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
        if not self.joints.joints[self.joint].get("position_limited", True):
            self.skipTest("Selected joint is continuous")
        upper = self.joints.joints[self.joint]["limits"]["upper"]
        self.pose.set_joint_value(self.joint, upper + 1.0, clamp=True)
        self.assertEqual(self.pose.get_joint_value(self.joint), upper)

    def test_reset_pose_restores_last_checkpoint(self) -> None:
        self.pose.set_joint_value(self.joint, self.target)
        self.pose.reset_pose()

        self.assertEqual(self.pose.get_joint_value(self.joint), self.joints.joints[self.joint]["default"])
        self.assertFalse(self.pose.dirty)

    def test_save_and_load_round_trip(self) -> None:
        with TemporaryDirectory() as directory:
            path = Path(directory) / "arms.json"
            self.pose.name = "Arms"
            self.pose.set_joint_value(self.joint, self.target)
            self.pose.save(path)

            self.assertFalse(self.pose.dirty)
            self.pose.set_joint_value(self.joint, self.context.value_at(self.joint, 0.45))
            self.pose.load(path)

            self.assertEqual(self.pose.name, "Arms")
            self.assertEqual(self.pose.get_joint_value(self.joint), self.target)
            self.assertFalse(self.pose.dirty)
            document = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(document["robot_id"], self.pose.robot_id)
            self.assertEqual(
                len(document["joints"]),
                self.joints.description["active_joint_count"],
            )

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
        self.pose.set_joint_value(self.joint, self.target)
        self.pose.new_pose("Fresh")

        self.assertEqual(self.pose.name, "Fresh")
        self.assertEqual(self.pose.get_joint_value(self.joint), self.joints.joints[self.joint]["default"])
        self.assertFalse(self.pose.dirty)

    def test_empty_pose_names_are_rejected(self) -> None:
        for name in ("", "   ", None):
            with self.subTest(name=name), self.assertRaises(PoseFormatError):
                self.pose.new_pose(name)
        self.pose.name = " "
        with TemporaryDirectory() as directory, self.assertRaises(PoseFormatError):
            self.pose.save(Path(directory) / "invalid.json")

    def test_failed_save_preserves_file_and_dirty_state(self) -> None:
        with TemporaryDirectory() as directory:
            path = Path(directory) / "pose.json"
            path.write_text("old-pose", encoding="utf-8")
            self.pose.set_joint_value(self.joint, self.target)
            with patch("pathlib.Path.write_text", side_effect=OSError("disk full")):
                with self.assertRaisesRegex(OSError, "disk full"):
                    self.pose.save(path)
            self.assertEqual(path.read_text(encoding="utf-8"), "old-pose")
            self.assertTrue(self.pose.dirty)
            self.assertIsNone(self.pose.source_path)

    def test_checkpoint_changes_only_on_new_save_and_load(self) -> None:
        initial = self.pose.checkpoint_values
        self.pose.set_joint_value(self.joint, self.target)
        self.assertEqual(self.pose.checkpoint_values, initial)
        with TemporaryDirectory() as directory:
            path = Path(directory) / "checkpoint.json"
            self.pose.save(path)
            saved = self.pose.checkpoint_values
            self.assertEqual(saved[self.joint], self.target)
            self.pose.set_joint_value(self.joint, self.context.value_at(self.joint, 0.45))
            self.pose.reset_pose()
            self.assertEqual(self.pose.values, saved)
            self.pose.reset_pose()
            self.assertEqual(self.pose.values, saved)

    def test_malformed_pose_documents_are_side_effect_free(self) -> None:
        base = self.pose.to_document()
        cases = []
        cases.append([])
        for mutate in (
            lambda d: d.pop("format_version"),
            lambda d: d.update(format_version=999),
            lambda d: d.pop("robot_id"),
            lambda d: d.update(name=""),
            lambda d: d.update(units={"angle": "degree"}),
            lambda d: d.update(joints=[]),
            lambda d: d["joints"].update(extra_joint=0.0),
            lambda d: d["joints"].update({self.joint: "bad"}),
        ):
            document = json.loads(json.dumps(base))
            mutate(document)
            cases.append(document)
        for index, document in enumerate(cases):
            with self.subTest(case=index), TemporaryDirectory() as directory:
                path = Path(directory) / "bad.json"
                path.write_text(json.dumps(document), encoding="utf-8")
                calls_before, values_before = len(self.interface.calls), self.pose.values
                with self.assertRaises((PoseFormatError, ValueError)):
                    self.pose.load(path)
                self.assertEqual(len(self.interface.calls), calls_before)
                self.assertEqual(self.pose.values, values_before)


if __name__ == "__main__":
    unittest.main()
