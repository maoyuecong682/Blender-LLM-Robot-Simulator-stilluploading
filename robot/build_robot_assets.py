#!/usr/bin/env python3
"""Unified robot asset builder — one URDF → verified JSON + .blend pair.

Generates ``robot_description.json`` and ``initial_import.blend`` from a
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
import subprocess
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "robot"))

from urdf_parser import parse_urdf
from build_metadata import build_metadata
from generate_robot_description import build_description, validate

DEFAULT_URDF = PROJECT_ROOT / "urdf/unitree_g1/g1_29dof_mode_11.urdf"
DEFAULT_JSON = PROJECT_ROOT / "robot/robot_description.json"
DEFAULT_BLEND = PROJECT_ROOT / "blender/initial_import.blend"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("urdf", nargs="?", type=Path, default=DEFAULT_URDF)
    parser.add_argument("--output-json", type=Path, default=DEFAULT_JSON)
    parser.add_argument("--output-blend", type=Path, default=DEFAULT_BLEND)
    parser.add_argument(
        "--display-name", type=str, default=None,
        help="Human-readable robot name (default: URDF <robot name>)",
    )
    args = parser.parse_args()


##统一入口
    urdf_path = args.urdf.resolve()
    json_path = args.output_json.resolve()
    blend_path = args.output_blend.resolve()

    if not urdf_path.exists():
        raise SystemExit(f"URDF not found: {urdf_path}")

    # -- 1. peek at robot name ------------------------------------------------
    robot_name = parse_urdf(urdf_path)["name"]
    print(f"Robot:  {robot_name}")
    print(f"URDF:   {urdf_path}")

    # -- 2. generate robot_description.json -----------------------------------
    print("[1/3] Generating robot description …")
    meta = build_metadata(robot_name, urdf_path, PROJECT_ROOT) ##根据urdf生成meta
    ##生成并且校验robot_description.json数据
    description = build_description(
        urdf_path, display_name=args.display_name, build_meta=meta,
    )
    validate(description)

    ##description写入json文件
    rendered = json.dumps(description, ensure_ascii=False, indent=2) + "\n"
    json_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.write_text(rendered, encoding="utf-8")
    print(f"      Wrote {json_path}  ({description['joint_count']} joints)")
    print(f"      URDF sha256: {meta['urdf_sha256'][:16]}…")

    # -- 3. generate .blend + cross-validate ----------------------------------
    print("[2/3] Importing into Blender + cross-validating …")
    import_script = PROJECT_ROOT / "blender" / "import_unitree_g1.py"##启动blender,执行blender的导入脚本
    result = subprocess.run(
        [
            "blender", "--background",
            "--python", str(import_script),
            "--",
            "--urdf", str(urdf_path),
            "--output", str(blend_path),
            "--validate-json", str(json_path),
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
        print(f"\nBlender exited with code {result.returncode}")
        raise SystemExit("Build FAILED — cross-validation did not pass.")

    # -- done -----------------------------------------------------------------
    print(f"[3/3] Build complete ✅")
    print(f"      JSON:  {json_path}")
    print(f"      Blend: {blend_path}")
    print(f"      Both files embed matching _build.urdf_sha256.")


if __name__ == "__main__":
    main()
