"""Blender/aud playback backend with injectable output device."""

from __future__ import annotations

from pathlib import Path
from typing import Callable


def _aud_device():
    import aud
    return aud.Device()


def _aud_sound(path: Path):
    import aud
    return aud.Sound(str(path))


class BlenderAudioBackend:
    def __init__(
        self,
        *,
        device_factory: Callable = _aud_device,
        sound_factory: Callable = _aud_sound,
    ) -> None:
        self.device_factory = device_factory
        self.sound_factory = sound_factory
        self.device = None
        self.handle = None

    def play(self, path: Path, *, volume: float, loop: bool) -> None:
        sound = self.sound_factory(Path(path))
        sound = sound.loop(-1) if loop else sound
        device = self.device if self.device is not None else self.device_factory()
        new_handle = device.play(sound)
        if new_handle is None:
            raise RuntimeError(f"Blender audio device did not create a handle: {path}")
        try:
            new_handle.volume = volume
        except Exception:
            new_handle.stop()
            raise
        previous = self.handle
        self.device = device
        self.handle = new_handle
        if previous is not None:
            previous.stop()

    def stop(self) -> None:
        if self.handle is not None:
            self.handle.stop()
            self.handle = None

    def pause(self) -> None:
        if self.handle is not None:
            self.handle.pause()

    def resume(self) -> None:
        if self.handle is not None:
            self.handle.resume()
