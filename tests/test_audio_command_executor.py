from __future__ import annotations

import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from scripts.audio_command_executor import execute_audio_command


class AudioCommandExecutorTest(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        root = Path(self.temp.name)
        self.command = root / "audio_command.json"
        self.state = root / ".state.json"
        self.calls = []

    def tearDown(self):
        self.temp.cleanup()

    def player(self, clip_name, backend=None):
        self.calls.append((clip_name, backend))
        return True

    def write(self, audio):
        self.command.write_text(json.dumps({"audio": audio}), encoding="utf-8")

    def test_executes_clip_and_backend(self):
        self.write({"clip_name": "hello", "backend": "system"})
        self.assertTrue(execute_audio_command(self.command, self.state, self.player))
        self.assertEqual(self.calls, [("hello", "system")])

    def test_missing_backend_uses_manager_default(self):
        self.write({"clip_name": "happy"})
        self.assertTrue(execute_audio_command(self.command, self.state, self.player))
        self.assertEqual(self.calls, [("happy", None)])

    def test_unchanged_file_is_deduplicated(self):
        self.write({"clip_name": "hello"})
        self.assertTrue(execute_audio_command(self.command, self.state, self.player))
        self.assertFalse(execute_audio_command(self.command, self.state, self.player))
        self.assertEqual(len(self.calls), 1)

    def test_identical_rewrite_can_play_again(self):
        self.write({"clip_name": "hello"})
        self.assertTrue(execute_audio_command(self.command, self.state, self.player))
        old = self.command.stat().st_mtime_ns
        self.write({"clip_name": "hello"})
        os.utime(self.command, ns=(old + 1_000_000, old + 1_000_000))
        self.assertTrue(execute_audio_command(self.command, self.state, self.player))
        self.assertEqual(len(self.calls), 2)

    def test_missing_and_invalid_json_do_not_crash_or_play(self):
        self.assertFalse(execute_audio_command(self.command, self.state, self.player))
        self.command.write_text("{bad", encoding="utf-8")
        self.assertFalse(execute_audio_command(self.command, self.state, self.player))
        self.assertEqual(self.calls, [])


if __name__ == "__main__":
    unittest.main()
