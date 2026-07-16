# Manual Pose 文件

`poses/` 保存用户在 Day 5 手动调参界面中制作的姿态。Robot Description 是只读的机械结构和零位来源；Pose 文件只保存相对于该零位的绝对关节目标。

```text
Robot Description origin × axis_rotation(pose target)
```

每个机器人使用独立目录，避免把不同关节结构的姿态混用：

```text
poses/
├── unitree_g1/
└── labubu/
```

## 格式

```json
{
  "format_version": 1,
  "robot_id": "g1_29dof_mode_11",
  "name": "arms_up",
  "units": {
    "angle": "radian"
  },
  "joints": {
    "left_shoulder_pitch_joint": 0.8
  }
}
```

实际保存文件必须包含当前 Robot Description 的全部可控关节，以便姿态能够确定性恢复。加载时会校验 `robot_id`、单位和完整关节集合；不同机器人之间默认不直接复用 Pose。跨机器人动作应由后续行为层通过 `part`、`side` 和 `role` 进行语义映射。
