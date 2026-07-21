#!/usr/bin/env bash
set -euo pipefail

project_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$project_root"

blender_bin="${BLENDER_BIN:-$HOME/.local/bin/blender}"
if [[ ! -x "$blender_bin" ]]; then
    blender_bin="$(command -v blender || true)"
fi
if [[ -z "$blender_bin" || ! -x "$blender_bin" ]]; then
    printf '找不到 Blender，请设置 BLENDER_BIN。\n' >&2
    exit 1
fi

exec env ROBOT_CONFIG=configs/labubu_10cm.json \
    "$blender_bin" blender/labubu_10cm_scene.blend \
    --python blender/start_blender_ui.py
