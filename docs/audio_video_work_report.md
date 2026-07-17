# 机器人音频与视觉模块工作记录

> 当前版本：Audio Manager v0.1 + Eye Clip Manager v0.1

## 1. 阶段目标

本阶段在现有 Blender 机器人姿态控制系统之上，加入两个相互独立的多模态模块：

1. **音频模块**：使用统一的 clip 配置播放固定 WAV 音频；
2. **视觉模块**：使用机器人头部的两个独立屏幕显示静态眼睛和一次眨眼动画。

设计重点是先打通最小链路，并保持三个模块解耦：

```text
Joint Controller      Audio Manager      Eye Clip Manager
       │                    │                    │
       └────────────── Blender UI ──────────────┘
```

当前不接入 LLM，不实现 TTS、语音识别、口型同步、MP4/GIF 播放或真实机器人硬件控制。

## 2. 总体目录结构

```text
assets/
├── audio/clips/                 音频 clip 资源
│   ├── hello/
│   ├── happy/
│   └── error/
└── eyes/clips/                  双眼屏视觉 clip 资源
    ├── normal_idle/
    └── blink_once/

scripts/
├── audio_manager.py             音频资源校验与播放入口
├── audio_command_executor.py    音频 JSON 命令执行与去重
├── generate_placeholder_audio.py
├── create_eye_screens.py        创建 Blender 双眼屏对象
├── eye_clip_manager.py          静态/序列眼屏播放
├── eye_command_executor.py      眼屏 JSON 命令执行与去重
└── generate_eye_assets.py       生成眼屏 PNG 素材

runtime/
├── audio_command.json           当前音频命令
└── eye_command.json             当前眼屏命令

ui/
└── robot_control_panel.py       姿态、音频、眼屏统一调试面板

tests/
├── test_audio_command_executor.py
├── test_eye_command_executor.py
├── blender_eye_clip_test.py
└── blender_day5_ui_test.py
```

## 3. 音频模块工作记录

### 3.1 目标与实现方式

音频模块使用“资源 + 元数据 + 播放后端”的结构。每个 clip 目录包含 WAV 和 `meta.json`：

```text
assets/audio/clips/hello/
├── hello.wav
└── meta.json
```

元数据示例：

```json
{
  "clip_name": "hello",
  "type": "wav",
  "source": "assets/audio/clips/hello/hello.wav",
  "default_backend": "system",
  "volume": 1.0,
  "loop": false
}
```

### 3.2 两步走后端

#### Step 1：System backend

System backend 用于在 Ubuntu 桌面环境直接播放声音：

```text
clip_name
   ↓
读取并校验 meta.json
   ↓
解析 WAV 文件
   ↓
paplay → aplay → ffplay
```

系统按顺序选择可用播放器，资源、配置或播放器缺失时会输出明确错误。

调用示例：

```python
from scripts.audio_manager import play_audio

play_audio("hello", backend="system")
```

#### Step 2：Blender backend

Blender backend 在场景中创建或复用 `robot_speaker`：

- 将 WAV 加载为 Blender Sound；
- 把 Sound 绑定到 Speaker；
- 将 Speaker parent 到 `head_link`；
- 使用 Blender `aud` 尝试立即播放；
- 重复调用不会重复创建 Speaker。

### 3.3 音频命令与 UI

UI 提供三个固定按钮：

```text
[play hello] [play happy] [play error]
```

按钮会写入：

```json
{
  "audio": {
    "clip_name": "hello",
    "backend": "system"
  }
}
```

`audio_command_executor.py` 负责解析命令，并使用文件哈希与修改时间去重，防止轮询时重复播放同一版本。

### 3.4 音频产出

- `hello.wav`：机器人打招呼提示音；
- `happy.wav`：正向/开心提示音；
- `error.wav`：错误提示音；
- 三份对应的 `meta.json`；
- System 与 Blender 两种 backend；
- UI 按钮和 JSON 命令执行器。

## 4. 视觉（眼屏动画）模块工作记录

### 4.1 当前“视频”形式说明

当前视觉模块没有直接播放 MP4。v0.1 使用两种轻量形式：

- `static`：单张 PNG；
- `sequence`：按 FPS 播放一组 PNG。

这种方案便于先验证双眼独立控制、动画时序与 Blender 材质更新。MP4/GIF 只在接口中保留 TODO。

### 4.2 Blender 双眼屏结构

场景中包含两个独立 Mesh：

```text
head_link
├── left_eye_screen
└── right_eye_screen
```

两块屏幕：

