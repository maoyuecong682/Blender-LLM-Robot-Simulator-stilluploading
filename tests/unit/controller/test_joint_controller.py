"""Unit tests for Blender-independent joint command validation."""

from __future__ import annotations

import math
from pathlib import Path
import sys
import unittest


PROJECT_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(PROJECT_ROOT))

from controller.joint_controller import (
    JointControlError,
    JointController,
    JointLimitError,
    UnknownJointError,
    MimicJointControlError,
)
from tests.support.robot_context import RobotTestContext


class RecordingInterface:
    """Minimal backend that records calls without importing Blender."""

    def __init__(self) -> None:
        self.calls: list[tuple[dict[str, float], dict[str, dict]]] = []

    def set_joint_values(self, values, joints) -> None:
        self.calls.append((dict(values), dict(joints)))


class JointControllerTest(unittest.TestCase):
    def setUp(self) -> None:
        self.interface = RecordingInterface()
        self.context = RobotTestContext.load()
        self.controller = JointController(self.interface, self.context.description_path)
        self.joint = self.context.first_name()
        self.target = self.context.safe_value(self.joint)

    def test_single_joint_command_reaches_backend(self) -> None:
        self.controller.set_joint_value(self.joint, self.target)

        values, specs = self.interface.calls[-1]
        self.assertEqual(values, {self.joint: self.target})
        self.assertIn(self.joint, specs)
        self.assertEqual(self.controller.get_joint_value(self.joint), self.target)

    def test_multiple_joint_command_is_sent_once(self) -> None:
        try:
            first, second = self.context.two_names()
        except RuntimeError as error:
            self.skipTest(str(error))
        targets = {first: self.context.safe_value(first), second: self.context.safe_value(second)}
        self.controller.set_joint_values(targets)

        self.assertEqual(len(self.interface.calls), 1)
        self.assertEqual(self.interface.calls[0][0], targets)

    def test_unknown_joint_is_rejected_before_backend_call(self) -> None:
        with self.assertRaises(UnknownJointError):
            self.controller.set_joint_value("missing_joint", 0.0)
        self.assertEqual(self.interface.calls, [])

    def test_invalid_values_are_rejected(self) -> None:
        for value in (True, "1.0", math.inf, math.nan):
            with self.subTest(value=value):
                with self.assertRaises(JointControlError):
                    self.controller.set_joint_value(self.joint, value)
        self.assertEqual(self.interface.calls, [])

    def test_out_of_range_value_is_rejected(self) -> None:
        if not self.controller.joints[self.joint].get("position_limited", True):
            self.skipTest("Selected joint is continuous")
        upper = self.controller.joints[self.joint]["limits"]["upper"]
        with self.assertRaises(JointLimitError):
            self.controller.set_joint_value(self.joint, upper + 1.0)
        self.assertEqual(self.interface.calls, [])

    def test_clamp_limits_value(self) -> None:
        if not self.controller.joints[self.joint].get("position_limited", True):
            self.skipTest("Selected joint is continuous")
        upper = self.controller.joints[self.joint]["limits"]["upper"]
        self.controller.set_joint_value(self.joint, upper + 1.0, clamp=True)
        self.assertEqual(self.interface.calls[-1][0][self.joint], upper)

    def test_invalid_batch_is_atomic(self) -> None:
        with self.assertRaises(UnknownJointError):
            self.controller.set_joint_values(
                {self.joint: self.target, "missing_joint": 0.0}
            )
        self.assertEqual(self.interface.calls, [])
        self.assertEqual(self.controller.get_joint_value(self.joint), 0.0)

    def test_apply_command_and_reset(self) -> None:
        self.controller.apply_command({"joints": {self.joint: self.target}})
        self.controller.reset_joint(self.joint)

        default = self.controller.joints[self.joint]["default"]
        self.assertEqual(self.interface.calls[-1][0], {self.joint: default})
        self.assertEqual(self.controller.get_joint_value(self.joint), default)

    def test_reset_all_sends_every_joint_default(self) -> None:
        self.controller.reset_all_joints()
        values = self.interface.calls[-1][0]

        self.assertEqual(len(values), self.controller.description["active_joint_count"])
        self.assertEqual(values, {
            name: spec["default"] for name, spec in self.controller.joints.items()
        })

    def test_mimic_joint_is_rejected_and_master_expands_it(self) -> None:
        mimic_items = [
            (name, spec) for name, spec in self.controller.all_joints.items()
            if spec["control_mode"] == "mimic"
        ]
        if not mimic_items:
            self.skipTest("Active robot has no mimic joint")
        slave, spec = mimic_items[0]
        with self.assertRaisesRegex(
            MimicJointControlError,
            "This joint is a mimic joint and cannot be controlled directly",
        ):
            self.controller.set_joint_value(slave, 0.0)
        master = spec["mimic_source"]
        target = self.context.safe_value(master)
        self.controller.set_joint_value(master, target)
        values = self.interface.calls[-1][0]
        self.assertAlmostEqual(
            values[slave],
            spec["multiplier"] * target + spec["offset"],
        )


if __name__ == "__main__":
    unittest.main()
