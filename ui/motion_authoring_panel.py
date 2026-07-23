"""Blender sidebar for authored Pose nodes and a simple Motion Timeline."""

from __future__ import annotations

import bpy
from bpy.props import BoolProperty, EnumProperty, IntProperty, PointerProperty, StringProperty
from bpy.types import Panel, PropertyGroup

from motion.motion_model import HoldSegment, RepeatSegment, TransitionSegment
from ui import motion_authoring_operators as operators


_POSE_ITEMS = []
_SEGMENT_ITEMS = []


def pose_items(_state, _context):
    project = operators.current_project()
    _POSE_ITEMS.clear()
    _POSE_ITEMS.append(("__none__", "Select Pose", "No Pose selected"))
    if project:
        _POSE_ITEMS.extend(
            (pose.pose_id, pose.name, "Stop" if pose.stop else "Pass Through")
            for pose in project.poses
        )
    return _POSE_ITEMS


def segment_summary(segment) -> str:
    if isinstance(segment, TransitionSegment):
        return f"Transition: {segment.from_pose} → {segment.to_pose} ({segment.duration_us} us)"
    if isinstance(segment, HoldSegment):
        return f"Hold: {segment.pose} ({segment.duration_us} us)"
    if isinstance(segment, RepeatSegment):
        return (
            f"Repeat: {segment.pose_a} ↔ {segment.pose_b} ×{segment.count} "
            f"({segment.half_cycle_us} us half)"
        )
    return "Unknown Segment"


def segment_items(_state, _context):
    project = operators.current_project()
    _SEGMENT_ITEMS.clear()
    _SEGMENT_ITEMS.append(("__none__", "Select Segment", "No Segment selected"))
    if project:
        _SEGMENT_ITEMS.extend(
            (segment.segment_id, f"{index + 1}. {segment_summary(segment)}", segment.type)
            for index, segment in enumerate(project.timeline)
        )
    return _SEGMENT_ITEMS


def segment_selected(state, _context) -> None:
    project = operators.current_project()
    segment = project.segment_by_id(state.selected_segment) if project else None
    if isinstance(segment, TransitionSegment):
        state.segment_type = "transition"
        state.transition_from, state.transition_to = segment.from_pose, segment.to_pose
        state.duration_us = segment.duration_us
    elif isinstance(segment, HoldSegment):
        state.segment_type = "hold"
        state.hold_pose, state.duration_us = segment.pose, segment.duration_us
    elif isinstance(segment, RepeatSegment):
        state.segment_type = "repeat"
        state.repeat_pose_a, state.repeat_pose_b = segment.pose_a, segment.pose_b
        state.repeat_count, state.half_cycle_us = segment.count, segment.half_cycle_us


class MOTIONAUTHOR_PG_state(PropertyGroup):
    motion_name: StringProperty(name="Motion Name", default="untitled_motion")   ###motion名称
    pose_name: StringProperty(name="Pose Name", default="idle")   ####pose
    pose_type: EnumProperty(
        name="Pose Type",
        items=(("stop", "Stop", "Robot stops at this Pose"),###机器人应该在此处停下来
               ("pass_through", "Pass Through", "Compiler may pass through this Pose")), ###机器人可以直接通过这个pose
    )
    selected_pose: EnumProperty(name="Selected Pose", items=pose_items)
    segment_type: EnumProperty(
        name="Segment Type",
        items=(("transition", "Transition", "Move between Poses"),
               ("hold", "Hold", "Hold one Pose"),
               ("repeat", "Repeat", "Repeat A-to-B-to-A cycles")),
    )
    selected_segment: EnumProperty(
        name="Selected Segment", items=segment_items, update=segment_selected
    )
    transition_from: EnumProperty(name="From Pose", items=pose_items)
    transition_to: EnumProperty(name="To Pose", items=pose_items)
    hold_pose: EnumProperty(name="Pose", items=pose_items)
    repeat_pose_a: EnumProperty(name="Pose A", items=pose_items)
    repeat_pose_b: EnumProperty(name="Pose B", items=pose_items)
    duration_us: IntProperty(name="Duration (us)", default=500000, min=1)
    repeat_count: IntProperty(name="Repeat Count", default=3, min=1)
    half_cycle_us: IntProperty(name="Half Cycle (us)", default=300000, min=1)  ##repeat 完整循环次数
    status: StringProperty(name="Status", default="Create or load a Motion Project")
    status_is_error: BoolProperty(default=False)
    validation_status: StringProperty(name="Validation", default="Not validated")


