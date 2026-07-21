from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

PROJECT_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(PROJECT_ROOT))

from audio.audio_manager import AudioManager, AudioManagerError
from expression.eye_clip_manager import EyeClipManager, EyeClipManagerError

class RecordingAudio:
    def __init__(self): self.calls = []
    def play(self, path, **options): self.calls.append(("play", path.name, options))
    def stop(self): self.calls.append(("stop",))
    def pause(self): self.calls.append(("pause",))
    def resume(self): self.calls.append(("resume",))
class RecordingEyes:
    def __init__(self): self.calls = []
    def display(self, left, right, **options): self.calls.append((left.name, right.name, options))
    def stop(self): self.calls.append(("stop",))
    def clear(self): self.calls.append(("clear",))
class MultimodalManagersTest(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory(); root = Path(self.temp.name)
        self.audio_root = root / "audio"; self.eye_root = root / "eyes"
        self.audio_root.mkdir(); self.eye_root.mkdir()
        (self.audio_root / "hello.wav").write_bytes(b"RIFF")
        (self.eye_root / "happy.mp4").write_bytes(b"video")
        self.audio_backend, self.eye_backend = RecordingAudio(), RecordingEyes()
        self.audio = AudioManager(self.audio_backend, self.audio_root)
        self.eyes = EyeClipManager(self.eye_backend, self.eye_root)
    def tearDown(self): self.temp.cleanup()
    def test_audio_play_and_transport(self):
        self.audio.apply_command({"clip":"hello", "volume":.4, "loop":True})
        self.audio.apply_command({"action":"pause"}); self.audio.apply_command({"action":"resume"}); self.audio.apply_command({"action":"stop"})
        self.assertEqual(self.audio_backend.calls[0], ("play", "hello.wav", {"volume":.4, "loop":True}))
        self.assertEqual([c[0] for c in self.audio_backend.calls[1:]], ["pause", "resume", "stop"])
    def test_audio_rejects_unknown_clip_and_bad_volume(self):
        with self.assertRaises(AudioManagerError): self.audio.validate({"clip":"missing"})
        with self.assertRaises(AudioManagerError): self.audio.validate({"clip":"hello", "volume":2})
        self.assertEqual(self.audio_backend.calls, [])
    def test_eye_common_and_independent_clips(self):
        self.eyes.apply_command({"clip":"happy", "loop":False})
        self.assertEqual(self.eye_backend.calls[0], ("happy.mp4", "happy.mp4", {"loop":False, "fps":12.0}))
    def test_eye_invalid_shape_is_side_effect_free(self):
        with self.assertRaises(EyeClipManagerError): self.eyes.apply_command({"clip":"happy", "left_clip":"happy"})
        self.assertEqual(self.eye_backend.calls, [])
    def test_repository_asset_ids_are_resolved_by_behavior_managers(self):
        audio = AudioManager(self.audio_backend)
        eyes = EyeClipManager(self.eye_backend)
        self.assertEqual(audio.validate({"clip":"hello"})["path"].name, "hello.wav")
        prepared = eyes.validate({"clip":"normal_idle"})
        self.assertEqual((prepared["left"].name, prepared["right"].name), ("left.png", "right.png"))

if __name__ == "__main__": unittest.main()
