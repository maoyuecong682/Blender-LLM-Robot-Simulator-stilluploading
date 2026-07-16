#!/usr/bin/env bash
set -euo pipefail

project_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
blender_bin="${BLENDER_BIN:-$HOME/.local/opt/blender-4.5.11/blender}"
blend_file="$project_root/blender/initial_import.blend"

if [[ ! -x "$blender_bin" ]]; then
    printf '找不到 Blender：%s\n' "$blender_bin" >&2
    exit 1
fi

if [[ ! -f "$blend_file" ]]; then
    printf '找不到 G1 场景：%s\n' "$blend_file" >&2
    exit 1
fi

exec "$blender_bin" "$blend_file"
