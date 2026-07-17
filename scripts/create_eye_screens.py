"""Create the two idempotent Blender eye-screen objects."""

from __future__ import annotations

import bpy


HEAD_OBJECT_NAME = "head_link"
SCREEN_CONFIG = {
    # head_link's origin is near the robot origin, while its imported visual
    # occupies approximately Z=0.325..0.531 m.  Keep the displays at the
    # visual head center instead of assuming the object's origin is the face.
    # URDF uses +X forward and +Y left.  The screens therefore sit just in
    # front of the head and separate along Y, with their front faces at +X.
    "left_eye_screen": {"location": (0.09, 0.04, 0.43), "size": (0.07, 0.04)},
    "right_eye_screen": {"location": (0.09, -0.04, 0.43), "size": (0.07, 0.04)},
}


def ensure_uv_plane(name: str, width: float, height: float):
    existing = bpy.data.objects.get(name)
    if existing is not None and existing.type != "MESH":
        raise RuntimeError(f"Eye screen exists but is not a mesh: {name}")
    mesh = existing.data if existing is not None else bpy.data.meshes.new(f"{name}.Mesh")
    mesh.clear_geometry()
    # YZ plane with counter-clockwise winding when viewed from +X.  Its
    # polygon normal, and therefore the texture's visible front, faces +X.
    mesh.from_pydata(
        [(0, -width / 2, -height / 2), (0, width / 2, -height / 2),
         (0, width / 2, height / 2), (0, -width / 2, height / 2)],
        [],
        [(0, 1, 2, 3)],
    )
    mesh.update()
    if mesh.uv_layers:
        mesh.uv_layers.remove(mesh.uv_layers[0])
    uv_layer = mesh.uv_layers.new(name="UVMap")
    for loop, uv in zip(mesh.polygons[0].loop_indices, ((0, 0), (1, 0), (1, 1), (0, 1))):
        uv_layer.data[loop].uv = uv
    obj = existing or bpy.data.objects.new(name, mesh)
    if existing is None:
        bpy.context.scene.collection.objects.link(obj)
    return obj


def ensure_emission_material(obj) -> None:
    name = f"{obj.name}.Material"
    material = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    material.use_nodes = True
    nodes = material.node_tree.nodes
    # Rebuild this tiny node tree so Blender's default Principled BSDF output
    # cannot remain the active output and make the screen appear solid gray.
    nodes.clear()
    output = nodes.new("ShaderNodeOutputMaterial")
    output.name = "EyeOutput"
    output.is_active_output = True
    emission = nodes.new("ShaderNodeEmission")
    emission.name = "EyeEmission"
    emission.inputs["Strength"].default_value = 2.0
    links = material.node_tree.links
    links.new(emission.outputs["Emission"], output.inputs["Surface"])
    if obj.data.materials:
        obj.data.materials[0] = material
    else:
        obj.data.materials.append(material)


def create_eye_screens() -> tuple[object, object]:
    parent = bpy.data.objects.get(HEAD_OBJECT_NAME)
    if parent is None:
        print(f"[EyeScreens] warning: head object not found: {HEAD_OBJECT_NAME}")

    screens = []
    for name, config in SCREEN_CONFIG.items():
        obj = ensure_uv_plane(name, *config["size"])
        obj.location = config["location"]
        obj.rotation_euler = (0.0, 0.0, 0.0)
        if parent is not None:
            obj.parent = parent
            obj.matrix_parent_inverse.identity()
        ensure_emission_material(obj)
        obj.hide_viewport = obj.hide_render = False
        screens.append(obj)
    return tuple(screens)


def main() -> None:
    screens = create_eye_screens()
    print("[EyeScreens] ready:", ", ".join(obj.name for obj in screens))


if __name__ == "__main__":
    main()
