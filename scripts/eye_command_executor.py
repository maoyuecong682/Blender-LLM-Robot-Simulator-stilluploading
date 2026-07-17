"""Execute ``runtime/eye_command.json`` once per file revision."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Callable


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_COMMAND_PATH = PROJECT_ROOT / "runtime/eye_command.json"
DEFAULT_STATE_PATH = PROJECT_ROOT / "runtime/.eye_command_state.json"


class EyeCommandError(ValueError):
    pass


def _default_player(clip_name: str) -> None:
    from scripts.eye_clip_manager import play_eye_clip
    play_eye_clip(clip_name)


def _revision(path: Path, content: bytes) -> dict[str, object]:
    return {"sha256": hashlib.sha256(content).hexdigest(), "mtime_ns": path.stat().st_mtime_ns}


def _previous_revision(path: Path) -> dict[str, object] | None:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError, OSError):
        return None
    return value if isinstance(value, dict) else None


def _parse(content: bytes) -> str:
    try:
        document = json.loads(content.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise EyeCommandError(f"invalid JSON: {error}") from error
    if not isinstance(document, dict) or set(document) != {"eyes"}:
        raise EyeCommandError("command must contain only an eyes object")
    eyes = document["eyes"]
    if not isinstance(eyes, dict) or set(eyes) != {"clip_name"}:
        raise EyeCommandError("eyes must contain only clip_name")
    clip_name = eyes["clip_name"]
    if not isinstance(clip_name, str) or not clip_name.strip():
        raise EyeCommandError("eyes.clip_name must be a non-empty string")
    return clip_name


def execute_eye_command(
    command_path: Path = DEFAULT_COMMAND_PATH,
    state_path: Path = DEFAULT_STATE_PATH,
    player: Callable[[str], None] = _default_player,
) -> bool:
    try:
        content = Path(command_path).read_bytes()
        revision = _revision(Path(command_path), content)
    except FileNotFoundError:
        print(f"[EyeCommand] warning: command file not found: {command_path}")
        return False
    except OSError as error:
        print(f"[EyeCommand] error: cannot read command file: {error}")
        return False
    if _previous_revision(Path(state_path)) == revision:
        print("[EyeCommand] skip duplicate command (file has not changed)")
        return False
    try:
        clip_name = _parse(content)
        print(f"[EyeCommand] play clip: {clip_name}")
        player(clip_name)
    except (EyeCommandError, ValueError, OSError, RuntimeError) as error:
        print(f"[EyeCommand] error: {error}")
        return False
    try:
        Path(state_path).parent.mkdir(parents=True, exist_ok=True)
        Path(state_path).write_text(json.dumps(revision, indent=2) + "\n", encoding="utf-8")
    except OSError as error:
        print(f"[EyeCommand] warning: could not save dedup state: {error}")
    return True


if __name__ == "__main__":
    execute_eye_command()
