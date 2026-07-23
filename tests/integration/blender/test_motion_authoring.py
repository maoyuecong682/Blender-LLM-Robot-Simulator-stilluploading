"""Exercise Motion Authoring through real Blender operators and robot objects."""

from __future__ import annotations

import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import bpy

PROJECT_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(PROJECT_ROOT))

from blender import start_blender_ui
from ui import motion_authoring_operators, robot_control_panel


def require_finished(result, operation: str) -> None:
    if "FINISHED" not in result:
        raise AssertionError(f"{operation} failed: {result}")


def main() -> None:
    start_blender_ui.main()
    state = bpy.context.scene.motion_authoring
    state.motion_name = "blender_authored_test"
    require_finished(bpy.ops.motion_author.new(), "New Motion")

    state.pose_name, state.pose_type = "idle", "stop"
    require_finished(bpy.ops.motion_author.capture_pose(), "Capture idle")

    manual = robot_control_panel.session()
    joint_name = next(iter(manual.joint_controller.joints))
    spec = manual.joint_controller.joints[joint_name]
    lower, upper = float(spec["limits"]["lower"]), float(spec["limits"]["upper"])
    target = lower + 0.65 * (upper - lower)
    manual.set_joint_value(joint_name, target)
    state.pose_name, state.pose_type = "raised", "pass_through"
    require_finished(bpy.ops.motion_author.capture_pose(), "Capture raised")

    project = motion_authoring_operators.authoring_session().get_project()
    if any(set(pose.joints) != set(project.joint_order) for pose in project.poses):
        raise AssertionError("Capture Pose did not store every controllable joint")

    state.segment_type = "transition"
    state.transition_from, state.transition_to = "idle", "raised"
    state.duration_us = 600_000
    require_finished(bpy.ops.motion_author.add_segment(), "Add Transition")
    require_finished(bpy.ops.motion_author.validate(), "Validate Motion")

    state.selected_pose = "idle"
    require_finished(bpy.ops.motion_author.load_pose(), "Load idle")
    if abs(manual.get_joint_value(joint_name)) > 1e-9:
        raise AssertionError("Load Pose did not restore the complete idle Pose")

    with TemporaryDirectory() as directory:
        path = Path(directory) / "blender_authored_test.motion.json"
        require_finished(
            bpy.ops.motion_author.export(filepath=str(path)), "Export Motion JSON"
        )
        document = json.loads(path.read_text(encoding="utf-8"))
        if document["motion_id"] != "blender_authored_test":
            raise AssertionError("Exported the wrong Motion Project")
        if "frame" in json.dumps(document).lower() or "fcurve" in json.dumps(document).lower():
            raise AssertionError("Export contains Blender animation data")
        require_finished(bpy.ops.motion_author.load(filepath=str(path)), "Load Motion")

    print(
        f"PASS: Motion Authoring captured {len(project.joint_order)} joints and exported through Blender"
    )


if __name__ == "__main__":
    main()
