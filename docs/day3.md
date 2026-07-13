# Day 3：建立 Robot Description 层

## 目标

将机器人相关事实隔离在一个稳定的上层接口中。URDF 是机械结构的权威来源，
`robot/robot_description.json` 是 Controller、UI、LLM 和 Behavior 使用的唯一身体接口。

```text
Unitree G1 URDF
       ↓ robot/generate_robot_description.py
robot/robot_description.json
       ↓
Controller / UI / LLM / Behavior
```

项目不保存 `raw_unitree_description.json`。需要的 URDF 结构在生成过程中解析到内存，
避免重复文件与原始 URDF 失去同步。

## 生成与验证

```bash
python3 robot/generate_robot_description.py
python3 robot/generate_robot_description.py --check
```

生成器写入 G1 的全部 29 个可动关节，并为每个关节补充身体区域、左右侧、功能角色和
Blender 对象映射。固定关节不会成为上层控制目标。

完整字段说明见 `robot/robot_description_schema.md`。

## 身体替换边界

未来替换为 38 cm Labubu 时，需要：

1. 从 Labubu URDF 生成同格式的 `robot_description.json`。
2. 准备与各关节 `blender_object` 对应的 Blender 场景对象。
3. 保持 Controller、UI、LLM 和 Behavior 只依赖本接口。

更换 JSON 不会自动生成新的 mesh 或 Blender 场景；机器人资源和 description 必须匹配。

## 验收

- [x] `robot_description.json` 直接从 URDF 生成
- [x] 29 个可动关节全部进入 description
- [x] 单位、范围、旋转轴和 Blender 对象映射明确
- [x] 上层接口不包含固定关节
- [x] 38 cm Labubu 替换边界明确
- [x] 可检查 JSON 是否与 URDF 同步
