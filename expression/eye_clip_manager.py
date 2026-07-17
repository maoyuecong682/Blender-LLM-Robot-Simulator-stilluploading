"""Validated dual-eye media commands independent of Blender."""
from __future__ import annotations
from pathlib import Path
from typing import Mapping, Protocol

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_EYE_ROOT = PROJECT_ROOT / "expression/clips"
SUPPORTED_EYE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".mp4", ".webm", ".mov"}

class EyeClipManagerError(ValueError): pass
class EyeBackend(Protocol):
    def display(self, left: Path, right: Path, *, loop: bool) -> None: ...
    def stop(self) -> None: ...
    def clear(self) -> None: ...

class EyeClipManager:
    def __init__(self, backend: EyeBackend, clip_root: Path = DEFAULT_EYE_ROOT) -> None:
        self.backend, self.clip_root = backend, Path(clip_root).resolve()
    def clips(self) -> dict[str, Path]:
        if not self.clip_root.exists(): return {}
        return {p.relative_to(self.clip_root).with_suffix("").as_posix(): p for p in sorted(self.clip_root.rglob("*")) if p.is_file() and p.suffix.lower() in SUPPORTED_EYE_EXTENSIONS}
    def _path(self, clip: object) -> Path:
        if not isinstance(clip, str) or not clip: raise EyeClipManagerError("Eye clip id must be a non-empty string")
        path = self.clips().get(clip)
        if path is None: raise EyeClipManagerError(f"Unknown eye clip: {clip}")
        return path
    def validate(self, command: object) -> dict:
        if not isinstance(command, Mapping): raise EyeClipManagerError("eyes must be an object")
        action = command.get("action", "play")
        if action not in {"play", "stop", "clear"}: raise EyeClipManagerError(f"Unsupported eyes action: {action!r}")
        allowed = {"action"} if action != "play" else {"action", "clip", "left_clip", "right_clip", "loop"}
        unknown = set(command) - allowed
        if unknown: raise EyeClipManagerError(f"Unknown eyes fields: {sorted(unknown)}")
        result = {"action": action}
        if action == "play":
            common = command.get("clip")
            left_id, right_id = command.get("left_clip", common), command.get("right_clip", common)
            if common is not None and ("left_clip" in command or "right_clip" in command): raise EyeClipManagerError("Use eyes.clip or left_clip/right_clip, not both")
            loop = command.get("loop", True)
            if not isinstance(loop, bool): raise EyeClipManagerError("eyes.loop must be boolean")
            result.update(left=self._path(left_id), right=self._path(right_id), loop=loop)
        return result
    def execute_validated(self, command: Mapping[str, object]) -> None:
        if command["action"] == "play": self.backend.display(command["left"], command["right"], loop=command["loop"])
        else: getattr(self.backend, command["action"])()
    def apply_command(self, command: object) -> None: self.execute_validated(self.validate(command))
