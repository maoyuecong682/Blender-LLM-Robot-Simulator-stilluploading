"""Blender integration test for Eye Clip Manager v0.1."""

from pathlib import Path
import sys

import bpy


PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from scripts.create_eye_screens import create_eye_screens
from scripts.eye_clip_manager import EyeClipPlayer
from ui import robot_control_panel


callbacks = []


def capture_timer(callback, *, first_interval):
    callbacks.append(callback)


def texture_name(screen_name):
    material = bpy.data.materials[f"{screen_name}.Material"]
    return Path(material.node_tree.nodes["EyeTexture"].image.filepath).name


left, right = create_eye_screens()
assert left.name == "left_eye_screen" and right.name == "right_eye_screen"
assert left is not right
assert left.parent and left.parent.name == "head_link"
assert right.parent and right.parent.name == "head_link"

player = EyeClipPlayer(timer_register=capture_timer)
player.play("normal_idle")
assert texture_name("left_eye_screen") == "left.png"
assert texture_name("right_eye_screen") == "right.png"

player.play("blink_once")
assert len(callbacks) == 1
for expected_index in range(1, 7):
    delay = callbacks[0]()
    assert texture_name("left_eye_screen") == f"frame_{expected_index:03d}.png"
    assert texture_name("right_eye_screen") == f"frame_{expected_index:03d}.png"
    assert delay is not None
assert callbacks[0]() is None
assert texture_name("left_eye_screen") == "left.png"
assert texture_name("right_eye_screen") == "right.png"

# Repeated creation and playback must reuse the same objects and materials.
objects_before = len(bpy.data.objects)
materials_before = len(bpy.data.materials)
create_eye_screens()
player.play("blink_once")
assert len(bpy.data.objects) == objects_before
assert len(bpy.data.materials) == materials_before

robot_control_panel.register()
state = bpy.context.scene.robot_control
assert hasattr(bpy.ops.robot_control, "play_eye_clip")
result = bpy.ops.robot_control.play_eye_clip(clip_name="normal_idle")
assert result == {"FINISHED"}
assert state.last_eye_clip == "normal_idle"
command = (PROJECT_ROOT / "runtime/behavior_command.json").read_text(encoding="utf-8")
assert '"eyes"' in command and '"clip": "normal_idle"' in command

print("PASS: Eye Clip Manager v0.1 objects, static, sequence, reuse, and UI")
