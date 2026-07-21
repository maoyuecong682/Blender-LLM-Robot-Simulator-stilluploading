from pathlib import Path
import sys
import unittest


PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "robot"))

from joint_classifier import (  # noqa: E402
    JointClass,
    classify_joint,
    classify_joint_type,
    is_controllable_joint,
)
from urdf_parser import parse_urdf  # noqa: E402


class JointClassifierTests(unittest.TestCase):
    def test_standard_urdf_types_are_classified(self) -> None:
        self.assertEqual(classify_joint_type("fixed"), JointClass.FIXED)
        self.assertEqual(classify_joint_type("revolute"), JointClass.ROTATIONAL)
        self.assertEqual(classify_joint_type("continuous"), JointClass.ROTATIONAL)
        self.assertEqual(classify_joint_type("prismatic"), JointClass.LINEAR)
        self.assertEqual(classify_joint_type("planar"), JointClass.PLANAR)
        self.assertEqual(classify_joint_type("floating"), JointClass.FLOATING)

    def test_fixed_is_not_exposed_to_scalar_control(self) -> None:
        self.assertFalse(is_controllable_joint({"type": "fixed"}))
        self.assertTrue(is_controllable_joint({"type": "revolute"}))
        self.assertTrue(is_controllable_joint({"type": "continuous"}))
        self.assertTrue(is_controllable_joint({"type": "prismatic"}))

    def test_unitree_fixed_joints_remain_in_parsed_hierarchy(self) -> None:
        urdf = PROJECT_ROOT / "urdf/unitree_g1/g1_29dof_mode_11.urdf"
        robot = parse_urdf(urdf)
        fixed = [joint for joint in robot["joints"] if classify_joint(joint) is JointClass.FIXED]
        controllable = [joint for joint in robot["joints"] if is_controllable_joint(joint)]

        self.assertEqual(len(robot["joints"]), 37)
        self.assertEqual(len(fixed), 8)
        self.assertEqual(len(controllable), 29)
        self.assertTrue(all(joint["child"] for joint in fixed))

    def test_unknown_type_is_not_silently_filtered(self) -> None:
        with self.assertRaisesRegex(ValueError, "Unsupported URDF joint type"):
            is_controllable_joint({"type": "mystery"})


if __name__ == "__main__":
    unittest.main()
