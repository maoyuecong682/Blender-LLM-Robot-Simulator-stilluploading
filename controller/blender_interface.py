"""Blender backend for absolute URDF-style joint rotation commands."""

from __future__ import annotations

from typing import Mapping

try:
    import bpy
    from mathutils import Matrix, Vector
except ImportError as error:  # Give a useful error when launched with system Python.
    raise RuntimeError("blender_interface.py must run inside Blender Python") from error


class BlenderJointError(RuntimeError):
    """Raised when the Blender scene does not match robot_description.json."""


class BlenderInterface:
    """Apply absolute joint values while preserving each link's URDF rest transform."""

    def __init__(self) -> None:
        self._rest_matrices: dict[str, Matrix] = {}

    def _object_and_rest_matrix(self, object_name: str):
        obj = bpy.data.objects.get(object_name)
        if obj is None:
            raise BlenderJointError(f"Blender object not found: {object_name}")
        if object_name not in self._rest_matrices:
            self._rest_matrices[object_name] = obj.matrix_local.copy()
        return obj, self._rest_matrices[object_name]

    @staticmethod
    def _rotation(value: float, axis) -> Matrix:
        vector = Vector(axis)
        if vector.length == 0:
            raise BlenderJointError(f"Joint axis cannot be zero: {list(axis)}")
        return Matrix.Rotation(value, 4, vector.normalized())

    def set_joint_values(
        self,
        values: Mapping[str, float],
        joints: Mapping[str, dict],
    ) -> None:
        prepared = []
        for joint_name, value in values.items():
            spec = joints[joint_name]
            object_name = spec["blender_object"]
            obj, rest_matrix = self._object_and_rest_matrix(object_name)
            matrix = rest_matrix @ self._rotation(value, spec["axis"])
            prepared.append((obj, matrix, joint_name, value))

        # Object lookup and matrix construction finish before scene mutation.
        for obj, matrix, joint_name, value in prepared:
            obj.matrix_local = matrix
            obj["joint_target"] = value
            obj["joint_target_name"] = joint_name

        bpy.context.view_layer.update()

