# Blender LLM Robot Simulator

一个基于 Blender 的 LLM 驱动机器人行为仿真平台。当前使用 Unitree G1 作为测试身体，未来通过 `robot/robot_description.json` 替换为 38 cm Labubu。

## 当前进度

- Day 1：最小项目骨架和 Blender Python 测试脚本
- Day 2：G1 URDF、mesh 和 Blender 自动导入脚本
- Day 3：由 URDF 直接生成统一 Robot Description 接口

详细操作见 [docs/day2.md](docs/day2.md) 和 [docs/day3.md](docs/day3.md)。

## 目录

```text
robot/      机器人结构描述与 URDF 解析
urdf/       官方 Unitree G1 模型资源
blender/    Blender 导入脚本和场景文件
controller/ 关节控制（Day 4）
llm/        LLM 行为规划（Day 6）
behavior/   行为层（Day 7）
audio/      声音模块（Day 8）
expression/ 表情接口（Day 8）
ui/         参数调试界面（Day 5）
configs/    配置
docs/       开发记录
demo/       演示资源
```

`robot/robot_description.json` 是上层模块唯一的机器人身体接口。它由 URDF 自动生成，
未来替换 38 cm Labubu 时保持同一接口结构。
