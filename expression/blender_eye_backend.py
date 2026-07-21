"""Blender backend for two head-mounted emissive eye displays."""

from __future__ import annotations

from pathlib import Path
from typing import Callable

import bpy

from robot.project_config import load_robot_config


class BlenderEyeBackend:
    """Create/reuse the eye screens and display static or PNG-sequence media."""

    def __init__(
        self,
        parent_name: str | None = None,
        screen_config: dict | None = None,
        timer_register: Callable = bpy.app.timers.register,
    ) -> None:
        configured = load_robot_config().get("eye_display", {})
        if not isinstance(configured, dict):
            raise RuntimeError("configs/robot.json eye_display must be an object")
        self.parent_name = parent_name or configured.get("parent")
        self.screen_config = screen_config or configured.get("screens")
        if not isinstance(self.parent_name, str) or not self.parent_name:
            raise RuntimeError("Eye display parent is not configured")
        if not isinstance(self.screen_config, dict) or set(self.screen_config) != {"left", "right"}:
            raise RuntimeError("Eye display screens must explicitly configure left and right")
        for side in ("left", "right"):
            config = self.screen_config[side]
            if not isinstance(config, dict) or not isinstance(config.get("object"), str):
                raise RuntimeError(f"Eye display {side} screen must configure an object name")
        if self.screen_config["left"]["object"] == self.screen_config["right"]["object"]:
            raise RuntimeError("Left and right eye screens must use different objects")
        self._timer_register = timer_register
        self._generation = 0

    def _screen(self, side: str):
        config = self.screen_config[side]
        name = config["object"]
        obj = bpy.data.objects.get(name)
        if obj is not None and obj.type != "MESH":
            raise RuntimeError(f"Eye screen exists but is not a mesh: {name}")

        if obj is None:
            mesh = bpy.data.meshes.new(name + ".Mesh")
            obj = bpy.data.objects.new(name, mesh)
            bpy.context.scene.collection.objects.link(obj)
        else:
            mesh = obj.data

        width, height = config["size"]
        mesh.clear_geometry()
        mesh.from_pydata(
            [
                (0, -width / 2, -height / 2),
                (0, width / 2, -height / 2),
                (0, width / 2, height / 2),
                (0, -width / 2, height / 2),
            ],
            [],
            [(0, 1, 2, 3)],
        )
        mesh.update()
        if mesh.uv_layers:
            mesh.uv_layers.remove(mesh.uv_layers[0])
        uv_layer = mesh.uv_layers.new(name="UVMap")
        uvs = ((0, 0), (1, 0), (1, 1), (0, 1))
        for loop, uv in zip(mesh.polygons[0].loop_indices, uvs):
            uv_layer.data[loop].uv = uv

        parent = bpy.data.objects.get(self.parent_name)
        if parent is None:
            raise RuntimeError(f"Eye screen parent not found: {self.parent_name}")
        obj.parent = parent
        obj.matrix_parent_inverse.identity()
        obj.location = config["location"]
        obj.rotation_euler = (0.0, 0.0, 0.0)
        obj.hide_viewport = obj.hide_render = False
        self._ensure_material(obj)
        return obj

    @staticmethod
    def _ensure_material(obj):
        name = obj.name + ".Material"
        material = bpy.data.materials.get(name) or bpy.data.materials.new(name)
        material.use_nodes = True
        nodes = material.node_tree.nodes
        nodes.clear()
        output = nodes.new("ShaderNodeOutputMaterial")
        output.name = "EyeOutput"
        emission = nodes.new("ShaderNodeEmission")
        emission.name = "EyeEmission"
        emission.inputs["Strength"].default_value = 2.0
        texture = nodes.new("ShaderNodeTexImage")
        texture.name = "EyeTexture"
        texture.interpolation = "Closest"
        material.node_tree.links.new(texture.outputs["Color"], emission.inputs["Color"])
        material.node_tree.links.new(emission.outputs["Emission"], output.inputs["Surface"])
        if obj.data.materials:
            obj.data.materials[0] = material
        else:
            obj.data.materials.append(material)
        return material

    def ensure_screens(self) -> tuple[object, object]:
        """Return physical screens in the stable semantic order (left, right)."""
        return self._screen("left"), self._screen("right")

    @staticmethod
    def _frames(path: Path) -> list[Path]:
        if path.is_dir():
            frames = sorted(path.glob("frame_*.png"))
            if not frames:
                raise RuntimeError(f"Eye sequence contains no PNG frames: {path}")
            return frames
        if not path.is_file():
            raise RuntimeError(f"Eye media does not exist: {path}")
        return [path]

    @staticmethod
    def _show(screen, path: Path) -> None:
        texture = screen.data.materials[0].node_tree.nodes["EyeTexture"]
        texture.image = bpy.data.images.load(str(path), check_existing=True)
        screen.hide_viewport = screen.hide_render = False

    def display(
        self,
        left: Path,
        right: Path,
        *,
        loop: bool,
        fps: float = 12.0,
    ) -> None:
        left_frames, right_frames = self._frames(left), self._frames(right)
        if len(left_frames) != len(right_frames):
            raise RuntimeError("Left and right eye sequences must have equal frame counts")
        screens = self.ensure_screens()
        self._generation += 1
        generation = self._generation
        self._show(screens[0], left_frames[0])
        self._show(screens[1], right_frames[0])
        bpy.context.view_layer.update()
        if len(left_frames) == 1:
            return

        index = 1
        interval = 1.0 / float(fps)

        def advance():
            nonlocal index
            if generation != self._generation:
                return None
            if index >= len(left_frames):
                if not loop:
                    return None
                index = 0
            self._show(screens[0], left_frames[index])
            self._show(screens[1], right_frames[index])
            bpy.context.view_layer.update()
            index += 1
            return interval

        self._timer_register(advance, first_interval=interval)

    def stop(self) -> None:
        self._generation += 1

    def clear(self) -> None:
        self.stop()
        for config in self.screen_config.values():
            name = config["object"]
            obj = bpy.data.objects.get(name)
            if obj:
                obj.hide_viewport = obj.hide_render = True