- 位于机器人头部正前方；
- 左右沿机器人 Y 轴分开；
- 正面法线朝机器人前方 `+X`；
- 各自拥有独立的发光材质和 PNG 贴图；
- 跟随 `head_link` 移动。

材质节点为：

```text
EyeTexture → EyeEmission → EyeOutput
```

Robot UI 启动时自动切换到 Material Preview，以显示 PNG，而不是 Solid 模式下的灰色平面。

### 4.3 normal_idle 静态状态

```text
assets/eyes/clips/normal_idle/
├── left.png
├── right.png
└── meta.json
```

`normal_idle` 的类型为 `static`。左右眼分别显示一张独立的 `256×128` PNG，并持续保持睁眼状态。

### 4.4 blink_once 动态状态

```text
assets/eyes/clips/blink_once/
├── left/frame_000.png ... frame_006.png
├── right/frame_000.png ... frame_006.png
└── meta.json
```

`blink_once` 的类型为 `sequence`：

- 左右眼各 7 帧；
- 播放速度为 12 FPS；
- 左眼先闭合；
- 右眼延迟两帧；
- 播放一次后自动恢复 `normal_idle`；
- 连续触发时取消旧播放，避免重入。

### 4.5 眼屏命令与 UI

UI 提供：

```text
[normal_idle] [blink_once]
```

命令格式：

```json
{
  "eyes": {
    "clip_name": "blink_once"
  }
}
```

按钮写入 `runtime/eye_command.json` 并直接触发 Blender 播放；`eye_command_executor.py` 同样支持独立读取和命令去重。

## 5. 数据流说明

### 音频

```text
UI / JSON command
      ↓
Audio Command Executor
      ↓
Audio Manager 校验 meta.json
      ↓
System backend 或 Blender backend
      ↓
系统扬声器 / robot_speaker
```

### 视觉

```text
UI / JSON command
      ↓
Eye Command Executor
      ↓
Eye Clip Manager 校验 meta.json
      ↓
static PNG 或 sequence PNG
      ↓
左右眼独立发光材质
```

## 6. 测试与验收记录

| 模块 | 测试内容 | 当前结果 |
| --- | --- | --- |
| Audio | hello system playback | 实际播放通过 |
| Audio | happy system playback | 资源和链路完成，待人工听音确认 |
| Audio | error system playback | 资源和链路完成，待人工听音确认 |
| Audio | audio command 解析与去重 | 自动测试通过 |
| Audio | Blender Speaker 创建、复用与 parent | 最小接入通过 |
| Eye | `normal_idle` 左右独立静态 PNG | Blender 集成测试通过 |
| Eye | `blink_once` 7 帧错峰眨眼 | Blender 集成测试通过 |
| Eye | 动画结束恢复待机 | Blender 集成测试通过 |
| Eye | 连续触发不增殖对象或材质 | Blender 集成测试通过 |
| UI | 音频和眼屏按钮注册 | 通过 |
| Regression | 原有关节姿态 UI 与零位控制 | 回归测试通过 |

阶段验收时共运行 31 项普通 Python 单元测试，并完成 Blender 眼屏、姿态 UI 和机器人零位集成回归。

## 7. 当前问题与限制

1. 音频素材目前是合成占位提示音，不是最终语音；
2. `happy`、`error` 尚需在有声桌面会话中完成人工听音确认；
3. Blender 立即播放受当前音频设备和上下文影响；
4. 眼屏素材目前仅为黑底白色简易图形，美术效果仍需迭代；
5. 视觉模块目前不支持真正的 MP4/GIF；
6. 当前按钮使用固定 clip 名称，尚未由 LLM 动态规划；
7. 尚未实现声音、动作、眼屏动画之间的时间同步。

## 8. 下一步计划

1. 用正式语音与音效替换占位 WAV；
2. 补齐三个 system clip 的人工听音测试；
3. 改进眼屏造型、尺寸、贴合方式和表情素材；
4. 扩展更多眼屏状态，如 `happy`、`sad`、`angry`；
5. 评估 MP4/GIF 或 GPU 动画纹理支持；
6. 增加统一行为时间轴，实现姿态、音频与眼屏同步；
7. 最后再接入 LLM，由行为层输出统一多模态 JSON。

## 9. 演示方式

启动当前 Blender 调试界面：

```bash
cd /home/user/Projects/Blender-LLM-Robot-Simulator
./demo/open_day5_ui.sh
```

进入 `3D Viewport → N 侧栏 → Robot` 后，可以分别测试：

- 关节姿态滑块；
- `play hello / play happy / play error`；
- `normal_idle / blink_once`。

该界面用于当前阶段的人工验收，也为后续 LLM 行为命令接入保留统一入口。
