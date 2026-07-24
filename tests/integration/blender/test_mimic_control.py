"""Labubu mimic integration: active-only UI plus derived Blender targets."""

from pathlib import Path
import sys

PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import bpy

from controller.joint_controller import create_blender_controller
from controller.manual_pose_controller import ManualPoseController
from ui import robot_control_panel


description = PROJECT_ROOT / "robot/labubu_10cm_description.json"
controller = create_blender_controller(description)
robot_control_panel._SESSION = ManualPoseController(controller)


class AllJoints:
    body_part = "all"
    side = "all"


assert robot_control_panel.filtered_joint_names(AllJoints()) == controller.active_joint_list

for slave, spec in controller.all_joints.items():
    if spec["control_mode"] != "mimic":
        continue
    master = spec["mimic_source"]
    limits = controller.joints[master]["limits"]
    target = limits["lower"] + 0.25 * (limits["upper"] - limits["lower"])
    controller.set_joint_value(master, target)
    expected = spec["multiplier"] * target + spec["offset"]
    obj = bpy.data.objects[spec["blender_object"]]
    assert abs(float(obj["joint_target"]) - expected) < 1e-9

print("POPProject mimic Blender/UI integration: OK")
