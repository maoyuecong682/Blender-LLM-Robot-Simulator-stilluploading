"""Tests for continuous trajectory evaluation and validation."""

from __future__ import annotations

import copy
from pathlib import Path
import unittest

from motion.trajectory import Motion, MotionFormatError
from motion.validation import MotionValidationError, validate_motion
from robot.generate_robot_description import build_description

PROJECT_ROOT = Path(__file__).resolve().parents[3]
URDF_PATH = PROJECT_ROOT / "urdf/labubu_10cm/labubu_10cm.urdf"


def legacy_continuous_fixture(description: dict) -> dict:
    """Build a small legacy quintic document independently of authored motions."""
    joints = list(description["joints"])
    target = {
        "joint_yaw": 0.2,
        "joint_roll": 0.1,
        "joint_eye_left": 0.03,
        "joint_eye_right": 0.03,
        "joint_arm_left": -0.4,
        "joint_arm_right": 0.4,
    }

    def coefficients(start: float, end: float) -> list[float]:
        delta = end - start
        return [start, 0.0, 0.0, 10 * delta, -15 * delta, 6 * delta]

    zero = {name: 0.0 for name in joints}
    return {
        "format": "robot-motion-quintic",
        "version": 1,
        "name": "legacy_evaluator_fixture",
        "duration": 2.0,
        "time_unit": "second",
        "angle_unit": "radian",
        "float_model": "IEEE-754 binary64",
        "robot": {
            "id": description["_build"]["robot_id"],
            "urdf": "urdf/labubu_10cm/labubu_10cm.urdf",
            "urdf_sha256": description["_build"]["urdf_sha256"],
        },
        "joints": joints,
        "interval_rule": "left_closed_right_open_final_closed",
        "playback": {"before": "hold", "after": "hold", "loop_compatible": True},
        "segments": [
            {
                "t0": 0.0,
                "t1": 1.0,
                "coefficients": {
                    name: coefficients(zero[name], target[name]) for name in joints
                },
            },
            {
                "t0": 1.0,
                "t1": 2.0,
                "coefficients": {
                    name: coefficients(target[name], zero[name]) for name in joints
                },
            },
        ],
    }


class TrajectoryTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.description = build_description(URDF_PATH)
        cls.data = legacy_continuous_fixture(cls.description)

    def test_delivered_motion_passes_robot_and_hash_validation(self) -> None:
        validate_motion(
            self.data,
            robot_description=self.description,
            urdf_path=URDF_PATH,
        )

    def test_every_joint_starts_and_ends_at_zero(self) -> None:
        motion = Motion(self.data)
        self.assertEqual(motion.evaluate(0.0), {name: 0.0 for name in motion.joint_names})
        for value in motion.evaluate(motion.duration).values():
            self.assertAlmostEqual(value, 0.0, places=12)

    def test_boundary_uses_next_segment_and_is_continuous(self) -> None:
        motion = Motion(self.data)
        at_boundary = motion.evaluate(1.0)
        self.assertAlmostEqual(at_boundary["joint_arm_right"], 0.4)
        before = motion.evaluate(1.0 - 1e-7)
        after = motion.evaluate(1.0 + 1e-7)
        for name in motion.joint_names:
            self.assertAlmostEqual(before[name], after[name], places=10)

    def test_hold_and_explicit_loop_semantics(self) -> None:
        motion = Motion(self.data)
        self.assertEqual(motion.evaluate(-2.0), motion.evaluate(0.0))
        self.assertEqual(motion.evaluate(9.0), motion.evaluate(2.0))
        self.assertEqual(motion.evaluate(2.75, loop=True), motion.evaluate(0.75))

    def test_rejects_non_finite_time(self) -> None:
        with self.assertRaises(MotionFormatError):
            Motion(self.data).evaluate(float("nan"))

    def test_rejects_gap_and_missing_joint(self) -> None:
        broken = copy.deepcopy(self.data)
        broken["segments"][1]["t0"] += 0.01
        with self.assertRaises(MotionValidationError):
            validate_motion(broken)
        broken = copy.deepcopy(self.data)
        del broken["segments"][0]["coefficients"]["joint_yaw"]
        with self.assertRaises(MotionValidationError):
            validate_motion(broken)

    def test_rejects_c2_discontinuity_and_limit_violation(self) -> None:
        broken = copy.deepcopy(self.data)
        broken["segments"][1]["coefficients"]["joint_yaw"][1] = 0.1
        with self.assertRaises(MotionValidationError):
            validate_motion(broken)
        broken = copy.deepcopy(self.data)
        broken["segments"][0]["coefficients"]["joint_eye_left"][3] = 10.0
        with self.assertRaises(MotionValidationError):
            validate_motion(broken, robot_description=self.description)


if __name__ == "__main__":
    unittest.main()
