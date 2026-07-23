"""Construct the complete Blender behavior runtime."""
from pathlib import Path

from audio.audio_manager import AudioManager
from audio.blender_audio_backend import BlenderAudioBackend
from behavior.behavior_executor import BehaviorExecutor
from behavior.closed_loop import ClosedLoopNode
from behavior.command_receiver import BehaviorCommandReceiver
from controller.joint_controller import create_blender_controller
from expression.eye_clip_manager import EyeClipManager
from expression.blender_eye_backend import BlenderEyeBackend

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def create_blender_behavior_executor(joint_controller=None) -> BehaviorExecutor:
    return BehaviorExecutor(joint_controller=joint_controller or create_blender_controller(), audio_manager=AudioManager(BlenderAudioBackend()), eye_manager=EyeClipManager(BlenderEyeBackend()))


def create_blender_command_receiver(joint_controller=None) -> BehaviorCommandReceiver:
    """Create the single external Behavior JSON receiver for Blender."""
    return BehaviorCommandReceiver(create_blender_behavior_executor(joint_controller))


def create_blender_closed_loop_node(joint_controller=None) -> ClosedLoopNode:
    """Create the compiled-motion command/status node for the active robot."""
    controller = joint_controller or create_blender_controller()
    description = controller.description
    robot_id = description.get("robot", {}).get("id")
    if not isinstance(robot_id, str) or not robot_id:
        raise RuntimeError("Robot Description must contain robot.id")
    return ClosedLoopNode(
        controller,
        PROJECT_ROOT / "compiled" / robot_id,
    )
