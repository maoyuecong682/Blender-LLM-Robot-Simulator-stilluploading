"""Blender sidebar UI for live, Description-backed manual joint tuning."""

from __future__ import annotations

import json
from pathlib import Path
import re

import bpy
from bpy.props import BoolProperty, EnumProperty, FloatProperty, PointerProperty, StringProperty
from bpy.types import Operator, Panel, PropertyGroup

from controller.manual_pose_controller import (
    ManualPoseController,
    create_blender_manual_pose_controller,
)
from scripts.audio_manager import play_audio
from scripts.eye_clip_manager import play_eye_clip


PROJECT_ROOT = Path(__file__).resolve().parents[1]
AUDIO_COMMAND_PATH = PROJECT_ROOT / "runtime/audio_command.json"
EYE_COMMAND_PATH = PROJECT_ROOT / "runtime/eye_command.json"


_SESSION: ManualPoseController | None = None
_SYNCING = False
_JOINT_ITEMS: list[tuple[str, str, str]] = []


def session() -> ManualPoseController:
    global _SESSION
    if _SESSION is None:
        _SESSION = create_blender_manual_pose_controller()
    return _SESSION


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


def sync_target(state) -> None:
    global _SYNCING
    if _SYNCING or state.joint in {"", "__error__"}:
        return
    try:
        _SYNCING = True
        state.target = session().get_joint_value(state.joint)
        set_status(state, "Ready")
    except Exception as error:
        set_status(state, str(error), error=True)
    finally:
        _SYNCING = False


def filter_updated(state, context) -> None:
    names = filtered_joint_names(state)
    if not names:
        set_status(state, "No joints match the current filters", error=True)
        return
    state.joint = names[0]
    sync_target(state)


def joint_updated(state, context) -> None:
    sync_target(state)


def target_updated(state, context) -> None:
    global _SYNCING
    if _SYNCING or not state.live_update or state.joint in {"", "__error__"}:
        return
    try:
        session().set_joint_value(state.joint, state.target, clamp=True)
        applied = session().get_joint_value(state.joint)
        if applied != state.target:
            _SYNCING = True
            state.target = applied
            _SYNCING = False
        set_status(state, f"Live: {readable_joint_name(state.joint, session().joint_controller.joints[state.joint])} = {applied:.3f} rad")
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
    live_update: BoolProperty(name="Live Update", default=True)
    status: StringProperty(name="Status", default="Ready")
    status_is_error: BoolProperty(default=False)
    last_audio_clip: StringProperty(name="Last Audio Clip", default="None")
    last_eye_clip: StringProperty(name="Last Eye Clip", default="None")


class ROBOTCONTROL_OT_play_audio(Operator):
    bl_idname = "robot_control.play_audio"
    bl_label = "Play Audio"
    bl_description = "Write the audio command JSON and play it through Ubuntu"

    clip_name: StringProperty()

    def execute(self, context):
        state = context.scene.robot_control
        if self.clip_name not in {"hello", "happy", "error"}:
            message = f"Unsupported audio clip: {self.clip_name}"
            set_status(state, message, error=True)
            self.report({"ERROR"}, message)
            return {"CANCELLED"}
        command = {
            "audio": {
                "clip_name": self.clip_name,
                "backend": "system",
            }
        }
        try:
            AUDIO_COMMAND_PATH.parent.mkdir(parents=True, exist_ok=True)
            AUDIO_COMMAND_PATH.write_text(
                json.dumps(command, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
            state.last_audio_clip = self.clip_name
            play_audio(self.clip_name, backend="system")
            set_status(state, f"Audio triggered: {self.clip_name}")
            return {"FINISHED"}
        except Exception as error:
            set_status(state, f"Audio error: {error}", error=True)
            self.report({"ERROR"}, str(error))
            return {"CANCELLED"}


class ROBOTCONTROL_OT_play_eye_clip(Operator):
    bl_idname = "robot_control.play_eye_clip"
    bl_label = "Play Eye Clip"
    bl_description = "Write the eye command JSON and play it on both eye screens"

    clip_name: StringProperty()

    def execute(self, context):
        state = context.scene.robot_control
        if self.clip_name not in {"normal_idle", "blink_once"}:
            message = f"Unsupported eye clip: {self.clip_name}"
            set_status(state, message, error=True)
            self.report({"ERROR"}, message)
            return {"CANCELLED"}
        command = {"eyes": {"clip_name": self.clip_name}}
        try:
            EYE_COMMAND_PATH.parent.mkdir(parents=True, exist_ok=True)
            EYE_COMMAND_PATH.write_text(
                json.dumps(command, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
            play_eye_clip(self.clip_name)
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
            session().set_joint_value(state.joint, state.target)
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
            session().reset_joint(state.joint)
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
            session().reset_pose()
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
            session().reset_all()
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
            spec = current.joint_controller.joints[state.joint]
            limits = spec["limits"]
            layout.label(text=f"Range: {limits['lower']:.3f} to {limits['upper']:.3f} rad")
            layout.prop(state, "target", text="Target (rad)", slider=True)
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
        sync_target(state)


def register() -> None:
    if hasattr(bpy.types.Scene, "robot_control"):
        return
    for cls in CLASSES:
        bpy.utils.register_class(cls)
    bpy.types.Scene.robot_control = PointerProperty(type=ROBOTCONTROL_PG_state)
    for scene in bpy.data.scenes:
        initialize_scene(scene)


def unregister() -> None:
    global _SESSION
    if hasattr(bpy.types.Scene, "robot_control"):
        del bpy.types.Scene.robot_control
    for cls in reversed(CLASSES):
        if getattr(cls, "is_registered", False):
            bpy.utils.unregister_class(cls)
    _SESSION = None
