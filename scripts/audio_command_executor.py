"""Execute ``runtime/audio_command.json`` once per file revision."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Callable

try:
    from scripts.audio_manager import AudioManagerError, play_audio
except ImportError:  # Direct execution: python3 scripts/audio_command_executor.py
    from audio_manager import AudioManagerError, play_audio


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_COMMAND_PATH = PROJECT_ROOT / "runtime/audio_command.json"
DEFAULT_STATE_PATH = PROJECT_ROOT / "runtime/.audio_command_state.json"


class AudioCommandError(ValueError):
    """Raised when the command document does not match the v0.1 contract."""


def _revision(path: Path, content: bytes) -> dict[str, object]:
    """Identify one file revision while allowing an identical later rewrite."""
    return {
        "sha256": hashlib.sha256(content).hexdigest(),
        "mtime_ns": path.stat().st_mtime_ns,
    }


def _load_previous_revision(state_path: Path) -> dict[str, object] | None:
    try:
        state = json.loads(state_path.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError, OSError):
        return None
    return state if isinstance(state, dict) else None


def _save_revision(state_path: Path, revision: dict[str, object]) -> None:
    state_path.parent.mkdir(parents=True, exist_ok=True)
    state_path.write_text(json.dumps(revision, indent=2) + "\n", encoding="utf-8")


def _parse_command(content: bytes) -> tuple[str, str | None]:
    try:
        document = json.loads(content.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise AudioCommandError(f"invalid JSON: {error}") from error
    if not isinstance(document, dict):
        raise AudioCommandError("command must be a JSON object")
    audio = document.get("audio")
    if not isinstance(audio, dict):
        raise AudioCommandError("command must contain an audio object")
    unknown = set(audio) - {"clip_name", "backend"}
    if unknown:
        raise AudioCommandError(f"unknown audio fields: {sorted(unknown)}")
    clip_name = audio.get("clip_name")
    if not isinstance(clip_name, str) or not clip_name.strip():
        raise AudioCommandError("audio.clip_name must be a non-empty string")
    backend = audio.get("backend")
    if backend is not None and (not isinstance(backend, str) or not backend.strip()):
        raise AudioCommandError("audio.backend must be a non-empty string when provided")
    return clip_name, backend


def execute_audio_command(
    command_path: Path = DEFAULT_COMMAND_PATH,
    state_path: Path = DEFAULT_STATE_PATH,
    player: Callable[[str, str | None], bool] = play_audio,
) -> bool:
    """Execute a changed command; return True only when playback was requested."""
    command_path, state_path = Path(command_path), Path(state_path)
    try:
        content = command_path.read_bytes()
    except FileNotFoundError:
        print(f"[AudioCommand] warning: command file not found: {command_path}")
        return False
    except OSError as error:
        print(f"[AudioCommand] error: cannot read command file: {error}")
        return False

    try:
        revision = _revision(command_path, content)
    except OSError as error:
        print(f"[AudioCommand] error: cannot inspect command file: {error}")
        return False
    if _load_previous_revision(state_path) == revision:
        print("[AudioCommand] skip duplicate command (file has not changed)")
        return False

    try:
        clip_name, backend = _parse_command(content)
    except AudioCommandError as error:
        print(f"[AudioCommand] error: {error}")
        return False

    backend_label = backend if backend is not None else "default"
    print(f"[AudioCommand] play clip: {clip_name} backend: {backend_label}")
    try:
        player(clip_name, backend=backend)
    except (AudioManagerError, OSError, RuntimeError) as error:
        print(f"[AudioCommand] error: playback failed: {error}")
        return False

    try:
        _save_revision(state_path, revision)
    except OSError as error:
        print(f"[AudioCommand] warning: could not save dedup state: {error}")
    return True


def main() -> int:
    # Missing/invalid/duplicate commands are handled conditions, not crashes.
    execute_audio_command()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
