"""Shared build metadata written into both robot_description.json and the Blender scene.

This module uses only the standard library so it can be imported by system Python
(generate_robot_description.py, build_robot_assets.py) and by Blender Python
(import_unitree_g1.py) alike.
"""

from __future__ import annotations

import hashlib
from datetime import datetime, timezone
from pathlib import Path

GENERATOR_VERSION = 1

# ---------------------------------------------------------------------------
# Key names – keep them in one place so the two producers can't drift.
# ---------------------------------------------------------------------------
KEY_ROBOT_ID = "robot_id"
KEY_URDF_PATH = "urdf_path"
KEY_URDF_SHA256 = "urdf_sha256"
KEY_GENERATOR_VERSION = "generator_version"
KEY_GENERATED_AT = "generated_at"

# Blender scene custom-property prefix (flat namespace, no nesting).
BLENDER_PREFIX = "_build_"


def compute_sha256(path: Path) -> str:
    """Return the SHA-256 hex digest of *path*."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build_metadata(
    robot_id: str,
    urdf_path: Path,
    project_root: Path,
) -> dict:
    """Return the ``_build`` dictionary for ``robot_description.json``.

    *robot_id* is typically the URDF ``<robot name="…">`` attribute.
    *urdf_path* must be an absolute path to the source URDF.
    """
    return {
        KEY_ROBOT_ID: robot_id,
        KEY_URDF_PATH: urdf_path.resolve().relative_to(project_root).as_posix(),
        KEY_URDF_SHA256: compute_sha256(urdf_path),
        KEY_GENERATOR_VERSION: GENERATOR_VERSION,
        KEY_GENERATED_AT: datetime.now(timezone.utc).isoformat(),
    }


def metadata_to_blender_props(meta: dict) -> dict[str, object]:
    """Convert a ``_build`` dict to flat Blender custom-property key-value pairs."""
    return {f"{BLENDER_PREFIX}{key}": value for key, value in meta.items()}


def metadata_from_json_build(json_build: dict) -> dict:
    """Validate and return a ``_build`` dict read from a JSON file.

    Raises ValueError if required keys are missing or have wrong types.
    """
    required = {KEY_ROBOT_ID, KEY_URDF_PATH, KEY_URDF_SHA256, KEY_GENERATOR_VERSION, KEY_GENERATED_AT}
    missing = required - set(json_build.keys())
    if missing:
        raise ValueError(f"JSON _build section missing keys: {sorted(missing)}")
    for key in required:
        if not isinstance(json_build[key], (str, int)):
            raise ValueError(f"_build.{key} must be str or int, got {type(json_build[key]).__name__}")
    return dict(json_build)
