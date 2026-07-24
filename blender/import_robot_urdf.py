"""Import a URDF into a Blender scene — no URDF add-on required.

Run standalone using ``configs/robot.json``:
    blender --background --python blender/import_robot_urdf.py

With explicit paths and cross-validation:
    blender --background --python blender/import_robot_urdf.py -- \\
        --urdf path/to/robot.urdf --output path/to/out.blend \\
        --validate-json path/to/robot_description.json
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import bpy
from mathutils import Euler, Matrix, Vector

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "robot"))

from urdf_parser import parse_urdf
from build_metadata import build_metadata, metadata_to_blender_props
from project_config import project_path
from joint_classifier import SCALAR_CONTROL_JOINT_TYPES


# ---------------------------------------------------------------------------
# helpers 导入visual mesh 不算重点
# ---------------------------------------------------------------------------


def transform(origin):
    xyz = origin["xyz"]
    rpy = origin["rpy"]
    return Matrix.Translation(Vector(xyz)) @ Euler(rpy, "XYZ").to_matrix().to_4x4()


def import_stl(path: Path):
    before = set(bpy.data.objects)
    if hasattr(bpy.ops.wm, "stl_import"):
        bpy.ops.wm.stl_import(filepath=str(path))
    else:
        bpy.ops.import_mesh.stl(filepath=str(path))
    imported = list(set(bpy.data.objects) - before)
    if not imported:
        raise RuntimeError(f"Blender did not create an object for {path}")
    return imported[0]


def clear_scene():
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)


# ---------------------------------------------------------------------------
# cross-validation 交叉验证json和.blend是否匹配
# ---------------------------------------------------------------------------


def validate_against_json(json_path: str, urdf_sha256: str) -> int:
    """Cross-validate the Blender scene against *json_path*.

    Returns the number of errors (0 = success).
    """
    errors: list[str] = []
    with open(json_path, encoding="utf-8") as fh:
        desc = json.load(fh)

    json_build = desc.get("_build", {})
    json_joints = desc.get("joints", {})
    json_count = desc.get("active_joint_count", 0)
    active_joint_names = set(desc.get("active_joint_list", ()))

    # --- _build.urdf_sha256 must match ---
    if json_build.get("urdf_sha256") != urdf_sha256:
        errors.append(
            f"URDF hash mismatch: JSON={json_build.get('urdf_sha256', '?')[:16]}... "
            f"scene={urdf_sha256[:16]}..."
        )

    # --- every blender_object must exist, parent and joint name must match ---
    for joint_name, joint in json_joints.items():
        obj_name = joint.get("blender_object")
        if not obj_name:
            errors.append(f"Joint {joint_name}: missing blender_object field")
            continue
        obj = bpy.data.objects.get(obj_name)
        if obj is None:
            errors.append(
                f"Blender object not found: {obj_name}  (joint: {joint_name})"
            )
            continue

        expected_parent = joint.get("parent")
        if expected_parent:
            if obj.parent is None:
                errors.append(
                    f"Object {obj_name} has no parent, expected {expected_parent}"
                )
            elif obj.parent.name != expected_parent:
                errors.append(
                    f"Parent mismatch for {obj_name}: "
                    f"scene={obj.parent.name}  json={expected_parent}"
                )

        stored = obj.get("urdf_joint_name")
        if stored != joint_name:
            errors.append(
                f"Joint name mismatch on {obj_name}: "
                f"stored={stored!r}  expected={joint_name!r}"
            )

    # --- controllable scalar joint count ---
    scene_controllable = sum(
        1 for obj in bpy.data.objects
        if obj.get("urdf_joint_name") in active_joint_names
    )
    if json_count != scene_controllable:
        errors.append(
            f"Active joint count mismatch: JSON={json_count}  scene={scene_controllable}"
        )

    if errors:
        print("\nCROSS-VALIDATION FAILED:")
        for e in errors:
            print(f"  - {e}")
    else:
        print(f"Cross-validation passed: {json_count} active joints, all objects verified")

    return len(errors)


# ---------------------------------------------------------------------------
# main blender的场景生成，empty层级数
# ---------------------------------------------------------------------------


def main():
    # Blender passes everything after "--" to sys.argv.
    # Extract only our own args so argparse doesn't see Blender's flags.
    if "--" in sys.argv:
        argv = sys.argv[sys.argv.index("--") + 1:]
    else:
        argv = []

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--urdf", type=Path,
        default=project_path("urdf"),
    )
    parser.add_argument(
        "--output", type=Path,
        default=project_path("scene"),
    )
    parser.add_argument(
        "--validate-json", type=Path, default=None,
        help="Path to robot_description.json for cross-validation",
    )
    args = parser.parse_args(argv)

    urdf_path = args.urdf.resolve()
    output_path = args.output.resolve()

    if not urdf_path.exists():
        raise FileNotFoundError(f"Missing URDF: {urdf_path}")

    # -- parse URDF ----------------------------------------------------------
    robot = parse_urdf(urdf_path)
    robot_name = robot["name"]

    # -- build metadata (same keys as JSON _build) ---------------------------
    meta = build_metadata(robot_name, urdf_path, PROJECT_ROOT)
    urdf_sha256 = meta["urdf_sha256"]

    # -- clear scene + create collection -------------------------------------
    clear_scene()
    collection = bpy.data.collections.new(robot_name)
    bpy.context.scene.collection.children.link(collection)

    # -- create link empties -------------------------------------------------
    links: dict[str, object] = {}
    for link in robot["links"]:
        name = link["name"]
        empty = bpy.data.objects.new(name, None)
        empty.empty_display_type = "PLAIN_AXES"
        empty.empty_display_size = 0.04
        empty["urdf_kind"] = "link"
        collection.objects.link(empty)
        links[name] = empty

        for index, visual in enumerate(link["visuals"]):
            mesh_path = (urdf_path.parent / visual["mesh"]).resolve()
            obj = import_stl(mesh_path)
            for owner in list(obj.users_collection):
                owner.objects.unlink(obj)
            collection.objects.link(obj)
            obj.name = f"{name}_visual_{index}"
            obj.parent = empty
            obj.matrix_parent_inverse = Matrix.Identity(4)
            obj.matrix_local = transform(visual["origin"])
            obj.scale = visual["scale"]
            obj["source_mesh"] = visual["mesh"]

    # -- build parent-child hierarchy from joints ----------------------------
    child_names: set[str] = set()
    for joint in robot["joints"]:
        parent_name = joint["parent"]
        child_name = joint["child"]
        child_names.add(child_name)
        child = links[child_name]
        child.parent = links[parent_name]
        child.matrix_parent_inverse = Matrix.Identity(4)
        child.matrix_local = transform(joint["origin"])
        child["urdf_joint_name"] = joint["name"]
        child["urdf_joint_type"] = joint["type"]
        child["urdf_axis"] = joint["axis"]
        if joint["limits"] is not None:
            for key, value in joint["limits"].items():
                child[f"urdf_limit_{key}"] = value

    # -- mark root links -----------------------------------------------------
    roots = [obj for name, obj in links.items() if name not in child_names]
    for root in roots:
        root["robot_name"] = robot_name

    # -- write _build metadata to Blender scene ------------------------------
    for key, value in metadata_to_blender_props(meta).items():
        bpy.context.scene[key] = value
    bpy.context.scene["source_urdf"] = str(urdf_path.relative_to(PROJECT_ROOT))
    bpy.context.scene["import_note"] = "Generated by blender/import_robot_urdf.py"

    # -- cross-validation (optional) -----------------------------------------
    if args.validate_json:
        json_path = args.validate_json.resolve()
        if not json_path.exists():
            raise FileNotFoundError(f"Validation JSON not found: {json_path}")
        error_count = validate_against_json(str(json_path), urdf_sha256)
        if error_count > 0:
            raise SystemExit(
                f"Cross-validation failed with {error_count} error(s)"
            )

    # -- save .blend ---------------------------------------------------------
    output_path.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(output_path))
    print(
        f"Saved {output_path}  ({len(links)} links, "
        f"{sum(1 for joint in robot['joints'] if joint['type'] in SCALAR_CONTROL_JOINT_TYPES and joint['mimic'] is None)} active joints)"
    )


if __name__ == "__main__":
    main()