class MOTIONAUTHOR_PT_panel(Panel):
    bl_label = "Motion Authoring"
    bl_idname = "MOTIONAUTHOR_PT_panel"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Motion Authoring"

    def draw(self, context):
        layout = self.layout
        state = context.scene.motion_authoring
        ready, robot_id, joint_count = operators.robot_status()
        project = operators.current_project()

        box = layout.box()
        box.label(text="Robot Status", icon="OUTLINER_OB_ARMATURE")
        box.label(text=f"Robot ID: {robot_id}")
        box.label(text=f"Controllable joints: {joint_count}")
        box.label(text="Ready" if ready else "Not Ready", icon="CHECKMARK" if ready else "ERROR")

        box = layout.box()
        box.label(text="Motion Project", icon="FILE")
        box.prop(state, "motion_name")
        row = box.row(align=True)
        row.operator("motion_author.new", icon="FILE_NEW")
        row.operator("motion_author.load", icon="FILE_FOLDER")
        box.operator("motion_author.save", icon="FILE_TICK")

        pose_box = layout.box()
        pose_box.enabled = ready and project is not None
        pose_box.label(text="Pose Nodes", icon="POSE_HLT")
        pose_box.prop(state, "pose_name")
        pose_box.prop(state, "pose_type")
        pose_box.operator("motion_author.capture_pose", icon="ADD")
        pose_box.prop(state, "selected_pose")
        if project:
            for index, pose in enumerate(project.poses):
                icon = "KEYFRAME_HLT" if pose.stop else "KEYFRAME"
                pose_box.label(
                    text=f"{index + 1}. {pose.name} — {'Stop' if pose.stop else 'Pass Through'}",
                    icon=icon,
                )
        row = pose_box.row(align=True)
        row.operator("motion_author.load_pose", icon="IMPORT")
        row.operator("motion_author.update_pose", icon="FILE_REFRESH")
        row.operator("motion_author.delete_pose", icon="TRASH")
        row = pose_box.row(align=True)
        row.operator("motion_author.move_pose", text="Move Up", icon="TRIA_UP").direction = "up"
        row.operator("motion_author.move_pose", text="Move Down", icon="TRIA_DOWN").direction = "down"

        timeline = layout.box()
        timeline.enabled = ready and project is not None
        timeline.label(text="Timeline Segments", icon="TIME")
        timeline.prop(state, "segment_type")
        if state.segment_type == "transition":
            timeline.prop(state, "transition_from")
            timeline.prop(state, "transition_to")
            timeline.prop(state, "duration_us")
        elif state.segment_type == "hold":
            timeline.prop(state, "hold_pose")
            timeline.prop(state, "duration_us")
        else:
            timeline.prop(state, "repeat_pose_a")
            timeline.prop(state, "repeat_pose_b")
            timeline.prop(state, "repeat_count")
            timeline.prop(state, "half_cycle_us")
        row = timeline.row(align=True)
        row.operator("motion_author.add_segment", icon="ADD")
        row.operator("motion_author.update_segment", icon="FILE_REFRESH")
        timeline.prop(state, "selected_segment")
        if project:
            for index, segment in enumerate(project.timeline):
                timeline.label(text=f"{index + 1}. {segment_summary(segment)}")
        row = timeline.row(align=True)
        row.operator("motion_author.delete_segment", icon="TRASH")
        row.operator("motion_author.move_segment", text="Up", icon="TRIA_UP").direction = "up"
        row.operator("motion_author.move_segment", text="Down", icon="TRIA_DOWN").direction = "down"

        result = layout.box()
        result.label(text="Validate and Export", icon="CHECKMARK")
        row = result.row(align=True)
        row.operator("motion_author.validate", icon="CHECKMARK")
        row.operator("motion_author.export", icon="EXPORT")
        if project:
            result.label(text=f"Poses: {len(project.poses)} | Segments: {len(project.timeline)}")
            result.label(text=f"Duration: {operators.authoring_session().calculate_duration_us() / 1_000_000:.3f} s")
        result.label(text=f"Validation: {state.validation_status}")
        status = result.row()
        status.alert = state.status_is_error
        status.label(text=state.status, icon="ERROR" if state.status_is_error else "INFO")


CLASSES = (MOTIONAUTHOR_PG_state, MOTIONAUTHOR_PT_panel)


def register() -> None:
    for cls in CLASSES:
        bpy.utils.register_class(cls)
    bpy.types.Scene.motion_authoring = PointerProperty(type=MOTIONAUTHOR_PG_state)


def unregister() -> None:
    if hasattr(bpy.types.Scene, "motion_authoring"):
        del bpy.types.Scene.motion_authoring
    for cls in reversed(CLASSES):
        if getattr(cls, "is_registered", False):
            bpy.utils.unregister_class(cls)
