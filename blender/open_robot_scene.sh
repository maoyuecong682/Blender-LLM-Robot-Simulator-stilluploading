#!/usr/bin/env bash
# Open the active robot scene configured by this repository.
set -euo pipefail

project_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
blender_bin="${BLENDER_BIN:-$HOME/.local/opt/blender-4.5.11/blender}"
cd "$project_root"
blend_file="$(python3 -c 'from robot.project_config import project_path; print(project_path("scene"))')"

if [[ ! -x "$blender_bin" ]]; then
    printf '找不到 Blender：%s\n' "$blender_bin" >&2
    exit 1
fi

if [[ ! -f "$blend_file" ]]; then
    printf '找不到机器人场景：%s\n' "$blend_file" >&2
    exit 1
fi

exec "$blender_bin" "$blend_file"
