# Eye Clip Manager v0.1 执行记录

## 今日目标与边界

实现双眼屏 Eye Clip Manager v0.1：

1. `normal_idle` 使用静态 PNG；
2. `blink_once` 使用 PNG 帧序列；
3. 左右眼资源与显示对象独立；
4. 右眼眨眼比左眼延迟两帧；
5. 预留 MP4 / GIF 接口，但本版本不播放视频或 GIF；
6. 不接入 LLM；
7. 不修改或耦合已有机器人姿态控制逻辑。

## 已完成

- [x] 创建 `left_eye_screen` / `right_eye_screen`，并 parent 到 `head_link`
- [x] 生成 `normal_idle` 资源
- [x] 生成 `blink_once` 左右眼独立帧序列（右眼延迟两帧）
- [x] 完成两个 `meta.json`
- [x] 完成 `eye_clip_manager.py` 和 JSON 命令执行器
- [x] UI 增加 `normal_idle` / `blink_once` 按钮
- [x] 测试通过并保存当前 Blender 文件

## 问题

暂无阻塞问题。Blender 4.5.11 LTS 集成验证通过。

## 验收结果

- 31 项普通 Python 单元测试通过；
- Eye Clip Blender 集成测试通过：静态、7 帧序列、自动回待机、资源复用、UI 注册；
- 原 Day 5 姿态 UI 回归测试通过；
- Robot Description 零位回归测试通过。

## 下一步

未来根据真实眼屏硬件支持 MP4、GIF 和更复杂的表情 clip。
