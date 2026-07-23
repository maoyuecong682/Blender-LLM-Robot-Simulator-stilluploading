"""Blender operators that delegate Motion Authoring work to one session."""

from __future__ import annotations

from pathlib import Path

import bpy
from bpy.props import StringProperty
from bpy.types import Operator
from bpy_extras.io_utils import ExportHelper, ImportHelper

from motion.authoring_session import AuthoringSession
from motion.motion_io import load_motion, save_motion
from motion.motion_model import HoldSegment, RepeatSegment, TransitionSegment
from motion.robot_pose_adapter import ManualPoseRobotAdapter
from ui import robot_control_panel


PROJECT_ROOT = Path(__file__).resolve().parents[1]
_SESSION: AuthoringSession | None = None


def _robot_controller():
    controller = robot_control_panel.session()
    description_hash = controller.joint_controller.description.get("_build", {}).get(
        "urdf_sha256"
    )
    scene_hash = bpy.context.scene.get("_build_urdf_sha256")
    if not description_hash or scene_hash != description_hash:
        raise ValueError("Robot scene is not ready or does not match Robot Description")
    return controller


def authoring_session() -> AuthoringSession:   ###按钮被点击后的修改入口
    """Return the sole in-memory authoring session for this Blender runtime."""
    global _SESSION
    controller = _robot_controller()
    if _SESSION is None:
        _SESSION = AuthoringSession(ManualPoseRobotAdapter(controller))
    return _SESSION


def robot_status() -> tuple[bool, str, int]:
    try:
        controller = _robot_controller()
        return True, controller.robot_id, len(controller.joint_controller.joints)
    except (KeyError, TypeError, ValueError, RuntimeError):
        return False, "Not loaded", 0


def current_project():
    try:
        return authoring_session().get_project()
    except (KeyError, TypeError, ValueError, RuntimeError):
        return None


def set_status(context, message: str, *, error: bool = False) -> None:
    state = context.scene.motion_authoring
    state.status = message
    state.status_is_error = error


def _selected_pose(state) -> str:
    if not state.selected_pose or state.selected_pose == "__none__":
        raise ValueError("No Pose is selected")
    return state.selected_pose


def _selected_segment(state) -> str:
    if not state.selected_segment or state.selected_segment == "__none__":
        raise ValueError("No Timeline Segment is selected")
    return state.selected_segment


def _sync_joint_ui(context) -> None:
    state = context.scene.robot_control
    robot_control_panel.sync_target(state)


def _segment_from_state(state):   ##将UI输入转化成segment
    if state.segment_type == "transition":
        return TransitionSegment(
            state.transition_from, state.transition_to, state.duration_us
        )
    if state.segment_type == "hold":
        return HoldSegment(state.hold_pose, state.duration_us)
    if state.segment_type == "repeat":
        return RepeatSegment(
            state.repeat_pose_a,
            state.repeat_pose_b,
            state.repeat_count,
            state.half_cycle_us,
        )
    raise ValueError(f"Unsupported Segment type: {state.segment_type}")


class _MotionOperator(Operator):  ###统一按钮错误处理
    invalidates_project = False

    def perform(self, context):
        raise NotImplementedError

    def execute(self, context):
        try:
            message = self.perform(context)
            if self.invalidates_project:
                context.scene.motion_authoring.validation_status = "Not validated"
            set_status(context, message)
            self.report({"INFO"}, message)
            return {"FINISHED"}  ###返回操作
        except (OSError, KeyError, TypeError, ValueError, RuntimeError) as error:
            message = str(error)
            if self.bl_idname == "motion_author.validate":
                context.scene.motion_authoring.validation_status = "Invalid"
            set_status(context, message, error=True)
            self.report({"ERROR"}, message)
            return {"CANCELLED"}


class MOTIONAUTHOR_OT_new(_MotionOperator):
    bl_idname = "motion_author.new"
    bl_label = "New Motion"
    invalidates_project = True

    def perform(self, context):
        state = context.scene.motion_authoring
        project = authoring_session().new_motion(state.motion_name)
        state.motion_name = project.motion_id
        state.selected_pose = "__none__"
        state.selected_segment = "__none__"
        return f"Created Motion Project: {project.motion_id}"


class MOTIONAUTHOR_OT_capture_pose(_MotionOperator):
    bl_idname = "motion_author.capture_pose"
    bl_label = "Capture Pose"
    invalidates_project = True

    def perform(self, context):
        state = context.scene.motion_authoring
        pose = authoring_session().capture_pose(
            state.pose_name, state.pose_type == "stop"
        )
        state.selected_pose = pose.pose_id
        return f"Captured complete Pose: {pose.name}"


class MOTIONAUTHOR_OT_load_pose(_MotionOperator):
    bl_idname = "motion_author.load_pose"
    bl_label = "Load Pose"

    def perform(self, context):
        state = context.scene.motion_authoring
        pose_id = _selected_pose(state)
        authoring_session().load_pose(pose_id)
        pose = authoring_session().get_project().pose_by_id(pose_id)
        state.pose_name = pose.name
        state.pose_type = "stop" if pose.stop else "pass_through"
        _sync_joint_ui(context)
        return f"Loaded Pose: {pose.name}"


class MOTIONAUTHOR_OT_update_pose(_MotionOperator):
    bl_idname = "motion_author.update_pose"
    bl_label = "Update Pose"
    invalidates_project = True

    def perform(self, context):
        state = context.scene.motion_authoring
        pose = authoring_session().update_pose(
            _selected_pose(state), stop=state.pose_type == "stop"
        )
        return f"Updated complete Pose: {pose.name}"


