"""Create two head-mounted emissive displays and feed image/movie clips to them."""
from pathlib import Path
import bpy

class BlenderEyeBackend:
    SCREEN_NAMES = ("RobotEyeScreen.L", "RobotEyeScreen.R")
    def __init__(self, parent_name: str = "head_link") -> None:
        self.parent_name = parent_name
    def _screen(self, name: str, x: float):
        obj = bpy.data.objects.get(name)
        if obj is not None: return obj
        parent = bpy.data.objects.get(self.parent_name)
        if parent is None: raise RuntimeError(f"Eye screen parent not found: {self.parent_name}")
        mesh = bpy.data.meshes.new(name + ".Mesh")
        mesh.from_pydata([(-.035, 0, -.02), (.035, 0, -.02), (.035, 0, .02), (-.035, 0, .02)], [], [(0, 1, 2, 3)])
        obj = bpy.data.objects.new(name, mesh); bpy.context.collection.objects.link(obj)
        obj.parent = parent; obj.location = (x, -.105, .035); obj.rotation_euler[0] = 1.57079632679
        return obj
    def _material(self, obj, path: Path, loop: bool) -> None:
        material = bpy.data.materials.get(obj.name + ".Material") or bpy.data.materials.new(obj.name + ".Material")
        material.use_nodes = True; nodes = material.node_tree.nodes; nodes.clear()
        output = nodes.new("ShaderNodeOutputMaterial"); emission = nodes.new("ShaderNodeEmission")
        texture = nodes.new("ShaderNodeTexImage")
        frames = sorted(path.glob("frame_*.png")) if path.is_dir() else []
        source = frames[0] if frames else path
        image = bpy.data.images.load(str(source), check_existing=True); texture.image = image
        if frames:
            image.source = "SEQUENCE"
            texture.image_user.frame_duration = len(frames)
        if image.source in {"MOVIE", "SEQUENCE"}:
            texture.image_user.use_auto_refresh = True; texture.image_user.use_cyclic = loop
        material.node_tree.links.new(texture.outputs["Color"], emission.inputs["Color"])
        material.node_tree.links.new(texture.outputs["Alpha"], emission.inputs["Strength"])
        emission.inputs["Strength"].default_value = 2.0
        material.node_tree.links.new(emission.outputs["Emission"], output.inputs["Surface"])
        if obj.data.materials: obj.data.materials[0] = material
        else: obj.data.materials.append(material)
        obj.hide_viewport = obj.hide_render = False
    def display(self, left: Path, right: Path, *, loop: bool) -> None:
        for name, x, path in zip(self.SCREEN_NAMES, (-.045, .045), (left, right)):
            self._material(self._screen(name, x), path, loop)
        bpy.context.scene.frame_set(bpy.context.scene.frame_current)
    def stop(self) -> None:
        for name in self.SCREEN_NAMES:
            obj = bpy.data.objects.get(name)
            if obj: obj.hide_viewport = False
    def clear(self) -> None:
        for name in self.SCREEN_NAMES:
            obj = bpy.data.objects.get(name)
            if obj: obj.hide_viewport = obj.hide_render = True
