"""Validated, backend-independent audio behavior manager."""
from __future__ import annotations
import math
from pathlib import Path
from typing import Mapping, Protocol

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_AUDIO_ROOT = PROJECT_ROOT / "assets/audio/clips"
SUPPORTED_AUDIO_EXTENSIONS = {".wav", ".mp3", ".ogg", ".flac", ".m4a"}

class AudioManagerError(ValueError): pass

class AudioBackend(Protocol):
    def play(self, path: Path, *, volume: float, loop: bool) -> None: ...
    def stop(self) -> None: ...
    def pause(self) -> None: ...
    def resume(self) -> None: ...

class AudioManager:
    def __init__(self, backend: AudioBackend, audio_root: Path = DEFAULT_AUDIO_ROOT) -> None:
        self.backend = backend
        self.audio_root = Path(audio_root).resolve()

    def clips(self) -> dict[str, Path]:
        if not self.audio_root.exists(): return {}
        paths = [p for p in sorted(self.audio_root.rglob("*")) if p.is_file() and p.suffix.lower() in SUPPORTED_AUDIO_EXTENSIONS]
        result = {p.relative_to(self.audio_root).with_suffix("").as_posix(): p for p in paths}
        for path in paths:
            # Asset packs conventionally use clips/<id>/<id>.wav.  Accept the
            # public clip id while retaining support for flat and nested roots.
            if path.parent.name == path.stem:
                result.setdefault(path.stem, path)
        return result

    def _clip_path(self, clip: object) -> Path:
        if not isinstance(clip, str) or not clip.strip(): raise AudioManagerError("audio.clip must be a non-empty clip id")
        path = self.clips().get(clip)
        if path is None: raise AudioManagerError(f"Unknown audio clip: {clip}")
        return path

    def validate(self, command: object) -> dict:
        if not isinstance(command, Mapping): raise AudioManagerError("audio must be an object")
        action = command.get("action", "play")
        if action not in {"play", "stop", "pause", "resume"}: raise AudioManagerError(f"Unsupported audio action: {action!r}")
        allowed = {"action"} if action != "play" else {"action", "clip", "volume", "loop"}
        unknown = set(command) - allowed
        if unknown: raise AudioManagerError(f"Unknown audio fields: {sorted(unknown)}")
        result = {"action": action}
        if action == "play":
            volume, loop = command.get("volume", 1.0), command.get("loop", False)
            if isinstance(volume, bool) or not isinstance(volume, (int, float)): raise AudioManagerError("audio.volume must be numeric")
            volume = float(volume)
            if not math.isfinite(volume) or not 0 <= volume <= 1: raise AudioManagerError("audio.volume must be between 0 and 1")
            if not isinstance(loop, bool): raise AudioManagerError("audio.loop must be boolean")
            result.update(path=self._clip_path(command.get("clip")), volume=volume, loop=loop)
        return result

    def execute_validated(self, command: Mapping[str, object]) -> None:
        action = command["action"]
        if action == "play": self.backend.play(command["path"], volume=command["volume"], loop=command["loop"])
        else: getattr(self.backend, action)()

    def apply_command(self, command: object) -> None: self.execute_validated(self.validate(command))
