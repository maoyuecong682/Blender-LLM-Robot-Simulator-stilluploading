#!/usr/bin/env bash
set -euo pipefail

project_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
blend_file="$project_root/blender/initial_import.blend"
quick=false
if [[ "${1:-}" == "--quick" ]]; then
    quick=true
    shift
fi
output_file="${1:-$project_root/demo/output/day4_joint_control.mp4}"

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

if [[ ! -f "$blend_file" ]]; then
    printf '找不到 G1 场景：%s\n' "$blend_file" >&2
    exit 1
fi

cd "$project_root"

printf '1/3 Controller 单元测试\n'
python3 -m unittest discover -s tests -p 'test_*.py'

printf '2/3 Blender 零位后台测试\n'
"$blender_bin" --background --python-exit-code 1 "$blend_file" \
    --python tests/blender_zero_position_test.py

printf '3/3 生成 Day 4 演示录像\n'
render_arguments=("$output_file")
if [[ "$quick" == true ]]; then
    render_arguments=(--quick "$output_file")
fi
"$blender_bin" --background --python-exit-code 1 "$blend_file" \
    --python blender/render_day4_demo.py -- "${render_arguments[@]}"

printf '完成：%s\n' "$output_file"
