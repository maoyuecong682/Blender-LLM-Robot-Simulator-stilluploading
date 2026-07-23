"""Construct the complete Blender behavior runtime."""
from audio.audio_manager import AudioManager
from audio.blender_audio_backend import BlenderAudioBackend
from behavior.behavior_executor import BehaviorExecutor
from behavior.command_receiver import BehaviorCommandReceiver
from controller.joint_controller import create_blender_controller
from expression.eye_clip_manager import EyeClipManager
from expression.blender_eye_backend import BlenderEyeBackend

def create_blender_behavior_executor(joint_controller=None) -> BehaviorExecutor:
    return BehaviorExecutor(joint_controller=joint_controller or create_blender_controller(), audio_manager=AudioManager(BlenderAudioBackend()), eye_manager=EyeClipManager(BlenderEyeBackend()))


def create_blender_command_receiver(joint_controller=None) -> BehaviorCommandReceiver:
    """Create the single external Behavior JSON receiver for Blender."""
    return BehaviorCommandReceiver(create_blender_behavior_executor(joint_controller))
