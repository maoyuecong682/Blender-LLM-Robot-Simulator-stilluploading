# Audio Manager v0.1 今日工作记录

## 1. 今日目标

完成机器人音频模块的最小可用版本，并保持与现有关节姿态 UI、眼屏模块相互独立：

- 支持 `hello`、`happy`、`error` 三个固定 WAV clip；
- 优先打通 Ubuntu 系统音频播放；
- 完成 Blender 音频后端的最小接入；
- 在现有 Blender Panel 中增加音频按钮；
- 使用 `runtime/audio_command.json` 作为统一命令入口；
- 命令执行器支持格式校验和重复命令去重。

本阶段不接入 LLM、TTS、语音识别、口型同步、复杂空间音频或真实机器人扬声器。

## 2. 音频模块两步走说明

### Step 1：system backend

System backend 是今日的首要链路，用于直接通过 Ubuntu 播放音频：

1. 从 `assets/audio/clips/{clip_name}/meta.json` 读取 clip 配置；
2. 校验 clip 名称、WAV 路径与 backend；
3. 按 `paplay → aplay → ffplay` 的顺序选择可用播放器；
4. 播放 `hello`、`happy`、`error` 三个 WAV；
5. 播放器、资源或配置缺失时输出清晰错误，不静默失败。

公开调用方式：

```python
from scripts.audio_manager import play_audio

play_audio("hello", backend="system")
```

### Step 2：blender backend

Blender backend 用于在 Blender 场景中保留机器人音源对象与声音数据：

1. 创建或复用固定名称的 `robot_speaker`；
2. 将 WAV 加载为 Blender Sound，并绑定到 Speaker；
3. 找到 `head_link` 时将 Speaker parent 到机器人头部；
4. 使用 Blender 的 `aud` 模块尝试立即播放；
5. 当前音频设备不可用时保留有效的 Speaker/Sound 数据，并输出 warning；
6. 重复调用不重复创建 Speaker 对象。

## 3. 今日文件产出

音频资源：

- `assets/audio/clips/hello/hello.wav`
- `assets/audio/clips/hello/meta.json`
- `assets/audio/clips/happy/happy.wav`
- `assets/audio/clips/happy/meta.json`
- `assets/audio/clips/error/error.wav`
- `assets/audio/clips/error/meta.json`

代码与运行文件：

- `scripts/generate_placeholder_audio.py`
- `scripts/audio_manager.py`
- `scripts/audio_command_executor.py`
- `audio/audio_manager.py`
- `audio/blender_audio_backend.py`
- `runtime/audio_command.json`
- `runtime/.audio_command_state.json`
- `ui/robot_control_panel.py` 中的 `play hello / play happy / play error` 按钮
- `tests/test_audio_command_executor.py`

## 4. 测试表格

| 测试项 | 操作 | 预期结果 | 当前记录 |
| --- | --- | --- | --- |
| hello system playback | `play_audio("hello", backend="system")` | Ubuntu 播放 hello WAV，进程正常结束 | 已实际播放通过 |
| happy system playback | `play_audio("happy", backend="system")` | Ubuntu 播放 happy WAV，进程正常结束 | 资源与调用链已就绪，待补实际听音确认 |
| error system playback | `play_audio("error", backend="system")` | Ubuntu 播放 error WAV，进程正常结束 | 资源与调用链已就绪，待补实际听音确认 |
| UI play hello | 点击 Robot Panel 的 `play hello` | 写入 `audio_command.json` 并触发 system backend | UI 写入与调用逻辑已完成 |
| audio_command_executor | 执行或重复执行同一命令文件 | 首次执行；未改写时跳过；坏 JSON 不崩溃 | 自动测试通过 |
| blender backend | 使用 `backend="blender"` 播放 | 创建/复用 `robot_speaker`，绑定 WAV 并挂到 `head_link` | Blender 最小接入通过 |

此外，原有关节姿态控制测试保持通过，音频模块没有修改关节控制链路。

## 5. 问题记录

1. 当前三个 WAV 是用于验证链路的合成提示音，不是最终语音素材；后续可直接替换 WAV，无需修改调用接口。
2. 沙箱环境默认无法连接桌面的 PulseAudio 服务；允许连接桌面音频环境后，`paplay` 的 hello 实际播放成功。
3. `happy` 和 `error` 的文件与 system backend 链路已完成，但仍需在有声桌面会话中补一次人工听音确认。
4. Blender 的立即播放依赖当前音频设备和运行上下文；即使设备不可用，Speaker、Sound 和 parent 关系仍会正确建立。
5. 当前命令去重采用文件内容哈希与修改时间，同一个文件版本不会被轮询重复播放；重新写入同样内容仍可作为新命令执行。

## 6. 下一步计划

1. 在桌面音频会话中补测 `happy`、`error`，并更新测试表状态；
2. 从 UI 实际点击三个按钮，逐项确认 JSON 写入、状态提示和听感；
3. 完善 Blender Speaker 的时间轴控制、停止、暂停与循环行为；
4. 用正式语音或音效替换占位 WAV；
5. 后续再考虑 TTS、动作/眼屏同步和真实机器人硬件 backend；
6. 继续保持 Audio Manager、Eye Clip Manager 与 Joint Controller 解耦。
