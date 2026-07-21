"""Blender integration test for configured eye screens and media metadata."""

import json
from pathlib import Path
import sys

import bpy

PROJECT_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(PROJECT_ROOT))

from expression.blender_eye_backend import BlenderEyeBackend
from expression.eye_clip_manager import EyeClipManager
from robot.project_config import load_robot_config
from ui import robot_control_panel


callbacks = []


def capture_timer(callback, *, first_interval):
    callbacks.append(callback)


def texture_name(screen_name):
    material = bpy.data.materials[f"{screen_name}.Material"]
    return Path(material.node_tree.nodes["EyeTexture"].image.filepath).name


def configured_clips(manager):
    result = {}
    for path in sorted(manager.clip_root.glob("*/meta.json")):
        meta = json.loads(path.read_text(encoding="utf-8"))
        result[meta["type"]] = meta
    return result


def main() -> None:
    if "eye_display" not in load_robot_config():
        print("SKIP: active robot has no eye_display configuration")
        return

    backend = BlenderEyeBackend(timer_register=capture_timer)
    manager = EyeClipManager(backend)
    screens = backend.ensure_screens()
    expected_names = [
        backend.screen_config["left"]["object"],
        backend.screen_config["right"]["object"],
    ]
    if [screen.name for screen in screens] != expected_names:
        raise AssertionError("Eye screen objects do not match explicit left/right mapping")
    if any(screen.parent is None or screen.parent.name != backend.parent_name for screen in screens):
        raise AssertionError("Eye screens are not attached to the configured parent")

    # JSON/dict insertion order must never define which physical screen is left.
    reversed_config = {
        "right": backend.screen_config["right"],
        "left": backend.screen_config["left"],
    }
    reversed_backend = BlenderEyeBackend(
        parent_name=backend.parent_name,
        screen_config=reversed_config,
        timer_register=capture_timer,
    )
    assert [screen.name for screen in reversed_backend.ensure_screens()] == expected_names

    clips = configured_clips(manager)
    static = clips.get("static")
    sequence = clips.get("sequence")
    if static:
        manager.apply_command({"clip": static["clip_name"]})
        assert texture_name(screens[0].name) == Path(static["left_source"]).name
        assert texture_name(screens[1].name) == Path(static["right_source"]).name

    if sequence:
        left_frames = sorted((PROJECT_ROOT / sequence["left_source"]).glob("frame_*.png"))
        right_frames = sorted((PROJECT_ROOT / sequence["right_source"]).glob("frame_*.png"))
        manager.apply_command({"clip": sequence["clip_name"], "loop": False})
        assert len(callbacks) == 1
        for left_frame, right_frame in zip(left_frames[1:], right_frames[1:]):
            assert callbacks[0]() is not None
            assert texture_name(screens[0].name) == left_frame.name
            assert texture_name(screens[1].name) == right_frame.name
        assert callbacks[0]() is None

    objects_before, materials_before = len(bpy.data.objects), len(bpy.data.materials)
    backend.ensure_screens()
    assert len(bpy.data.objects) == objects_before
    assert len(bpy.data.materials) == materials_before
    manager.apply_command({"action": "clear"})
    assert all(screen.hide_viewport and screen.hide_render for screen in screens)

    # The bundled panel currently exposes the fixture's normal_idle command.
    if static and static["clip_name"] == "normal_idle":
        robot_control_panel.register()
        state = bpy.context.scene.robot_control
        result = bpy.ops.robot_control.play_eye_clip(clip_name=static["clip_name"])
        assert result == {"FINISHED"}
        assert state.last_eye_clip == static["clip_name"]
        robot_control_panel.unregister()

    print(f"PASS: configured eye backend with {len(clips)} media types")


if __name__ == "__main__":
    main()
