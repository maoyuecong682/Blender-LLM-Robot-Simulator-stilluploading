"""Audio Manager v0.1 with Ubuntu system and minimal Blender backends."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import shutil
import subprocess
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parents[1]
CLIPS_ROOT = PROJECT_ROOT / "assets/audio/clips"
SUPPORTED_BACKENDS = {"system", "blender"}
SYSTEM_PLAYERS = ("paplay", "aplay", "ffplay")
SPEAKER_OBJECT_NAME = "robot_speaker"
HEAD_OBJECT_NAME = "head_link"
# Local position when parented to HEAD_OBJECT_NAME; otherwise used in world space.
SPEAKER_LOCATION = (0.0, -0.08, 0.03)
BLENDER_AUTOPLAY = True

# Keep aud objects alive after play_blender() returns.
_BLENDER_AUDIO_DEVICE = None
_BLENDER_PLAYBACK_HANDLE = None


class AudioManagerError(RuntimeError):
    """Raised when an audio clip or backend cannot be used."""


class AudioManager:
    def __init__(self, clips_root: Path = CLIPS_ROOT) -> None:
        self.clips_root = Path(clips_root).resolve()

    def load_clip_meta(self, clip_name: str) -> dict[str, Any]:
        """Load and validate one clip's metadata and resolved WAV path."""
        if not isinstance(clip_name, str) or not clip_name.strip():
            raise AudioManagerError("clip_name must be a non-empty string")
        if Path(clip_name).name != clip_name or clip_name in {".", ".."}:
            raise AudioManagerError(f"Invalid clip name: {clip_name!r}")

        clip_dir = self.clips_root / clip_name
        meta_path = clip_dir / "meta.json"
        if not meta_path.is_file():
            raise AudioManagerError(
                f"Audio clip does not exist or meta.json is missing: {clip_name} "
                f"({meta_path})"
            )
        try:
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as error:
            raise AudioManagerError(f"Invalid audio metadata JSON: {meta_path}: {error}") from error

        if not isinstance(meta, dict):
            raise AudioManagerError(f"Audio metadata must be a JSON object: {meta_path}")
        if meta.get("clip_name") != clip_name:
            raise AudioManagerError(
                f"Audio metadata clip_name {meta.get('clip_name')!r} does not match {clip_name!r}"
            )
        source = meta.get("source")
        if not isinstance(source, str) or not source:
            raise AudioManagerError(f"Audio metadata source is missing: {meta_path}")

        wav_path = (PROJECT_ROOT / source).resolve()
        try:
            wav_path.relative_to(PROJECT_ROOT)
        except ValueError as error:
            raise AudioManagerError(f"Audio source is outside the project: {source}") from error
        if not wav_path.is_file():
            raise AudioManagerError(f"Audio WAV file does not exist: {wav_path}")
        if wav_path.suffix.lower() != ".wav":
            raise AudioManagerError(f"Audio source must be a WAV file: {wav_path}")

        result = dict(meta)
        result["source_path"] = wav_path
        return result

    def play_audio(self, clip_name: str, backend: str | None = None) -> bool:
        """Play a named clip using an explicit or metadata-default backend."""
        clip_meta = self.load_clip_meta(clip_name)
        selected_backend = backend or clip_meta.get("default_backend")
        if selected_backend not in SUPPORTED_BACKENDS:
            raise AudioManagerError(
                f"Unsupported audio backend {selected_backend!r}; "
                f"expected one of {sorted(SUPPORTED_BACKENDS)}"
            )

        print(f"[AudioManager] clip={clip_name} backend={selected_backend}")
        if selected_backend == "system":
            return self.play_system(clip_meta)
        return self.play_blender(clip_meta)

    def play_system(self, clip_meta: dict[str, Any]) -> bool:
        """Play a WAV through paplay, aplay, or ffplay, in that order."""
        wav_path = Path(clip_meta["source_path"])
        player = next((name for name in SYSTEM_PLAYERS if shutil.which(name)), None)
        if player is None:
            raise AudioManagerError(
                "No supported system audio player found. Install paplay, aplay, "
                "or ffplay and try again."
            )

        if player == "ffplay":
            command = [player, "-nodisp", "-autoexit", "-loglevel", "error", str(wav_path)]
        else:
            command = [player, str(wav_path)]
        print(f"[AudioManager] system player={player} file={wav_path}")
        try:
            completed = subprocess.run(command, check=False)
        except OSError as error:
            raise AudioManagerError(f"Failed to start {player}: {error}") from error
        if completed.returncode != 0:
            raise AudioManagerError(
                f"System player {player} failed with exit code {completed.returncode}: {wav_path}"
            )
        return True

    def play_blender(self, clip_meta: dict[str, Any]) -> bool:
        """Create/reuse robot_speaker and bind the clip inside Blender."""
        try:
            import bpy
        except ImportError:
            print(
                "[AudioManager] warning: Blender backend requested outside Blender; "
                "robot_speaker was not created."
            )
            return False

        # load_clip_meta() provides source_path. The fallback keeps this public
        # method usable with a raw meta.json dictionary inside Blender.
        source_path = clip_meta.get("source_path")
        if source_path is None:
            source = clip_meta.get("source")
            if not isinstance(source, str) or not source:
                raise AudioManagerError("Blender clip metadata has no source")
            source_path = PROJECT_ROOT / source
        wav_path = Path(source_path).resolve()
        if not wav_path.is_file():
            raise AudioManagerError(f"Audio WAV file does not exist: {wav_path}")

        speaker_object = bpy.data.objects.get(SPEAKER_OBJECT_NAME)
        if speaker_object is None:
            speaker_data = bpy.data.speakers.new(SPEAKER_OBJECT_NAME)
            speaker_object = bpy.data.objects.new(SPEAKER_OBJECT_NAME, speaker_data)
            bpy.context.collection.objects.link(speaker_object)
            print(f"[AudioManager] created Blender speaker: {SPEAKER_OBJECT_NAME}")
        elif speaker_object.type != "SPEAKER":
            raise AudioManagerError(
                f"Blender object {SPEAKER_OBJECT_NAME!r} exists but is not a Speaker"
            )

        sound = bpy.data.sounds.get(wav_path.name)
        if sound is None or Path(bpy.path.abspath(sound.filepath)).resolve() != wav_path:
            sound = bpy.data.sounds.load(str(wav_path), check_existing=True)
        speaker_object.data.sound = sound
        speaker_object.data.volume = float(clip_meta.get("volume", 1.0))

        head = bpy.data.objects.get(HEAD_OBJECT_NAME)
        if head is not None:
            speaker_object.parent = head
            speaker_object.location = SPEAKER_LOCATION
            print(f"[AudioManager] parented {SPEAKER_OBJECT_NAME} to {HEAD_OBJECT_NAME}")
        else:
            speaker_object.parent = None
            speaker_object.location = SPEAKER_LOCATION
            print(f"[AudioManager] warning: Blender head object not found: {HEAD_OBJECT_NAME}")

        print(f"[AudioManager] Blender speaker loaded file={wav_path}")
        if BLENDER_AUTOPLAY:
            self._play_blender_audio_now(wav_path, speaker_object.data.volume)
        # TODO: improve Blender Speaker playback
        return True

    @staticmethod
    def _play_blender_audio_now(wav_path: Path, volume: float) -> bool:
        """Best-effort immediate playback through Blender's bundled aud module."""
        global _BLENDER_AUDIO_DEVICE, _BLENDER_PLAYBACK_HANDLE
        try:
            import aud

            if _BLENDER_AUDIO_DEVICE is None:
                _BLENDER_AUDIO_DEVICE = aud.Device()
            if _BLENDER_PLAYBACK_HANDLE is not None:
                _BLENDER_PLAYBACK_HANDLE.stop()
            sound_factory = aud.Sound(str(wav_path))
            _BLENDER_PLAYBACK_HANDLE = _BLENDER_AUDIO_DEVICE.play(sound_factory)
            _BLENDER_PLAYBACK_HANDLE.volume = volume
            print(f"[AudioManager] Blender aud playback started file={wav_path}")
            return True
        except Exception as error:
            # Speaker and sound datablocks remain valid even if the current
            # Blender/audio-device context cannot start immediate playback.
            print(f"[AudioManager] warning: Blender immediate playback unavailable: {error}")
            return False


_DEFAULT_MANAGER = AudioManager()


def play_audio(clip_name: str, backend: str | None = None) -> bool:
    """Convenience API used by the UI and future command executor."""
    return _DEFAULT_MANAGER.play_audio(clip_name, backend=backend)

# TODO: improve Blender Speaker playback
# TODO: add TTS backend
# TODO: add hardware audio backend


def main() -> int:
    parser = argparse.ArgumentParser(description="Play a named robot audio clip")
    parser.add_argument("clip_name", help="clip directory name, e.g. hello")
    parser.add_argument("--backend", choices=sorted(SUPPORTED_BACKENDS))
    args = parser.parse_args()
    try:
        play_audio(args.clip_name, backend=args.backend)
    except AudioManagerError as error:
        print(f"[AudioManager] error: {error}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
