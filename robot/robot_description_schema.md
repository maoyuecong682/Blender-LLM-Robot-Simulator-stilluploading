# Robot Description 接口

`robot_description.json` 是控制器、UI、LLM 和行为层唯一读取的机器人身体接口。它由
`generate_robot_description.py` 从 URDF 生成；不要手工复制 URDF 中的机械参数。

## 数据来源与边界

```text
URDF + meshes                 权威机械资源
       ↓ generate_robot_description.py
robot_description.json        上层控制接口
       ↓
Controller / UI / LLM / Behavior
```

底层导入和生成工具可以读取 URDF。上层模块不得解析 URDF，也不得写死 Unitree 关节名。
未来替换 38 cm Labubu 时，生成符合本接口的新 description，并准备名称与其中
`blender_object` 一致的 Blender 场景对象。

## 顶层字段

| 字段 | 类型 | 说明 |
|---|---|---|
| `format_version` | integer | 本接口结构版本，当前为 `2` |
| `robot` | object | 机器人身份、来源和根 link |
| `units` | object | 所有数值采用的单位 |
| `replacement` | object | 身体替换边界说明 |
| `joint_count` | integer | `joints` 中可控关节数量 |
| `joints` | object | 以真实关节名为键的可控关节表 |

## Joint 字段

| 字段 | 类型 | 说明 |
|---|---|---|
| `type` | string | 当前为 `revolute` |
| `blender_object` | string | 承载此关节变换的 Blender link 对象 |
| `part` | string | `leg`、`arm` 或 `waist` |
| `side` | string | `left`、`right` 或 `center` |
| `role` | string | 与具体机器人名称解耦的关节功能，如 `shoulder_pitch` |
| `axis` | number[3] | URDF 关节坐标系中的旋转轴 |
| `origin.xyz` | number[3] | 相对父 link 的关节零位平移，单位 meter |
| `origin.rpy` | number[3] | 相对父 link 的关节零位欧拉角，按 URDF fixed-axis roll、pitch、yaw 解释，单位 radian |
| `default` | number | 默认关节位置，必须位于上下限内 |
| `limits.lower` | number | 最小位置，单位 radian |
| `limits.upper` | number | 最大位置，单位 radian |
| `limits.effort` | number | 最大力矩，单位 newton-meter |
| `limits.velocity` | number | 最大角速度，单位 radian/second |

固定关节不进入 `joints`，因为上层不能向它们发送位置命令。

## 示例

```json
{
  "left_shoulder_pitch_joint": {
    "type": "revolute",
    "blender_object": "left_shoulder_pitch_link",
    "part": "arm",
    "side": "left",
    "role": "shoulder_pitch",
    "axis": [0.0, 1.0, 0.0],
    "origin": {
      "xyz": [0.0039563, 0.10022, 0.24778],
      "rpy": [0.27931, 0.000054949, -0.00019159]
    },
    "default": 0.0,
    "limits": {
      "lower": -3.0892,
      "upper": 2.6704,
      "effort": 25.0,
      "velocity": 37.0
    }
  }
}
```

## 生成与检查

```bash
python3 robot/generate_robot_description.py
python3 robot/generate_robot_description.py --check
```

第一条从 URDF 重新生成文件；第二条不写文件，只验证现有 JSON 是否有效且与 URDF 同步。
