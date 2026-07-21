"""Blender/aud playback backend."""
from pathlib import Path
import aud

class BlenderAudioBackend:
    def __init__(self) -> None:
        self.device, self.handle = None, None
    def play(self, path: Path, *, volume: float, loop: bool) -> None:
        self.stop()
        if self.device is None:
            self.device = aud.Device()
        factory = aud.Sound(str(path)); factory = factory.loop(-1) if loop else factory
        self.handle = self.device.play(factory); self.handle.volume = volume
    def stop(self) -> None:
        if self.handle is not None: self.handle.stop(); self.handle = None
    def pause(self) -> None:
        if self.handle is not None: self.handle.pause()
    def resume(self) -> None:
        if self.handle is not None: self.handle.resume()
