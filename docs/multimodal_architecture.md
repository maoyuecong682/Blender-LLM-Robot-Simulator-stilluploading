# 多模态行为架构

关节、音频和眼屏只使用一个 Behavior JSON：

```json
{
  "joints": {"left_elbow_joint": 0.8},
  "audio": {"clip": "hello", "volume": 1.0, "loop": false},
  "eyes": {"clip": "blink_once", "loop": false}
}
```

三个 section 均为可选，但命令至少包含一个 section。`BehaviorExecutor` 会先验证整条命令；任一模态无效时，整条命令都不会执行。

该保证覆盖验证阶段，不等同于执行事务：执行顺序固定为 `joints → audio → eyes`。如果某个后端在执行阶段失败，后续模态停止，但此前已经执行的模态不会自动回滚。

## 正式运行链路

```text
runtime/behavior_command.json
        ↓
BehaviorCommandReceiver
        ↓
BehaviorExecutor
        ├── JointController / ManualPoseController
        ├── AudioManager → BlenderAudioBackend
        └── EyeClipManager → BlenderEyeBackend
```

`BehaviorCommandReceiver.poll()` 对文件内容去重，只在内容改变且整条命令有效时执行。需要持续接收外部命令时，可用 `register_timer(bpy.app.timers.register)` 在 Blender 主线程轮询。

## 测试素材

`tests/fixtures/media/` 中的眼睛 PNG 和占位 WAV 可统一重建：

```bash
python3 tools/generate_test_assets.py
python3 tools/generate_test_assets.py --eyes
python3 tools/generate_test_assets.py --audio
```

测试素材生成器不是运行时依赖。眼睛素材生成需要 Pillow。

音频 Manager 当前只索引经过自动化验证的 WAV。重复 clip ID、媒体根目录外的符号链接和未知格式不会被静默接受。
