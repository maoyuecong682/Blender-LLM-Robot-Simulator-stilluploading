"""WAV fixture, indexing, collision, and path-safety tests."""

from __future__ import annotations

import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import wave

from audio.audio_manager import AudioManager, AudioManagerError
from robot.project_config import project_path


class NullBackend:
    def play(self, *args, **kwargs): pass
    def stop(self): pass
    def pause(self): pass
    def resume(self): pass


class AudioManagerValidationTest(unittest.TestCase):
    def test_repository_wav_fixtures_and_metadata_are_valid(self):
        root = project_path("audio_clips")
        manager = AudioManager(NullBackend(), root)
        clips = manager.clips()
        self.assertTrue(clips)
        for clip_id, path in clips.items():
            with self.subTest(clip=clip_id):
                with wave.open(str(path), "rb") as source:
                    self.assertGreater(source.getnframes(), 0)
                    self.assertGreater(source.getframerate(), 0)
                    self.assertIn(source.getnchannels(), {1, 2})
                    self.assertIn(source.getsampwidth(), {1, 2, 3, 4})
                metadata_path = path.parent / "meta.json"
                metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
                self.assertEqual(metadata["clip_name"], clip_id)
                self.assertEqual(metadata["type"], "wav")
                self.assertEqual((Path(__file__).resolve().parents[3] / metadata["source"]).resolve(), path)

    def test_duplicate_public_clip_id_is_rejected(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "hello").mkdir()
            (root / "hello.wav").write_bytes(b"RIFF")
            (root / "hello/hello.wav").write_bytes(b"RIFF")
            with self.assertRaisesRegex(AudioManagerError, "Duplicate audio clip id"):
                AudioManager(NullBackend(), root).clips()

    def test_symlink_escape_is_rejected(self):
        with TemporaryDirectory() as directory, TemporaryDirectory() as outside:
            root = Path(directory)
            external = Path(outside) / "external.wav"
            external.write_bytes(b"RIFF")
            (root / "escape.wav").symlink_to(external)
            with self.assertRaisesRegex(AudioManagerError, "escapes configured root"):
                AudioManager(NullBackend(), root).clips()

    def test_only_verified_wav_files_are_indexed(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "valid.wav").write_bytes(b"RIFF")
            (root / "optimistic.mp3").write_bytes(b"not-mp3")
            self.assertEqual(set(AudioManager(NullBackend(), root).clips()), {"valid"})


if __name__ == "__main__":
    unittest.main()
