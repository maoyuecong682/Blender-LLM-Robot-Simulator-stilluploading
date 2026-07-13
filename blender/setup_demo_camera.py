"""Create and aim a presentation camera for the Unitree G1 demo scene."""

from __future__ import annotations

import bpy
from mathutils import Vector


CAMERA_NAME = "G1_Demo_Camera"


def robot_bounds():
    """Return world-space bounds of all visible robot mesh objects."""
    points = []
    for obj in bpy.context.scene.objects:
        if obj.type != "MESH" or obj.hide_render:
            continue
        points.extend(obj.matrix_world @ Vector(corner) for corner in obj.bound_box)

    if not points:
        raise RuntimeError("No visible robot mesh objects found in the scene")

    minimum = Vector((min(p.x for p in points), min(p.y for p in points), min(p.z for p in points)))
    maximum = Vector((max(p.x for p in points), max(p.y for p in points), max(p.z for p in points)))
    return minimum, maximum


def get_or_create_camera():
    camera = bpy.data.objects.get(CAMERA_NAME)
    if camera is not None and camera.type != "CAMERA":
        camera.name = f"{CAMERA_NAME}_old"
        camera = None

    if camera is None:
        data = bpy.data.cameras.new(f"{CAMERA_NAME}_Data")
        camera = bpy.data.objects.new(CAMERA_NAME, data)
        bpy.context.scene.collection.objects.link(camera)
    return camera


def point_camera_at(camera, target: Vector) -> None:
    direction = target - camera.location
    camera.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()


def main() -> None:
    scene = bpy.context.scene
    minimum, maximum = robot_bounds()
    center = (minimum + maximum) * 0.5
    height = max(maximum.z - minimum.z, 1.0)

    camera = get_or_create_camera()
    camera.data.type = "PERSP"
    camera.data.lens = 55
    camera.data.sensor_width = 36
    camera.data.clip_start = 0.05
    camera.data.clip_end = 1000

    # A slightly elevated three-quarter view shows depth without distorting limbs.
    view_direction = Vector((1.0, -1.35, 0.28)).normalized()
    camera.location = center + view_direction * (height * 2.65)
    target = center + Vector((0.0, 0.0, height * 0.04))
    point_camera_at(camera, target)

    scene.camera = camera
    scene.render.resolution_x = 1280
    scene.render.resolution_y = 720
    scene.render.resolution_percentage = 100
    scene.render.fps = 24

    # Select it so its camera-data settings become visible in Properties.
    for obj in bpy.context.view_layer.objects:
        obj.select_set(False)
    camera.select_set(True)
    bpy.context.view_layer.objects.active = camera
    bpy.context.view_layer.update()

    print(
        f"Demo camera ready: {camera.name}, lens={camera.data.lens:.0f}mm, "
        "resolution=1280x720, fps=24"
    )


if __name__ == "__main__":
    main()
