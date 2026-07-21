"""Unit tests for validation and orchestration of complete Behavior commands."""

from __future__ import annotations

from collections.abc import Mapping
import unittest

from behavior.behavior_executor import BehaviorError, BehaviorExecutor
from controller.joint_controller import JointController
from controller.manual_pose_controller import ManualPoseController
from tests.support.robot_context import RobotTestContext


class RecordingJoints:
    def __init__(self, events, *, validation_error=None, execution_error=None):
        self.events = events
        self.validation_error = validation_error
        self.execution_error = execution_error

    def validate_values(self, command):
        self.events.append(("validate", "joints"))
        if self.validation_error:
            raise self.validation_error
        if not isinstance(command, Mapping):
            raise ValueError("joints must be an object")
        return dict(command)

    def apply_validated_values(self, command):
        self.events.append(("execute", "joints", dict(command)))
        if self.execution_error:
            raise self.execution_error


class RecordingManager:
    def __init__(self, name, events, *, validation_error=None, execution_error=None):
        self.name = name
        self.events = events
        self.validation_error = validation_error
        self.execution_error = execution_error

    def validate(self, command):
        self.events.append(("validate", self.name))
        if self.validation_error:
            raise self.validation_error
        if not isinstance(command, Mapping):
            raise ValueError(f"{self.name} must be an object")
        return dict(command)

    def execute_validated(self, command):
        self.events.append(("execute", self.name, dict(command)))
        if self.execution_error:
            raise self.execution_error


class RecordingJointBackend:
    def __init__(self):
        self.calls = []

    def set_joint_values(self, values, joints):
        self.calls.append(dict(values))


class BehaviorExecutorTest(unittest.TestCase):
    def runtime(self, **overrides):
        events = []
        components = {
            "joint_controller": RecordingJoints(events),
            "audio_manager": RecordingManager("audio", events),
            "eye_manager": RecordingManager("eyes", events),
        }
        components.update(overrides)
        return BehaviorExecutor(**components), events

    def test_rejects_non_object_empty_and_unknown_sections(self):
        executor = BehaviorExecutor()
        for command in (None, [], "behavior", {}, 1):
            with self.subTest(command=command), self.assertRaises(BehaviorError):
                executor.validate(command)
        with self.assertRaisesRegex(BehaviorError, "Unknown behavior sections"):
            executor.validate({"speech": {}})

    def test_each_modality_and_every_combination_execute(self):
        sections = {
            "joints": {"joint": 0.25},
            "audio": {"clip": "hello"},
            "eyes": {"clip": "idle"},
        }
        combinations = (
            ("joints",), ("audio",), ("eyes",),
            ("joints", "audio"), ("joints", "eyes"), ("audio", "eyes"),
            ("joints", "audio", "eyes"),
        )
        for names in combinations:
            with self.subTest(sections=names):
                executor, events = self.runtime()
                executor.apply_command({name: sections[name] for name in names})
                validated = [event[1] for event in events if event[0] == "validate"]
                executed = [event[1] for event in events if event[0] == "execute"]
                self.assertEqual(validated, list(names))
                self.assertEqual(executed, list(names))

    def test_missing_component_is_reported_before_execution(self):
        cases = (
            ("joint_controller", {"joints": {"joint": 0.0}}, "Joint control"),
            ("audio_manager", {"audio": {"clip": "hello"}}, "Audio Manager"),
            ("eye_manager", {"eyes": {"clip": "idle"}}, "Eye Clip Manager"),
        )
        for component, command, message in cases:
            with self.subTest(component=component):
                executor, events = self.runtime(**{component: None})
                with self.assertRaisesRegex(BehaviorError, message):
                    executor.apply_command(command)
                self.assertFalse(any(event[0] == "execute" for event in events))

    def test_all_sections_validate_before_any_section_executes(self):
        failure = ValueError("invalid eyes")
        events = []
        executor = BehaviorExecutor(
            joint_controller=RecordingJoints(events),
            audio_manager=RecordingManager("audio", events),
            eye_manager=RecordingManager("eyes", events, validation_error=failure),
        )
        with self.assertRaisesRegex(ValueError, "invalid eyes"):
            executor.apply_command({"joints": {}, "audio": {}, "eyes": {}})
        self.assertEqual(events, [
            ("validate", "joints"),
            ("validate", "audio"),
            ("validate", "eyes"),
        ])

    def test_execution_order_is_joints_then_audio_then_eyes(self):
        executor, events = self.runtime()
        executor.apply_command({"eyes": {}, "audio": {}, "joints": {}})
        executed = [event[1] for event in events if event[0] == "execute"]
        self.assertEqual(executed, ["joints", "audio", "eyes"])

    def test_execution_failure_stops_later_modalities_without_rollback(self):
        events = []
        executor = BehaviorExecutor(
            joint_controller=RecordingJoints(events),
            audio_manager=RecordingManager("audio", events, execution_error=RuntimeError("speaker failed")),
            eye_manager=RecordingManager("eyes", events),
        )
        with self.assertRaisesRegex(RuntimeError, "speaker failed"):
            executor.apply_command({"joints": {}, "audio": {}, "eyes": {}})
        executed = [event[1] for event in events if event[0] == "execute"]
        self.assertEqual(executed, ["joints", "audio"])

    def test_manual_pose_can_serve_as_joint_component(self):
        robot = RobotTestContext.load()
        name = robot.first_name()
        target = robot.safe_value(name)
        backend = RecordingJointBackend()
        pose = ManualPoseController(JointController(backend, robot.description_path))
        BehaviorExecutor(joint_controller=pose).apply_command({"joints": {name: target}})
        self.assertEqual(pose.get_joint_value(name), target)
        self.assertTrue(pose.dirty)


if __name__ == "__main__":
    unittest.main()
