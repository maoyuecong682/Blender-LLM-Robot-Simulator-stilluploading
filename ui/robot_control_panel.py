"""Blender sidebar UI for live, Description-backed manual joint tuning."""

from __future__ import annotations

import json
import math
from pathlib import Path
import re

import bpy
from bpy.props import BoolProperty, EnumProperty, FloatProperty, PointerProperty, StringProperty
from bpy.types import Operator, Panel, PropertyGroup

from controller.manual_pose_controller import (
    ManualPoseController,
    create_blender_manual_pose_controller,
)
from behavior.blender_runtime import create_blender_behavior_executor


PROJECT_ROOT = Path(__file__).resolve().parents[1]
BEHAVIOR_COMMAND_PATH = PROJECT_ROOT / "runtime/behavior_command.json"


_SESSION: ManualPoseController | None = None
_BEHAVIOR_EXECUTOR = None
_SYNCING = False
_JOINT_ITEMS: list[tuple[str, str, str]] = []


class InvalidJointRangeError(ValueError):
    """Raised when a Description joint cannot drive the normalized slider."""


def session() -> ManualPoseController:
    global _SESSION
    if _SESSION is None:
        _SESSION = create_blender_manual_pose_controller()
    return _SESSION


def behavior_executor():
    global _BEHAVIOR_EXECUTOR
    if _BEHAVIOR_EXECUTOR is None:
        _BEHAVIOR_EXECUTOR = create_blender_behavior_executor(joint_controller=session())
    return _BEHAVIOR_EXECUTOR


def execute_behavior(command: dict) -> None:
    """Persist the UI's canonical Behavior command and execute it."""
    behavior_executor().validate(command)
    write_command(BEHAVIOR_COMMAND_PATH, command)
    behavior_executor().apply_command(command)


def readable_joint_name(joint_name: str, spec: dict) -> str:
    side = "" if spec["side"] == "center" else f"{spec['side'].title()} "
    role = re.sub(r"_+", " ", spec["role"]).title()
    return f"{side}{role}"


def filtered_joint_names(state) -> list[str]:
    result = []
    for name, spec in session().joint_controller.joints.items():
        if state.body_part != "all" and spec["part"] != state.body_part:
            continue
        if state.side != "all" and spec["side"] != state.side:
            continue
        result.append(name)
    return result


def joint_items(state, context):
    global _JOINT_ITEMS
    try:
        joints = session().joint_controller.joints
        _JOINT_ITEMS = [
            (name, readable_joint_name(name, joints[name]), name)
            for name in filtered_joint_names(state)
        ]
    except Exception as error:
        _JOINT_ITEMS = [("__error__", "Description Error", str(error))]
    return _JOINT_ITEMS


def set_status(state, message: str, *, error: bool = False) -> None:
    state.status = message
    state.status_is_error = error


