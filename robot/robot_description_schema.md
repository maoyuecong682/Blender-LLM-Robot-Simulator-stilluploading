# Robot Description 接口

`robot_description.json` 是控制器、UI、LLM 和行为层唯一读取的机器人身体接口。它由
`build_robot_assets.py` 统一生成；不要手工复制 URDF 中的机械参数。

## 数据来源与边界

```text
URDF + meshes                 权威机械资源
       ↓ build_robot_assets.py
       ├── robot_description.json    上层控制接口
       └── initial_import.blend      视觉缓存（交叉校验通过才认定为可用）
       ↓
Controller / UI / LLM / Behavior
```

底层导入和生成工具可以读取 URDF。上层模块不得解析 URDF，也不得写死 Unitree 关节名。
未来替换 38 cm Labubu 时，直接传入新 URDF 路径即可生成符合本接口的新 description 和 Blender 场景。

## 统一构建

```bash
# 使用默认 URDF（Unitree G1）
python3 robot/build_robot_assets.py

# 指定 URDF
python3 robot/build_robot_assets.py path/to/robot.urdf

# 完整参数
python3 robot/build_robot_assets.py path/to/robot.urdf \
    --output-json robot/my_desc.json \
    --output-blend blender/my_robot.blend \
    --display-name "My Robot"
```

构建过程中自动完成：
1. 生成 `robot_description.json`，嵌入 `_build` 元数据
2. 生成 `.blend` 场景缓存，嵌入相同的 `_build` 元数据
3. 交叉校验：`blender_object` 名是否存在、关节数是否匹配、父子关系是否一致、URDF 哈希是否一致
4. 只有全部检查通过，产物才被认定为可用

也支持单独生成/校验 JSON（调试用）：

```bash
python3 robot/generate_robot_description.py
python3 robot/generate_robot_description.py --check
```

## 顶层字段

| 字段 | 类型 | 说明 |
|---|---|---|
| `_build` | object | 构建元数据（见下方） |
| `format_version` | integer | 本接口结构版本，当前为 `2` |
| `robot` | object | 机器人身份、来源和根 link |
| `units` | object | 所有数值采用的单位 |
| `joint_count` | integer | `joints` 中可控关节数量 |
| `joints` | object | 以真实关节名为键的可控关节表 |

## `_build` 字段

每次构建时写入，JSON 和 .blend 各存一份。构建完成后交叉校验确保两边的 `urdf_sha256` 一致。

| 字段 | 类型 | 说明 |
|---|---|---|
| `robot_id` | string | URDF `<robot name="...">` |
| `urdf_path` | string | 源 URDF 在项目中的相对路径 |
| `urdf_sha256` | string | 源 URDF 的 SHA-256 哈希（交叉校验的关键字段） |
| `generator_version` | integer | 生成器版本，当前为 `1` |
| `generated_at` | string | ISO-8601 UTC 时间戳 |

## Joint 字段

| 字段 | 类型 | 说明 |
|---|---|---|
| `type` | string | 当前为 `revolute` |
| `blender_object` | string | 承载此关节变换的 Blender link 对象名（= URDF child link） |
| `parent` | string | 此关节的父 link 名（= URDF parent link） |
| `part` | string | `leg`、`arm`、`waist` 或 `body` |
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
  "_build": {
    "robot_id": "g1_29dof_mode_11",
    "urdf_path": "urdf/unitree_g1/g1_29dof_mode_11.urdf",
    "urdf_sha256": "05c15b116ba7abee…",
    "generator_version": 1,
    "generated_at": "2026-07-17T04:00:08.633207+00:00"
  },
  "format_version": 2,
  "robot": {
    "id": "g1_29dof_mode_11",
    "display_name": "g1_29dof_mode_11",
    "source": {
      "type": "urdf",
      "path": "urdf/unitree_g1/g1_29dof_mode_11.urdf"
    },
    "root_link": "pelvis"
  },
  "joint_count": 29,
  "joints": {
    "left_shoulder_pitch_joint": {
      "type": "revolute",
      "blender_object": "left_shoulder_pitch_link",
      "parent": "torso_link",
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
}
```
