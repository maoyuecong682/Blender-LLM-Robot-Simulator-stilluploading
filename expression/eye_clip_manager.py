"""Validated dual-eye media commands independent of Blender."""
from __future__ import annotations
import json
from pathlib import Path
from typing import Mapping, Protocol

from robot.project_config import project_path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_EYE_ROOT = project_path("eye_clips")
SUPPORTED_EYE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".mp4", ".webm", ".mov"}

class EyeClipManagerError(ValueError): pass
class EyeBackend(Protocol):
    def display(self, left: Path, right: Path, *, loop: bool, fps: float) -> None: ...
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
    def _metadata_pair(self, clip: object) -> tuple[Path, Path, bool, float] | None:
        if not isinstance(clip, str) or not clip or Path(clip).name != clip:
            return None
        meta_path = self.clip_root / clip / "meta.json"
        if not meta_path.is_file():
            return None
        try:
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as error:
            raise EyeClipManagerError(f"Invalid eye clip metadata: {meta_path}: {error}") from error
        if not isinstance(meta, Mapping) or meta.get("clip_name") != clip:
            raise EyeClipManagerError(f"Invalid eye clip metadata identity: {meta_path}")
        sources = []
        for field in ("left_source", "right_source"):
            source = meta.get(field)
            if not isinstance(source, str) or not source:
                raise EyeClipManagerError(f"{field} must be a non-empty path")
            path = (PROJECT_ROOT / source).resolve()
            try:
                path.relative_to(PROJECT_ROOT)
            except ValueError as error:
                raise EyeClipManagerError(f"Eye source escapes the project: {source}") from error
            if not path.exists():
                raise EyeClipManagerError(f"Eye source does not exist: {path}")
            sources.append(path)
        loop = meta.get("loop", True)
        if not isinstance(loop, bool):
            raise EyeClipManagerError("Eye clip metadata loop must be boolean")
        fps = meta.get("fps", 12.0)
        if isinstance(fps, bool) or not isinstance(fps, (int, float)) or fps <= 0:
            raise EyeClipManagerError("Eye clip metadata fps must be positive")
        return sources[0], sources[1], loop, float(fps)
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
            if common is not None and ("left_clip" in command or "right_clip" in command): raise EyeClipManagerError("Use eyes.clip or left_clip/right_clip, not both")
            metadata = self._metadata_pair(common) if common is not None else None
            left_id, right_id = command.get("left_clip", common), command.get("right_clip", common)
            loop = command.get("loop", metadata[2] if metadata else True)
            if not isinstance(loop, bool): raise EyeClipManagerError("eyes.loop must be boolean")
            if metadata:
                result.update(left=metadata[0], right=metadata[1], loop=loop, fps=metadata[3])
            else:
                result.update(left=self._path(left_id), right=self._path(right_id), loop=loop, fps=12.0)
        return result
    def execute_validated(self, command: Mapping[str, object]) -> None:
        if command["action"] == "play": self.backend.display(command["left"], command["right"], loop=command["loop"], fps=command["fps"])
        else: getattr(self.backend, command["action"])()
    def apply_command(self, command: object) -> None: self.execute_validated(self.validate(command))
