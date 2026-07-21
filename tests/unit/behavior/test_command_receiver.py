import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from behavior.command_receiver import BehaviorCommandReceiver


class RecordingExecutor:
    def __init__(self):
        self.calls = []

    def apply_command(self, command):
        if "invalid" in command:
            raise ValueError("invalid command")
        self.calls.append(command)


class BehaviorCommandReceiverTest(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.path = Path(self.temp.name) / "behavior_command.json"
        self.executor = RecordingExecutor()
        self.receiver = BehaviorCommandReceiver(self.executor, self.path)

    def tearDown(self):
        self.temp.cleanup()

    def write(self, command):
        self.path.write_text(json.dumps(command), encoding="utf-8")

    def test_executes_one_unified_command_once(self):
        command = {"joints": {"joint": 0.5}, "audio": {"clip": "hello"}, "eyes": {"clip": "blink_once"}}
        self.write(command)
        self.assertTrue(self.receiver.poll())
        self.assertFalse(self.receiver.poll())
        self.assertEqual(self.executor.calls, [command])

        # Rewriting the same command is intentional (for example, play the
        # same audio clip twice) and must create a new command revision.
        current = self.path.stat().st_mtime_ns
        os.utime(self.path, ns=(current + 1, current + 1))
        self.assertTrue(self.receiver.poll())
        self.assertEqual(self.executor.calls, [command, command])

    def test_invalid_revision_is_not_marked_as_executed(self):
        self.write({"invalid": True})
        with self.assertRaises(ValueError):
            self.receiver.poll()
        self.write({"eyes": {"clip": "normal_idle"}})
        self.assertTrue(self.receiver.poll())

    def test_missing_and_invalid_json_are_errors(self):
        with self.assertRaises(FileNotFoundError):
            self.receiver.poll()
        self.path.write_text("{", encoding="utf-8")
        with self.assertRaises(ValueError):
            self.receiver.poll()


if __name__ == "__main__":
    unittest.main()
