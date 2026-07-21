"""Decode a real WAV with Blender aud and exercise backend transport logic."""

from pathlib import Path
import sys

PROJECT_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(PROJECT_ROOT))

import aud

from audio.blender_audio_backend import BlenderAudioBackend
from robot.project_config import project_path


class Handle:
    def __init__(self, events):
        self.events, self.volume = events, None
    def stop(self): self.events.append("stop")
    def pause(self): self.events.append("pause")
    def resume(self): self.events.append("resume")


class Device:
    def __init__(self, events): self.events = events
    def play(self, sound):
        if not isinstance(sound, aud.Sound):
            raise AssertionError("Backend did not pass a real Blender aud.Sound")
        self.events.append("play")
        return Handle(self.events)


def main():
    wav = project_path("audio_clips") / "hello/hello.wav"
    decoded = aud.Sound(str(wav))
    if decoded.length <= 0:
        raise AssertionError("Blender decoded an empty WAV")

    events = []
    backend = BlenderAudioBackend(device_factory=lambda: Device(events))
    backend.play(wav, volume=0.5, loop=False)
    if backend.handle is None or backend.handle.volume != 0.5:
        raise AssertionError("Blender audio handle was not initialized")
    backend.pause(); backend.resume()
    backend.play(wav, volume=0.7, loop=True)
    backend.stop(); backend.stop()
    if events != ["play", "pause", "resume", "play", "stop", "stop"]:
        raise AssertionError(f"Unexpected Blender audio state transitions: {events}")
    print(f"PASS: Blender aud decoded {wav.name} and backend transport is consistent")


if __name__ == "__main__":
    main()
