"""Playback state-machine tests without requiring a physical audio device."""

from __future__ import annotations

from pathlib import Path
import unittest

from audio.blender_audio_backend import BlenderAudioBackend


class FakeSound:
    def __init__(self, name, events):
        self.name, self.events, self.loop_count = name, events, None

    def loop(self, count):
        self.loop_count = count
        self.events.append(("loop", self.name, count))
        return self


class FakeHandle:
    def __init__(self, name, events):
        self.name, self.events, self.volume = name, events, None

    def stop(self): self.events.append(("stop", self.name))
    def pause(self): self.events.append(("pause", self.name))
    def resume(self): self.events.append(("resume", self.name))


class FakeDevice:
    def __init__(self, events):
        self.events = events

    def play(self, sound):
        self.events.append(("play", sound.name))
        return FakeHandle(sound.name, self.events)


class BlenderAudioBackendStateTest(unittest.TestCase):
    def setUp(self):
        self.events = []
        self.backend = BlenderAudioBackend(
            device_factory=lambda: FakeDevice(self.events),
            sound_factory=lambda path: FakeSound(path.name, self.events),
        )

    def test_complete_transport_state_machine(self):
        self.backend.pause(); self.backend.resume(); self.backend.stop()
        self.assertEqual(self.events, [])
        self.backend.play(Path("a.wav"), volume=0.4, loop=True)
        first = self.backend.handle
        self.assertEqual(first.volume, 0.4)
        self.backend.pause(); self.backend.resume()
        self.backend.play(Path("b.wav"), volume=0.8, loop=False)
        second = self.backend.handle
        self.assertIsNot(first, second)
        self.assertIn(("loop", "a.wav", -1), self.events)
        self.assertIn(("stop", "a.wav"), self.events)
        self.backend.stop(); self.backend.stop()
        self.assertIsNone(self.backend.handle)
        self.assertEqual(self.events.count(("stop", "b.wav")), 1)

    def test_failed_replacement_preserves_current_handle(self):
        self.backend.play(Path("a.wav"), volume=1.0, loop=False)
        current = self.backend.handle
        self.backend.sound_factory = lambda path: (_ for _ in ()).throw(RuntimeError("decode failed"))
        with self.assertRaisesRegex(RuntimeError, "decode failed"):
            self.backend.play(Path("broken.wav"), volume=1.0, loop=False)
        self.assertIs(self.backend.handle, current)
        self.assertNotIn(("stop", "a.wav"), self.events)


if __name__ == "__main__":
    unittest.main()
