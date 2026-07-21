#!/usr/bin/env bash
set -euo pipefail

project_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$project_root"
blend_file="$(python3 -c 'from robot.project_config import project_path; print(project_path("scene"))')"
quick=false
if [[ "${1:-}" == "--quick" ]]; then
    quick=true
    shift
fi
output_file="${1:-$project_root/demo/output/robot_control_demo.mp4}"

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
    printf '找不到机器人场景：%s\n' "$blend_file" >&2
    exit 1
fi

printf '1/3 Python 单元测试\n'
python3 -m unittest discover -s tests/unit -t . -p 'test_*.py'

printf '2/3 Blender 零位后台测试\n'
"$blender_bin" --background --python-exit-code 1 "$blend_file" \
    --python tests/integration/blender/test_zero_position.py

printf '3/3 生成机器人演示录像\n'
render_arguments=("$output_file")
if [[ "$quick" == true ]]; then
    render_arguments=(--quick "$output_file")
fi
"$blender_bin" --background --python-exit-code 1 "$blend_file" \
    --python blender/render_robot_demo.py -- "${render_arguments[@]}"

printf '完成：%s\n' "$output_file"
