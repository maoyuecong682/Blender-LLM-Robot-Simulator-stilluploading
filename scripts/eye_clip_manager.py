"""Eye Clip Manager v0.1 for Blender: static PNG and PNG sequences only."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Callable

import bpy

from scripts.create_eye_screens import create_eye_screens


PROJECT_ROOT = Path(__file__).resolve().parents[1]
CLIP_ROOT = PROJECT_ROOT / "assets/eyes/clips"
SCREEN_NAMES = ("left_eye_screen", "right_eye_screen")
SUPPORTED_TYPES = {"static", "sequence"}


class EyeClipError(ValueError):
    """Raised for missing or invalid v0.1 clips."""


def _project_path(value: object) -> Path:
    if not isinstance(value, str) or not value:
        raise EyeClipError("eye source must be a non-empty path string")
    path = (PROJECT_ROOT / value).resolve()
    if PROJECT_ROOT not in path.parents:
        raise EyeClipError(f"eye source escapes the project: {value}")
    return path


def load_clip(clip_name: str) -> dict[str, object]:
    if not isinstance(clip_name, str) or not clip_name or Path(clip_name).name != clip_name:
        raise EyeClipError("clip_name must be a simple non-empty name")
    meta_path = CLIP_ROOT / clip_name / "meta.json"
    try:
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
    except FileNotFoundError as error:
        raise EyeClipError(f"eye clip metadata not found: {meta_path}") from error
    except json.JSONDecodeError as error:
        raise EyeClipError(f"invalid eye clip metadata: {meta_path}: {error}") from error
    required = {"clip_name", "type", "fps", "loop", "left_source", "right_source", "description"}
    missing = required - set(meta) if isinstance(meta, dict) else required
    if not isinstance(meta, dict) or missing:
        raise EyeClipError(f"eye clip metadata missing fields: {sorted(missing)}")
    if meta["clip_name"] != clip_name:
        raise EyeClipError(f"metadata clip_name does not match directory: {clip_name}")
    if meta["type"] not in SUPPORTED_TYPES:
        # TODO: support video/mp4 clips.
        # TODO: support gif clips.
        raise EyeClipError(f"unsupported eye clip type in v0.1: {meta['type']!r}")
    if isinstance(meta["fps"], bool) or not isinstance(meta["fps"], (int, float)) or meta["fps"] <= 0:
        raise EyeClipError("eye clip fps must be positive")
    if not isinstance(meta["loop"], bool):
        raise EyeClipError("eye clip loop must be boolean")
    return meta


def _sequence_paths(source: object) -> list[Path]:
    directory = _project_path(source)
    paths = sorted(directory.glob("frame_*.png"))
    if not paths:
        raise EyeClipError(f"eye sequence contains no PNG frames: {directory}")
    return paths


def resolve_sources(meta: dict[str, object]) -> tuple[list[Path], list[Path]]:
    if meta["type"] == "static":
        sides = ([_project_path(meta["left_source"])], [_project_path(meta["right_source"])])
    else:
        sides = (_sequence_paths(meta["left_source"]), _sequence_paths(meta["right_source"]))
        if len(sides[0]) != len(sides[1]):
            raise EyeClipError("left and right eye sequences must have the same frame count")
    for path in (*sides[0], *sides[1]):
        if not path.is_file():
            raise EyeClipError(f"eye image not found: {path}")
    return sides


def _set_screen_image(screen_name: str, path: Path) -> None:
    obj = bpy.data.objects.get(screen_name)
    if obj is None:
        raise EyeClipError(f"eye screen object not found: {screen_name}")
    material = bpy.data.materials.get(f"{screen_name}.Material")
    if material is None or not material.use_nodes:
        raise EyeClipError(f"eye screen material not found: {screen_name}.Material")
    nodes = material.node_tree.nodes
    texture = nodes.get("EyeTexture") or nodes.new("ShaderNodeTexImage")
    texture.name = "EyeTexture"
    texture.interpolation = "Closest"
    texture.image = bpy.data.images.load(str(path), check_existing=True)
    emission = nodes.get("EyeEmission")
    if emission is None:
        raise EyeClipError(f"eye emission node not found: {screen_name}.Material")
    links = material.node_tree.links
    if not any(link.from_node == texture and link.to_node == emission for link in links):
        links.new(texture.outputs["Color"], emission.inputs["Color"])
    obj.hide_viewport = obj.hide_render = False


class EyeClipPlayer:
    def __init__(self, timer_register: Callable = bpy.app.timers.register) -> None:
        self._timer_register = timer_register
        self._generation = 0
        self.current_clip = ""

    def _show(self, left: Path, right: Path) -> None:
        _set_screen_image(SCREEN_NAMES[0], left)
        _set_screen_image(SCREEN_NAMES[1], right)
        bpy.context.view_layer.update()

    def play(self, clip_name: str) -> None:
        meta = load_clip(clip_name)
        left, right = resolve_sources(meta)
        create_eye_screens()
        self._generation += 1
        generation = self._generation
        self.current_clip = clip_name
        self._show(left[0], right[0])
        if meta["type"] == "static":
            print(f"[EyeClip] showing static clip: {clip_name}")
            return

        frame_index = 1
        interval = 1.0 / float(meta["fps"])

        def advance():
            nonlocal frame_index
            if generation != self._generation:
                return None
            if frame_index >= len(left):
                self.play("normal_idle")
                return None
            self._show(left[frame_index], right[frame_index])
            frame_index += 1
            return interval

        self._timer_register(advance, first_interval=interval)
        print(f"[EyeClip] playing sequence: {clip_name} ({len(left)} frames at {meta['fps']} fps)")


_PLAYER = EyeClipPlayer()


def play_eye_clip(clip_name: str) -> None:
    """Play a named v0.1 clip on the two independent Blender screens."""
    _PLAYER.play(clip_name)
