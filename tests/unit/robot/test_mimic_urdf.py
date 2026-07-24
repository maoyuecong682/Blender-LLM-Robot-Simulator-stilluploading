from pathlib import Path
import unittest

from robot.generate_robot_description import build_description, validate
from robot.urdf_parser import parse_urdf
from controller.joint_controller import JointController, MimicJointControlError


PROJECT_ROOT = Path(__file__).resolve().parents[3]
URDF = PROJECT_ROOT / "urdf/labubu_10cm/labubu_10cm.urdf"
DESCRIPTION = PROJECT_ROOT / "robot/labubu_10cm_description.json"


class RecordingInterface:
    def __init__(self):
        self.values = None

    def set_joint_values(self, values, joints):
        self.values = dict(values)


class MimicUrdfTests(unittest.TestCase):
    def test_parser_and_description_preserve_mimic_constraints(self):
        parsed = parse_urdf(URDF)
        parsed_mimics = {
            joint["name"]: joint["mimic"]
            for joint in parsed["joints"]
            if joint["mimic"] is not None
        }
        self.assertTrue(parsed_mimics)

        description = build_description(URDF)
        validate(description)
        self.assertEqual(
            description["active_joint_list"],
            [
                name for name, spec in description["joints"].items()
                if spec["control_mode"] == "active"
            ],
        )
        for name, mimic in parsed_mimics.items():
            spec = description["joints"][name]
            self.assertEqual(spec["control_mode"], "mimic")
            self.assertEqual(spec["mimic_source"], mimic["joint"])
            self.assertEqual(spec["multiplier"], mimic["multiplier"])
            self.assertEqual(spec["offset"], mimic["offset"])

    def test_fixed_joints_are_retained_but_not_active(self):
        description = build_description(URDF)
        fixed = {
            name for name, spec in description["joints"].items()
            if spec["control_mode"] == "fixed"
        }
        self.assertTrue(fixed)
        self.assertTrue(fixed.isdisjoint(description["active_joint_list"]))

    def test_controller_rejects_slave_and_expands_master(self):
        interface = RecordingInterface()
        controller = JointController(interface, DESCRIPTION)
        slave, spec = next(
            (name, spec) for name, spec in controller.all_joints.items()
            if spec["control_mode"] == "mimic"
        )
        with self.assertRaises(MimicJointControlError):
            controller.set_joint_value(slave, 0.0)
        master = spec["mimic_source"]
        limits = controller.joints[master]["limits"]
        target = limits["lower"] + 0.25 * (limits["upper"] - limits["lower"])
        controller.set_joint_value(master, target)
        self.assertAlmostEqual(
            interface.values[slave],
            spec["multiplier"] * target + spec["offset"],
        )


if __name__ == "__main__":
    unittest.main()
