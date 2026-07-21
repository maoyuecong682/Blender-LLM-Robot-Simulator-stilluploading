"""Pose behavior over non-zero defaults and different scalar joint types."""

from __future__ import annotations

import json
import math
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from controller.joint_controller import JointController
from controller.manual_pose_controller import ManualPoseController
from robot.generate_robot_description import build_description


PROJECT_ROOT = Path(__file__).resolve().parents[3]
FIXTURES = PROJECT_ROOT / "tests/fixtures/robots"


class RecordingInterface:
    def __init__(self):
        self.calls = []

    def set_joint_values(self, values, joints):
        self.calls.append(dict(values))


class PoseFixtureTest(unittest.TestCase):
    def pose_for(self, fixture: str, mutate=None):
        description = build_description(FIXTURES / fixture / "robot.urdf")
        if mutate:
            mutate(description)
        temporary = TemporaryDirectory()
        path = Path(temporary.name) / "description.json"
        path.write_text(json.dumps(description), encoding="utf-8")
        backend = RecordingInterface()
        pose = ManualPoseController(JointController(backend, path))
        self.addCleanup(temporary.cleanup)
        return pose, backend

    def test_nonzero_default_drives_new_and_reset_all(self):
        def set_default(description):
            next(iter(description["joints"].values()))["default"] = 0.4

        pose, backend = self.pose_for("minimal_revolute", set_default)
        name = next(iter(pose.values))
        self.assertEqual(pose.get_joint_value(name), 0.4)
        pose.set_joint_value(name, -0.3)
        pose.new_pose("Nonzero")
        self.assertEqual(pose.get_joint_value(name), 0.4)
        pose.set_joint_value(name, -0.2)
        pose.reset_all()
        self.assertEqual(pose.get_joint_value(name), 0.4)
        self.assertEqual(backend.calls[-1], {name: 0.4})

    def test_prismatic_pose_round_trip(self):
        pose, _ = self.pose_for("minimal_prismatic")
        name = next(iter(pose.values))
        pose.set_joint_value(name, 0.2)
        self.assertEqual(pose.get_joint_value(name), 0.2)

    def test_continuous_pose_accepts_multiple_turns(self):
        pose, _ = self.pose_for("minimal_continuous")
        name = next(iter(pose.values))
        target = 4 * math.pi
        pose.set_joint_value(name, target)
        self.assertEqual(pose.get_joint_value(name), target)


if __name__ == "__main__":
    unittest.main()
