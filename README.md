# Blender LLM Robot Simulator

一个基于 Blender 的 LLM 驱动机器人行为仿真平台。当前使用 Unitree G1 作为测试身体，未来通过 `robot/robot_description.json`/urdf 替换为 38 cm Labubu。

## 当前进度

- Day 1：最小项目骨架和 Blender Python 测试脚本,建立git仓库
- Day 2：G1 URDF、mesh 和 Blender 自动导入脚本
- Day 3：由 URDF 直接生成统一 Robot Description 接口
- Day 4：绝对关节控制、URDF 零位恢复和自动化测试
- Eye Clip Manager v0.1：双独立眼屏、`normal_idle` 静态状态、`blink_once` PNG 序列与 UI 触发

## 目录

```text
robot/      机器人结构描述与 URDF 解析
urdf/       官方 Unitree G1 模型资源
blender/    Blender 导入脚本和场景文件
controller/ 关节控制（Day 4）
poses/      手动调参姿态文件（Day 5）
llm/        LLM 行为规划（Day 6）
behavior/   行为层（Day 7）
audio/      声音模块（Day 8）
expression/ 表情接口（Day 8）
ui/         参数调试界面（Day 5）
configs/    配置
docs/       开发记录
demo/       演示资源
```

`robot/robot_description.json` 是上层模块唯一的机器人身体接口。它由 URDF 自动生成，借助了descrption GENERATING的代码。
未来替换 38 cm Labubu 时保持同一接口结构。

## Day 4：关节控制器

Day 4 已实现基于 `robot/robot_description.json` 的 Blender 关节控制链路：

```text
关节命令（绝对弧度值）
        ↓
JointController：名称、类型和上下限校验
        ↓
BlenderInterface：零位矩阵 × 局部轴旋转
        ↓
Blender link Empty 及其子节点
```

公开接口包括：

- `set_joint_value()`：设置单个关节。
- `set_joint_values()`：校验全部输入后原子性设置多个关节。
- `apply_command()`：接受 `{"joints": {"joint_name": radians}}` 格式的命令。
- `get_joint_value()`：读取当前控制器记录的目标值。
- `reset_joint()` 和 `reset_all_joints()`：恢复 Description 中的默认姿态。
- 默认拒绝越界值；传入 `clamp=True` 时截断到关节上下限。

### 零位机制

Robot Description 格式版本为 `2`。每个可动关节都保存由 URDF 生成的：

```json
"origin": {
  "xyz": [0.0, 0.0, 0.0],
  "rpy": [0.0, 0.0, 0.0]
}
```

Blender 接口始终通过该 `origin` 重建零位矩阵，再应用绝对目标角度：

```text
local_matrix = origin_matrix × axis_rotation(target)
```

因此重复发送同一角度不会累积旋转；机器人已经处于其他姿态时重新创建控制器，也不会把当前姿态误认为零位。该机制不依赖 `.blend` 文件中临时保存的控制器缓存。

### 测试

Controller 单元测试不启动 Blender，用于检查单关节、多关节、非法输入、范围限制、原子性、clamp、reset，以及 Manual Pose 的编辑、保存、加载和机器人兼容性：

```bash
python3 -m unittest discover -s tests -p 'test_*.py' -v
```

Blender 后台测试加载真实场景，检查 Description 零位矩阵、控制器重建后的绝对角度，以及 reset 后恢复 URDF 零位：

```bash
blender --background blender/initial_import.blend \
  --python tests/blender_zero_position_test.py
```

当前验收结果：Controller 与 Manual Pose 的 17 项单元测试全部通过，Blender 后台零位回归测试通过并以退出码 `0` 正常结束。

### 一键演示流水线

以下命令依次运行 Controller 单元测试、Blender 零位后台测试，并在全部通过后生成演示录像：

```bash
./demo/render_day4_demo.sh
```

默认输出为 `demo/output/day4_joint_control.mp4`（1280×720、24 FPS、H.264）。也可以指定其他输出位置：

```bash
./demo/render_day4_demo.sh /tmp/day4_demo.mp4
```

脚本和输出目录结构保留在仓库中；生成的 MP4 属于本地构建产物，不提交到 Git。可通过 `BLENDER_BIN=/path/to/blender` 指定 Blender 可执行文件。

如果只需要快速验证测试、Blender 场景和视频编码整条链路，可以渲染 3 帧、3 秒的 640×360 冒烟录像：

```bash
./demo/render_day4_demo.sh --quick demo/output/day4_joint_control_smoke.mp4
```

## Day 5：手动调参 UI Demo

运行以下命令打开已经注册 `Robot Control` 面板的 G1 场景：

```bash
./demo/open_day5_ui.sh
```

进入 3D Viewport 后按 `N` 打开右侧栏，选择 `Robot` 标签。面板支持按身体区域和左右侧筛选关节、以弧度拖动 Target 滑块实时调姿，以及 Apply、Reset Joint、Reset Pose 和 Reset All。所有目标仍通过 `ManualPoseController → JointController` 执行，Robot Description 保持只读。
