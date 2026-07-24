# Robot Description 接口

`robot/robot_description.json` 是控制器、UI、行为层和未来规划模块唯一读取的机器人身体接口。它由 URDF 生成，不应手工维护机械参数。

## format_version 3：机械关节与控制自由度

`joints` 保留 URDF 中的每一个 joint，因此机器人 joint 数量不等于可控自由度数量。
每项包含 `joint_name`、`joint_type`、`control_mode`、`axis`、`limit`、
`parent`、`child`；迁移期间继续保留原有 `type` / `limits` 别名。

- `active`：可进入 UI、行为/LLM 输出、动作编译器与 controller。
- `mimic`：禁止直接命令；controller 按
  `multiplier * mimic_source + offset` 计算后发送给 Blender。
- `fixed`：仅保留机械拓扑，不参与运动控制。

mimic 项额外包含 `mimic_source`、`multiplier`、`offset`。顶层
`active_joint_list` 是 UI、action generation、LLM capability、motion
`joint_order` 和 controller 校验的唯一权威列表。`joint_count` 统计全部 URDF
joints，`active_joint_count` 统计可控自由度。

```text
configs/robot.json
        ↓
URDF + meshes
        ↓ robot/build_robot_assets.py
        ├── Robot Description（上层控制接口）
        └── Blender scene（视觉缓存）
        ↓
Controller / UI / Behavior
```

更换机器人时修改 `configs/robot.json`，然后重新构建。只有导入和构建工具允许解析 URDF；上层代码不得依赖特定厂商、机器人名称或关节名称。

## 构建

```bash
# 使用 configs/robot.json
python3 robot/build_robot_assets.py

# 临时覆盖配置中的输入和输出
python3 robot/build_robot_assets.py path/to/robot.urdf \
  --output-json robot/robot_description.json \
  --output-blend blender/robot_scene.blend \
  --display-name "My Robot"

# 只检查 Description 是否与当前 URDF 一致
python3 robot/generate_robot_description.py --check
```

统一构建会生成 JSON 和 `.blend`，并交叉校验 URDF 哈希、关节数量、父子关系和 Blender 对象名。

## 顶层字段

| 字段 | 类型 | 说明 |
|---|---|---|
| `_build` | object | URDF 路径、哈希、生成器版本和生成时间 |
| `format_version` | integer | 接口结构版本 |
| `robot` | object | 机器人 ID、显示名称、来源和根 link |
| `units` | object | 角度、长度、力矩和速度单位 |
| `joint_count` | integer | 可控关节数量 |
| `joints` | object | 以 URDF 关节名为键的可控关节表 |

## Joint 字段

| 字段 | 说明 |
|---|---|
| `type` | URDF 关节类型 |
| `blender_object` | 承载关节变换的 child link 对象 |
| `parent` | 父 link |
| `part` | `head`、`leg`、`arm`、`waist` 或 `body` |
| `side` | `left`、`right` 或 `center` |
| `role` | 与机器人型号无关的语义角色 |
| `axis` | URDF 局部旋转轴 |
| `origin` | 相对父 link 的 URDF 零位变换 |
| `default` | 默认关节位置 |
| `position_limited` | 是否执行 lower/upper 位置限制；continuous 为 `false` |
| `limits` | 位置、速度和力矩限制 |

固定关节保留在 URDF/Blender 层级中，但不进入可控制的 `joints`。

## 最小示例

```json
{
  "format_version": 2,
  "robot": {
    "id": "example_robot",
    "display_name": "Example Robot",
    "source": {"type": "urdf", "path": "urdf/example/robot.urdf"},
    "root_link": "base_link"
  },
  "joint_count": 1,
  "joints": {
    "arm_joint": {
      "type": "revolute",
      "blender_object": "arm_link",
      "parent": "base_link",
      "part": "arm",
      "side": "center",
      "role": "arm",
      "axis": [0.0, 1.0, 0.0],
      "origin": {"xyz": [0.0, 0.0, 0.0], "rpy": [0.0, 0.0, 0.0]},
      "default": 0.0,
      "limits": {"lower": -1.0, "upper": 1.0, "effort": 10.0, "velocity": 2.0}
    }
  }
}
```
