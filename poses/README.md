# Manual Pose 文件

`poses/` 保存控制面板制作的姿态。Robot Description 是只读的机械结构和零位来源；Pose 文件只保存相对于该零位的绝对关节目标。

每种机器人使用自己的 `robot.id` 目录，防止不同关节结构的姿态混用：

```text
poses/<robot-id>/<pose-name>.json
```

格式示例：

```json
{
  "format_version": 1,
  "robot_id": "example_robot",
  "name": "ready",
  "units": {"angle": "radian"},
  "joints": {
    "joint_a": 0.4,
    "joint_b": -0.2
  }
}
```

保存文件必须包含当前 Robot Description 的全部可控关节。加载时会校验 `robot_id`、单位和完整关节集合。跨机器人动作应由行为层依据 `part`、`side` 和 `role` 做语义映射，而不是复用某个机器人的关节名。

Pose 名称必须是非空字符串。保存采用同目录临时文件和原子替换；写入失败时保留已有文件以及当前未保存状态。