class MOTIONAUTHOR_OT_delete_pose(_MotionOperator):
    bl_idname = "motion_author.delete_pose"
    bl_label = "Delete Pose"
    invalidates_project = True

    def perform(self, context):
        state = context.scene.motion_authoring
        pose_id = _selected_pose(state)
        authoring_session().delete_pose(pose_id)
        state.selected_pose = "__none__"
        return f"Deleted Pose: {pose_id}"


class MOTIONAUTHOR_OT_move_pose(_MotionOperator):
    bl_idname = "motion_author.move_pose"
    bl_label = "Move Pose"
    direction: StringProperty(default="up")
    invalidates_project = True

    def perform(self, context):
        state = context.scene.motion_authoring
        authoring_session().move_pose(
            _selected_pose(state), -1 if self.direction == "up" else 1
        )
        return f"Moved Pose {self.direction}"


class MOTIONAUTHOR_OT_add_segment(_MotionOperator):
    bl_idname = "motion_author.add_segment"
    bl_label = "Add Segment"
    invalidates_project = True

    def perform(self, context):
        state = context.scene.motion_authoring
        segment = authoring_session().add_segment(_segment_from_state(state))
        state.selected_segment = segment.segment_id
        return f"Added {segment.type.title()} Segment"


class MOTIONAUTHOR_OT_update_segment(_MotionOperator):
    bl_idname = "motion_author.update_segment"
    bl_label = "Update Segment"
    invalidates_project = True

    def perform(self, context):
        state = context.scene.motion_authoring
        segment = authoring_session().update_segment(
            _selected_segment(state), _segment_from_state(state)
        )
        return f"Updated {segment.type.title()} Segment"


class MOTIONAUTHOR_OT_delete_segment(_MotionOperator):
    bl_idname = "motion_author.delete_segment"
    bl_label = "Delete Segment"
    invalidates_project = True

    def perform(self, context):
        state = context.scene.motion_authoring
        segment_id = _selected_segment(state)
        authoring_session().delete_segment(segment_id)
        state.selected_segment = "__none__"
        return "Deleted Timeline Segment"


class MOTIONAUTHOR_OT_move_segment(_MotionOperator):
    bl_idname = "motion_author.move_segment"
    bl_label = "Move Segment"
    direction: StringProperty(default="up")
    invalidates_project = True

    def perform(self, context):
        state = context.scene.motion_authoring
        authoring_session().move_segment(
            _selected_segment(state), -1 if self.direction == "up" else 1
        )
        return f"Moved Segment {self.direction}"


class MOTIONAUTHOR_OT_validate(_MotionOperator):
    bl_idname = "motion_author.validate"
    bl_label = "Validate Motion"

    def perform(self, context):
        duration = authoring_session().validate()
        context.scene.motion_authoring.validation_status = "Valid"
        return f"Motion valid: {duration / 1_000_000:.3f} seconds"


class MOTIONAUTHOR_OT_load(_MotionOperator, ImportHelper):
    bl_idname = "motion_author.load"
    bl_label = "Load Motion"
    filename_ext = ".motion.json"
    filter_glob: StringProperty(default="*.motion.json", options={"HIDDEN"})

    def perform(self, context):
        active = authoring_session()
        project = load_motion(self.filepath, active.robot)
        active.replace_project(project)
        active.source_path = Path(self.filepath).resolve()
        state = context.scene.motion_authoring
        state.motion_name = project.motion_id
        state.selected_pose = "__none__"
        state.selected_segment = "__none__"
        state.validation_status = "Valid"
        return f"Loaded Motion: {project.motion_id}"


class _SaveMotionBase(_MotionOperator, ExportHelper):
    filename_ext = ".motion.json"
    filter_glob: StringProperty(default="*.motion.json", options={"HIDDEN"})

    def invoke(self, context, event):
        project = current_project()
        if project is not None and not self.filepath:
            self.filepath = str(PROJECT_ROOT / "motions" / f"{project.motion_id}.motion.json")
        return ExportHelper.invoke(self, context, event)

    def perform(self, context):
        active = authoring_session()
        project = active.get_project()
        save_motion(project, self.filepath, active.robot)
        context.scene.motion_authoring.validation_status = "Valid"
        return self.success_message(project.motion_id)

    def success_message(self, motion_id: str) -> str:
        raise NotImplementedError


class MOTIONAUTHOR_OT_save(_SaveMotionBase):
    bl_idname = "motion_author.save"
    bl_label = "Save Motion"

    def success_message(self, motion_id: str) -> str:
        authoring_session().source_path = Path(self.filepath).resolve()
        return f"Saved Motion Project: {motion_id}"


class MOTIONAUTHOR_OT_export(_SaveMotionBase):
    bl_idname = "motion_author.export"
    bl_label = "Export Motion JSON"

    def success_message(self, motion_id: str) -> str:
        return f"Exported compiler source: {motion_id}"


CLASSES = (
    MOTIONAUTHOR_OT_new,
    MOTIONAUTHOR_OT_capture_pose,
    MOTIONAUTHOR_OT_load_pose,
    MOTIONAUTHOR_OT_update_pose,
    MOTIONAUTHOR_OT_delete_pose,
    MOTIONAUTHOR_OT_move_pose,
    MOTIONAUTHOR_OT_add_segment,
    MOTIONAUTHOR_OT_update_segment,
    MOTIONAUTHOR_OT_delete_segment,
    MOTIONAUTHOR_OT_move_segment,
    MOTIONAUTHOR_OT_validate,
    MOTIONAUTHOR_OT_load,
    MOTIONAUTHOR_OT_save,
    MOTIONAUTHOR_OT_export,
)


def register() -> None:
    for cls in CLASSES:
        bpy.utils.register_class(cls)


def unregister() -> None:
    global _SESSION
    for cls in reversed(CLASSES):
        if getattr(cls, "is_registered", False):
            bpy.utils.unregister_class(cls)
    _SESSION = None