def write_command(path: Path, command: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(command, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def joint_range(joint_name: str) -> tuple[float, float]:
    limits = session().joint_controller.joints[joint_name].get("limits", {})
    try:
        lower = float(limits["lower"])
        upper = float(limits["upper"])
    except (KeyError, TypeError, ValueError) as error:
        raise InvalidJointRangeError(
            f"Invalid joint limits for {joint_name}: {limits!r}"
        ) from error
    if not math.isfinite(lower) or not math.isfinite(upper) or upper <= lower:
        raise InvalidJointRangeError(
            f"Invalid joint range for {joint_name}: lower={lower}, upper={upper}"
        )
    return lower, upper


def target_from_slider(joint_name: str, slider: float) -> float:
    lower, upper = joint_range(joint_name)
    return lower + float(slider) * (upper - lower)


def slider_from_target(joint_name: str, target: float) -> float:
    lower, upper = joint_range(joint_name)
    return min(max((float(target) - lower) / (upper - lower), 0.0), 1.0)


def apply_live_target(state, target: float) -> float:
    validated = session().validate_values({state.joint: target}, clamp=True)
    execute_behavior({"joints": validated})
    applied = session().get_joint_value(state.joint)
    set_status(
        state,
        f"Live: {readable_joint_name(state.joint, session().joint_controller.joints[state.joint])} = {applied:.3f} rad",
    )
    return applied


def sync_controls(state, target: float) -> None:
    """Update both angle controls without invoking their control callbacks."""
    global _SYNCING
    was_syncing = _SYNCING
    try:
        _SYNCING = True
        state.target = float(target)
        state.joint_slider = slider_from_target(state.joint, target)
    finally:
        _SYNCING = was_syncing


def update_target(state, target: float) -> None:
    """Keep both UI representations aligned and optionally move the robot."""
    try:
        applied = apply_live_target(state, target) if state.live_update else float(target)
        sync_controls(state, applied)
    except Exception as error:
        set_status(state, str(error), error=True)


def sync_target(state) -> None:
    if _SYNCING or state.joint in {"", "__error__"}:
        return
    try:
        sync_controls(state, session().get_joint_value(state.joint))
        set_status(state, "Ready")
    except Exception as error:
        set_status(state, str(error), error=True)


def filter_updated(state, context) -> None:
    names = filtered_joint_names(state)
    if not names:
        set_status(state, "No joints match the current filters", error=True)
        return
    state.joint = names[0]


def joint_updated(state, context) -> None:
    sync_target(state)


def target_updated(state, context) -> None:
    if _SYNCING or state.joint in {"", "__error__"}:
        return
    update_target(state, state.target)


def joint_slider_updated(state, context) -> None:
    if _SYNCING or state.joint in {"", "__error__"}:
        return
    try:
        update_target(state, target_from_slider(state.joint, state.joint_slider))
    except Exception as error:
        set_status(state, str(error), error=True)


class ROBOTCONTROL_PG_state(PropertyGroup):
    body_part: EnumProperty(
        name="Body Part",
        items=(
            ("all", "All", "All body parts"),
            ("arm", "Arms", "Arm joints"),
            ("leg", "Legs", "Leg joints"),
            ("waist", "Waist", "Waist joints"),
            ("head", "Head", "Head, eye, and ear joints"),
        ),
        update=filter_updated,
    )
    side: EnumProperty(
        name="Side",
        items=(
            ("all", "All", "All sides"),
            ("left", "Left", "Left-side joints"),
            ("right", "Right", "Right-side joints"),
            ("center", "Center", "Center joints"),
        ),
        update=filter_updated,
    )
    joint: EnumProperty(name="Joint", items=joint_items, update=joint_updated)
    target: FloatProperty(
        name="Target",
        description="Absolute joint target relative to the Description zero position",
        default=0.0,
        min=-10.0,
        max=10.0,
        precision=3,
        update=target_updated,
    )
    joint_slider: FloatProperty(
        name="Joint Position",
        description="Normalized position within the selected joint's Description limits",
        default=0.5,
        min=0.0,
        max=1.0,
        subtype="FACTOR",
        update=joint_slider_updated,
    )
    live_update: BoolProperty(name="Live Update", default=True)
    status: StringProperty(name="Status", default="Ready")
    status_is_error: BoolProperty(default=False)
    last_audio_clip: StringProperty(name="Last Audio Clip", default="None")
    last_eye_clip: StringProperty(name="Last Eye Clip", default="None")


class ROBOTCONTROL_OT_play_audio(Operator):
    bl_idname = "robot_control.play_audio"
    bl_label = "Play Audio"
    bl_description = "Execute an audio Behavior through BehaviorExecutor"

    clip_name: StringProperty()

    def execute(self, context):
        state = context.scene.robot_control
        if self.clip_name not in {"hello", "happy", "error"}:
            message = f"Unsupported audio clip: {self.clip_name}"
            set_status(state, message, error=True)
            self.report({"ERROR"}, message)
            return {"CANCELLED"}
        command = {"audio": {"clip": self.clip_name}}
        try:
            execute_behavior(command)
            state.last_audio_clip = self.clip_name
            set_status(state, f"Audio triggered: {self.clip_name}")
            return {"FINISHED"}
        except Exception as error:
            set_status(state, f"Audio error: {error}", error=True)
            self.report({"ERROR"}, str(error))
            return {"CANCELLED"}


class ROBOTCONTROL_OT_play_eye_clip(Operator):
    bl_idname = "robot_control.play_eye_clip"
    bl_label = "Play Eye Clip"
    bl_description = "Execute an eye-screen Behavior through BehaviorExecutor"

    clip_name: StringProperty()

    def execute(self, context):
        state = context.scene.robot_control
        if self.clip_name not in {"normal_idle", "blink_once"}:
            message = f"Unsupported eye clip: {self.clip_name}"
            set_status(state, message, error=True)
            self.report({"ERROR"}, message)
            return {"CANCELLED"}
        command = {"eyes": {"clip": self.clip_name}}
        try:
            execute_behavior(command)
            state.last_eye_clip = self.clip_name
            set_status(state, f"Eye clip triggered: {self.clip_name}")
            return {"FINISHED"}
        except Exception as error:
            set_status(state, f"Eye clip error: {error}", error=True)
            self.report({"ERROR"}, str(error))
            return {"CANCELLED"}

class ROBOTCONTROL_OT_apply(Operator):
    bl_idname = "robot_control.apply"
    bl_label = "Apply"
    bl_description = "Apply the target as an absolute joint angle"

    def execute(self, context):
        state = context.scene.robot_control
        try:
            execute_behavior({"joints": {state.joint: state.target}})
            sync_target(state)
            set_status(state, f"Applied {state.target:.3f} rad")
            return {"FINISHED"}
        except Exception as error:
            set_status(state, str(error), error=True)
            self.report({"ERROR"}, str(error))
            return {"CANCELLED"}


class ROBOTCONTROL_OT_reset_joint(Operator):
    bl_idname = "robot_control.reset_joint"
    bl_label = "Reset Joint"

    def execute(self, context):
        state = context.scene.robot_control
        try:
            default = session().joint_controller.joints[state.joint]["default"]
            execute_behavior({"joints": {state.joint: default}})
            sync_target(state)
            set_status(state, "Joint restored to Description default")
            return {"FINISHED"}
        except Exception as error:
            set_status(state, str(error), error=True)
            return {"CANCELLED"}


class ROBOTCONTROL_OT_reset_pose(Operator):
    bl_idname = "robot_control.reset_pose"
    bl_label = "Reset Pose"

    def execute(self, context):
        state = context.scene.robot_control
        try:
            execute_behavior({"joints": session().checkpoint_values})
            sync_target(state)
            set_status(state, "Pose restored to its last checkpoint")
            return {"FINISHED"}
        except Exception as error:
            set_status(state, str(error), error=True)
            return {"CANCELLED"}


class ROBOTCONTROL_OT_reset_all(Operator):
    bl_idname = "robot_control.reset_all"
    bl_label = "Reset All"

    def execute(self, context):
        state = context.scene.robot_control
        try:
            defaults = {
                name: spec["default"]
                for name, spec in session().joint_controller.joints.items()
            }
            execute_behavior({"joints": defaults})
            sync_target(state)
            set_status(state, "All joints restored to Description defaults")
            return {"FINISHED"}
        except Exception as error:
            set_status(state, str(error), error=True)
            return {"CANCELLED"}


class ROBOTCONTROL_PT_panel(Panel):
    bl_label = "Robot Control"
    bl_idname = "ROBOTCONTROL_PT_panel"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Robot"

    def draw(self, context):
        layout = self.layout
        state = context.scene.robot_control
        current = session()
        description = current.joint_controller.description

        box = layout.box()
        box.label(text=description["robot"]["display_name"], icon="OUTLINER_OB_ARMATURE")
        box.label(text=f"Pose: {current.display_name}", icon="POSE_HLT")

        layout.prop(state, "body_part")
        layout.prop(state, "side")
        layout.prop(state, "joint")

        if state.joint and state.joint != "__error__":
            slider_box = layout.box()
            try:
                lower, upper = joint_range(state.joint)
                endpoints = slider_box.row()
                endpoints.label(text=f"Min {lower:.3f} rad")
                endpoints.label(text=f"Max {upper:.3f} rad")
                slider_row = slider_box.row()
                slider_row.scale_y = 1.35
                slider_row.prop(state, "joint_slider", text="Joint Position", slider=True)
                slider_box.label(
                    text=f"Current: {state.target:.3f} rad / {math.degrees(state.target):.1f}°"
                )
            except InvalidJointRangeError as error:
                error_row = slider_box.row()
                error_row.alert = True
                error_row.label(text=str(error), icon="ERROR")
            layout.prop(state, "target", text="Target (rad)")
            layout.prop(state, "live_update")

            row = layout.row(align=True)
            row.operator("robot_control.apply", icon="CHECKMARK")
            row.operator("robot_control.reset_joint", icon="LOOP_BACK")

            row = layout.row(align=True)
            row.operator("robot_control.reset_pose", icon="FILE_REFRESH")
            row.operator("robot_control.reset_all", icon="HOME")

        audio_box = layout.box()
        audio_box.label(text="Audio Control", icon="SPEAKER")
        row = audio_box.row(align=True)
        row.operator("robot_control.play_audio", text="play hello").clip_name = "hello"
        row.operator("robot_control.play_audio", text="play happy").clip_name = "happy"
        row.operator("robot_control.play_audio", text="play error").clip_name = "error"
        audio_box.label(text=f"Current clip: {state.last_audio_clip}", icon="PLAY_SOUND")

        eye_box = layout.box()
        eye_box.label(text="Eye Screen Control", icon="HIDE_OFF")
        row = eye_box.row(align=True)
        row.operator("robot_control.play_eye_clip", text="normal_idle").clip_name = "normal_idle"
        row.operator("robot_control.play_eye_clip", text="blink_once").clip_name = "blink_once"
        eye_box.label(text=f"Current clip: {state.last_eye_clip}", icon="IMAGE_DATA")

        status_box = layout.box()
        status_box.alert = state.status_is_error
        status_box.label(
            text=state.status,
            icon="ERROR" if state.status_is_error else "INFO",
        )


CLASSES = (
    ROBOTCONTROL_PG_state,
    ROBOTCONTROL_OT_play_audio,
    ROBOTCONTROL_OT_play_eye_clip,
    ROBOTCONTROL_OT_apply,
    ROBOTCONTROL_OT_reset_joint,
    ROBOTCONTROL_OT_reset_pose,
    ROBOTCONTROL_OT_reset_all,
    ROBOTCONTROL_PT_panel,
)


def initialize_scene(scene) -> None:
    state = scene.robot_control
    names = filtered_joint_names(state)
    if names:
        state.joint = names[0]


def register() -> None:
    if hasattr(bpy.types.Scene, "robot_control"):
        return
    for cls in CLASSES:
        bpy.utils.register_class(cls)
    bpy.types.Scene.robot_control = PointerProperty(type=ROBOTCONTROL_PG_state)
    for scene in bpy.data.scenes:
        initialize_scene(scene)


def unregister() -> None:
    global _SESSION, _BEHAVIOR_EXECUTOR
    if hasattr(bpy.types.Scene, "robot_control"):
        del bpy.types.Scene.robot_control
    for cls in reversed(CLASSES):
        if getattr(cls, "is_registered", False):
            bpy.utils.unregister_class(cls)
    _SESSION = None
    _BEHAVIOR_EXECUTOR = None
