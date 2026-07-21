"""Validated, backend-independent WAV behavior manager."""

from __future__ import annotations

import math
from pathlib import Path
from typing import Mapping, Protocol

from robot.project_config import project_path

DEFAULT_AUDIO_ROOT = project_path("audio_clips")
SUPPORTED_AUDIO_EXTENSIONS = {".wav"}


class AudioManagerError(ValueError):
    pass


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
        if not self.audio_root.exists():
            return {}
        result: dict[str, Path] = {}
        for candidate in sorted(self.audio_root.rglob("*")):
            if not candidate.is_file() or candidate.suffix.lower() not in SUPPORTED_AUDIO_EXTENSIONS:
                continue
            resolved = candidate.resolve()
            try:
                relative = resolved.relative_to(self.audio_root)
            except ValueError as error:
                raise AudioManagerError(f"Audio clip escapes configured root: {candidate}") from error
            clip_id = candidate.stem if candidate.parent.name == candidate.stem else relative.with_suffix("").as_posix()
            previous = result.get(clip_id)
            if previous is not None and previous != resolved:
                raise AudioManagerError(f"Duplicate audio clip id {clip_id!r}: {previous} and {resolved}")
            result[clip_id] = resolved
        return result

    def _clip_path(self, clip: object) -> Path:
        if not isinstance(clip, str) or not clip.strip():
            raise AudioManagerError("audio.clip must be a non-empty clip id")
        path = self.clips().get(clip)
        if path is None or not path.is_file():
            raise AudioManagerError(f"Unknown audio clip: {clip}")
        return path

    def validate(self, command: object) -> dict:
        if not isinstance(command, Mapping):
            raise AudioManagerError("audio must be an object")
        action = command.get("action", "play")
        if action not in {"play", "stop", "pause", "resume"}:
            raise AudioManagerError(f"Unsupported audio action: {action!r}")
        allowed = {"action"} if action != "play" else {"action", "clip", "volume", "loop"}
        unknown = set(command) - allowed
        if unknown:
            raise AudioManagerError(f"Unknown audio fields: {sorted(unknown)}")
        result = {"action": action}
        if action == "play":
            volume, loop = command.get("volume", 1.0), command.get("loop", False)
            if isinstance(volume, bool) or not isinstance(volume, (int, float)):
                raise AudioManagerError("audio.volume must be numeric")
            volume = float(volume)
            if not math.isfinite(volume) or not 0 <= volume <= 1:
                raise AudioManagerError("audio.volume must be between 0 and 1")
            if not isinstance(loop, bool):
                raise AudioManagerError("audio.loop must be boolean")
            result.update(path=self._clip_path(command.get("clip")), volume=volume, loop=loop)
        return result

    def execute_validated(self, command: Mapping[str, object]) -> None:
        action = command["action"]
        if action == "play":
            self.backend.play(command["path"], volume=command["volume"], loop=command["loop"])
        else:
            getattr(self.backend, action)()

    def apply_command(self, command: object) -> None:
        self.execute_validated(self.validate(command))
