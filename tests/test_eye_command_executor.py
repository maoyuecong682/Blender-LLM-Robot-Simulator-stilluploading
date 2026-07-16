import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest


PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from scripts.eye_command_executor import execute_eye_command


class EyeCommandExecutorTest(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        root = Path(self.temp.name)
        self.command = root / "eye_command.json"
        self.state = root / "state.json"
        self.calls = []

    def tearDown(self):
        self.temp.cleanup()

    def write(self, value):
        self.command.write_text(json.dumps(value), encoding="utf-8")

    def test_executes_and_deduplicates_one_revision(self):
        self.write({"eyes": {"clip_name": "blink_once"}})
        player = self.calls.append
        self.assertTrue(execute_eye_command(self.command, self.state, player))
        self.assertFalse(execute_eye_command(self.command, self.state, player))
        self.assertEqual(self.calls, ["blink_once"])

    def test_invalid_command_does_not_call_player(self):
        self.write({"eyes": {"clip": "blink_once"}})
        self.assertFalse(execute_eye_command(self.command, self.state, self.calls.append))
        self.assertEqual(self.calls, [])

    def test_missing_command_is_handled(self):
        self.assertFalse(execute_eye_command(self.command, self.state, self.calls.append))


if __name__ == "__main__":
    unittest.main()
