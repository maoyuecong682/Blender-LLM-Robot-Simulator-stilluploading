"""Route one behavior JSON object to independent modality managers."""
from typing import Mapping

class BehaviorError(ValueError): pass

class BehaviorExecutor:
    def __init__(self, *, joint_controller=None, audio_manager=None, eye_manager=None) -> None:
        self.joint_controller, self.audio_manager, self.eye_manager = joint_controller, audio_manager, eye_manager
    def validate(self, command: object) -> dict:
        if not isinstance(command, Mapping) or not command: raise BehaviorError("Behavior must be a non-empty JSON object")
        unknown = set(command) - {"joints", "audio", "eyes"}
        if unknown: raise BehaviorError(f"Unknown behavior sections: {sorted(unknown)}")
        prepared = {}
        if "joints" in command:
            if self.joint_controller is None: raise BehaviorError("Joint control is unavailable")
            prepared["joints"] = self.joint_controller.validate_values(command["joints"])
        if "audio" in command:
            if self.audio_manager is None: raise BehaviorError("Audio Manager is unavailable")
            prepared["audio"] = self.audio_manager.validate(command["audio"])
        if "eyes" in command:
            if self.eye_manager is None: raise BehaviorError("Eye Clip Manager is unavailable")
            prepared["eyes"] = self.eye_manager.validate(command["eyes"])
        return prepared
    def apply_command(self, command: object) -> None:
        prepared = self.validate(command)
        if "joints" in prepared: self.joint_controller.apply_validated_values(prepared["joints"])
        if "audio" in prepared: self.audio_manager.execute_validated(prepared["audio"])
        if "eyes" in prepared: self.eye_manager.execute_validated(prepared["eyes"])
