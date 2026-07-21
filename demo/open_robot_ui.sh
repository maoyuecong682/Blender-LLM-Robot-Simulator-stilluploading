#!/usr/bin/env bash
# Open the active robot scene with the control panel registered.
set -euo pipefail

project_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$project_root"
blend_file="$(python3 -c 'from robot.project_config import project_path; print(project_path("scene"))')"

if [[ -n "${BLENDER_BIN:-}" ]]; then
    blender_bin="$BLENDER_BIN"
elif command -v blender >/dev/null 2>&1; then
    blender_bin="$(command -v blender)"
elif [[ -x "$HOME/.local/bin/blender" ]]; then
    blender_bin="$HOME/.local/bin/blender"
else
    blender_bin="$HOME/.local/opt/blender-4.5.11/blender"
fi

if [[ ! -x "$blender_bin" ]]; then
    printf '找不到 Blender：%s\n' "$blender_bin" >&2
    exit 1
fi

exec "$blender_bin" "$blend_file" --python blender/start_blender_ui.py
