#!/usr/bin/env python3
"""Unified robot asset builder — one URDF → verified JSON + .blend pair.

Generates the configured Robot Description and Blender scene from a
single URDF, embeds matching build metadata in both, and runs cross-validation
inside Blender to guarantee the two files are consistent.
真正的json和blend生成文件，且附带有一致性检验。

Usage::

    python3 robot/build_robot_assets.py
    python3 robot/build_robot_assets.py path/to/robot.urdf
    python3 robot/build_robot_assets.py path/to/robot.urdf \\
        --output-json robot/my_desc.json \\
        --output-blend blender/my_robot.blend \\
        --display-name "My Robot"
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import uuid
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "robot"))

from urdf_parser import parse_urdf
from build_metadata import build_metadata
from generate_robot_description import build_description, validate
from project_config import load_robot_config, project_path

DEFAULT_URDF = project_path("urdf")
DEFAULT_JSON = project_path("description")
DEFAULT_BLEND = project_path("scene")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("urdf", nargs="?", type=Path, default=DEFAULT_URDF)
    parser.add_argument("--output-json", type=Path, default=DEFAULT_JSON)
    parser.add_argument("--output-blend", type=Path, default=DEFAULT_BLEND)
    parser.add_argument("--display-name", type=str, default=None,
                        help="Human-readable robot name")
    args = parser.parse_args()


##统一入口
    urdf_path = args.urdf.resolve()
    json_path = args.output_json.resolve()
    blend_path = args.output_blend.resolve()

    if not urdf_path.exists():
        raise SystemExit(f"URDF not found: {urdf_path}")
    display_name = args.display_name
    if display_name is None and urdf_path == DEFAULT_URDF.resolve():
        configured_name = load_robot_config().get("display_name")
        display_name = configured_name if isinstance(configured_name, str) else None

    # -- 1. peek at robot name ------------------------------------------------
    robot_name = parse_urdf(urdf_path)["name"]
    print(f"Robot:  {robot_name}")
    print(f"URDF:   {urdf_path}")

    # -- 2. generate robot_description.json -----------------------------------
    print("[1/3] Generating robot description …")
    meta = build_metadata(robot_name, urdf_path, PROJECT_ROOT) ##根据urdf生成meta
    ##生成并且校验robot_description.json数据
    description = build_description(
        urdf_path, display_name=display_name, build_meta=meta,
    )
    validate(description)

    # Build beside the final outputs. Nothing replaces the last known-good
    # pair until Blender import and cross-validation both succeed.
    rendered = json.dumps(description, ensure_ascii=False, indent=2) + "\n"
    json_path.parent.mkdir(parents=True, exist_ok=True)
    blend_path.parent.mkdir(parents=True, exist_ok=True)
    token = uuid.uuid4().hex
    temp_json = json_path.with_name(f".{json_path.stem}.{token}.tmp.json")
    temp_blend = blend_path.with_name(f".{blend_path.stem}.{token}.tmp.blend")
    temp_json.write_text(rendered, encoding="utf-8")
    print(f"      Prepared {description['joint_count']} joints")
    print(f"      URDF sha256: {meta['urdf_sha256'][:16]}…")

    # -- 3. generate .blend + cross-validate ----------------------------------
    print("[2/3] Importing into Blender + cross-validating …")
    import_script = PROJECT_ROOT / "blender" / "import_robot_urdf.py"
    blender_bin = os.environ.get("BLENDER_BIN") or shutil.which("blender") or "blender"
    result = subprocess.run(
        [
            blender_bin, "--background", "--python-exit-code", "1",
            "--python", str(import_script),
            "--",
            "--urdf", str(urdf_path),
            "--output", str(temp_blend),
            "--validate-json", str(temp_json),
        ],
        capture_output=True,
        text=True,
        cwd=str(PROJECT_ROOT),
        timeout=300,
    )

    # Print key lines from Blender output
    for line in result.stdout.splitlines():
        if any(kw in line for kw in ("Saved", "Cross-validation", "FAILED", "Error")):
            print(f"      {line.strip()}")
    if result.returncode != 0:
        # Print last few stderr lines on failure，blender导入时失败
        for line in result.stderr.strip().splitlines()[-8:]:
            print(f"      [blender] {line.strip()}")
        temp_json.unlink(missing_ok=True)
        temp_blend.unlink(missing_ok=True)
        print(f"\nBlender exited with code {result.returncode}")
        raise SystemExit("Build FAILED — cross-validation did not pass.")

    try:
        os.replace(temp_json, json_path)
        os.replace(temp_blend, blend_path)
    finally:
        temp_json.unlink(missing_ok=True)
        temp_blend.unlink(missing_ok=True)

    # -- done -----------------------------------------------------------------
    print(f"[3/3] Build complete ✅")
    print(f"      JSON:  {json_path}")
    print(f"      Blend: {blend_path}")
    print(f"      Both files embed matching _build.urdf_sha256.")


if __name__ == "__main__":
    main()
