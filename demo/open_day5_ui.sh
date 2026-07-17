#!/usr/bin/env bash
set -euo pipefail

project_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
blend_file="$project_root/blender/initial_import.blend"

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

cd "$project_root"
exec "$blender_bin" "$blend_file" --python blender/start_day5_ui.py
