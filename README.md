# Blender LLM Robot Simulator

一个以 URDF 为机器人身体来源、以 Blender 为可视化运行时的多模态机器人仿真框架。项目把机械结构、关节控制、姿态编辑、音频、眼屏和外部行为命令统一到稳定接口中，替换机器人时无需修改上层控制代码。

仓库附带 Unitree G1 作为可运行的示例模型；厂商名称只存在于示例资产和 `configs/robot.json`，运行逻辑不依赖该型号。

## 架构

```text
configs/robot.json
        ↓
URDF + meshes
        ↓ robot/build_robot_assets.py
        ├── robot/robot_description.json
        └── blender/robot_scene.blend
                    ↓
runtime/behavior_command.json
        ↓ BehaviorCommandReceiver
        ↓ BehaviorExecutor（整条命令先验证后执行）
        ├── JointController → BlenderInterface
        ├── AudioManager → BlenderAudioBackend
        └── EyeClipManager → BlenderEyeBackend

runtime/node_command.json
        ↓ ClosedLoopNode（command_id 去重、协议校验）
        ↓ MotionPlayer（验证并读取正式 trajectory.bin）
        ↓ JointController → BlenderInterface
        ↓
runtime/node_status.json（ready / accepted / running / completed / failed）
```

`robot_description.json` 是上层唯一的机器人身体接口。控制器、UI 和行为层不解析 URDF，也不应写死厂商、型号或关节名称。

动作设计源使用 Motion Authoring 1.0 `.motion.json`；标准编译器生成连续 C2 模型、1000 Hz 整数执行轨迹、调试 JSON 和编译报告。机器人运行时以经过 CRC32、SHA-256、Robot Profile 和关节顺序验证的 `.trajectory.bin` 为执行真值。Labubu 10cm 的 10 个正式动作位于 [`compiled/labubu_10cm/`](compiled/labubu_10cm/README.md)，编译规则见 [Motion Compiler v1](docs/motion_compiler.md)。

Motion Authoring 面板提供连续轨迹之前的人工设计流程：使用现有关节滑块摆姿态，捕获完整 Pose，以 Transition、Hold、Repeat 编排简单时间线，再验证并导出 `schema_version: "1.0"` 的 `.motion.json`。它不生成曲线或关键帧，详见 [Motion Authoring Pipeline](docs/motion_authoring.md)。

## 环境

- Python 3.10+
- Blender 4.5 LTS（其他较新版本可能可用，但尚未作为回归基线）
- Pillow：仅在重新生成眼睛测试素材时需要
- FFmpeg：仅在渲染 MP4 演示时由 Blender 使用

无需安装 Blender URDF 插件。

## 快速开始

### 1. 选择机器人

编辑 `configs/robot.json`：

```json
{
  "urdf": "urdf/example/robot.urdf",
  "description": "robot/robot_description.json",
  "scene": "blender/robot_scene.blend",
  "display_name": "Example Robot",
  "audio_clips": "tests/fixtures/media/audio",
  "eye_clips": "tests/fixtures/media/eyes",
  "eye_display": {
    "parent": "head_link",
    "screens": {
      "left": {"object": "RobotEyeScreen.L", "location": [0.09, 0.04, 0.43], "size": [0.07, 0.04]},
      "right": {"object": "RobotEyeScreen.R", "location": [0.09, -0.04, 0.43], "size": [0.07, 0.04]}
    }
  }
}
```

示例配置把 `audio_clips` 和 `eye_clips` 指向测试 fixture；接入正式媒体时改为产品素材目录。`eye_display` 是模型适配参数：`parent` 必须是 URDF link，位置使用该 link 的局部坐标。`screens.left` 和 `screens.right` 显式指定物理左右眼，程序不依赖 JSON 字段的书写顺序。

### 2. 构建机器人资产

```bash
python3 robot/build_robot_assets.py
```

构建器会：

1. 解析配置中的 URDF；
2. 生成 Robot Description；
3. 在 Blender 中导入 link、mesh 和关节层级；
4. 校验 JSON 与 Blender 场景的 URDF 哈希、关节数、对象名和父子关系；
5. 保存配置指定的 `.blend` 场景。

也可临时覆盖配置：

```bash
python3 robot/build_robot_assets.py path/to/robot.urdf \
  --output-json robot/custom_description.json \
  --output-blend blender/custom_scene.blend \
  --display-name "Custom Robot"
```

### 3. 启动 Blender

打开机器人场景并加载控制面板：

```bash
./demo/open_robot_ui.sh
```

启动 Labubu 10cm 及其 10 个正式动作：

```bash
ROBOT_CONFIG=configs/labubu_10cm.json ./demo/open_robot_ui.sh
```

进入 3D Viewport，按 `N`。`Robot` 标签提供现有关节控制，`Motion Authoring` 标签提供关键姿态捕获和动作编排。控制面板支持：

- 按身体部位和左右侧筛选关节；
- 使用弧度或归一化滑块调节绝对关节位置；
- 单关节复位、姿态检查点复位和全身复位；
- 播放音频 clip；
- 显示静态或序列眼屏 clip。

只打开机器人场景，不加载控制面板：

```bash
./blender/open_robot_scene.sh
```

## Behavior JSON

姿态、音频和眼屏共用 `runtime/behavior_command.json`：

```json
{
  "joints": {
    "joint_name_from_description": 0.8
  },
  "audio": {
    "clip": "hello",
    "volume": 1.0,
    "loop": false
  },
  "eyes": {
    "clip": "blink_once",
    "loop": false
  }
}
```

三个 section 可以按需出现，但命令不能为空。`BehaviorExecutor` 会先验证全部 section；任何一个无效时，整条命令都不会部分执行。`BehaviorCommandReceiver` 支持在 Blender 主线程定时读取文件，并允许相同内容被重新写入后再次执行。

## 动作闭环节点

Blender 控制面板启动时会同时注册 `ClosedLoopNode`。伙伴程序通过两个原子 JSON 文件与它通信：

```text
伙伴写入 runtime/node_command.json
                  ↓
        ClosedLoopNode + MotionPlayer
                  ↓
节点写入 runtime/node_status.json
```

这是当前的本机闭环协议 v1。伙伴程序必须为每条命令生成新的非空 `command_id`；同一进程内已经处理过的 ID 不会再次执行。

### 播放动作

向 `runtime/node_command.json` 写入：

```json
{
  "protocol_version": 1,
  "command_id": "partner-0001",
  "type": "motion.play",
  "motion_id": "annoyed_shaking_head",
  "loop": false,
  "playback_rate": 1.0
}
```

字段规则：

- `protocol_version`：当前必须为 `1`。
- `command_id`：伙伴生成的唯一命令 ID，用于执行去重和响应关联。
- `type`：播放必须为 `motion.play`。
- `motion_id`：只能包含字母、数字、下划线和连字符；节点只会在当前机器人的 `compiled/<robot.id>/` 中查找同名 `.trajectory.bin`。
- `loop`：可省略，默认 `false`。
- `playback_rate`：可省略，默认 `1.0`，必须在 `(0, 1]` 内。慢放仍满足正式轨迹的动态限制；快放会改变速度、加速度和 jerk，必须重新编译成独立的正式动作，不能在运行时直接加速。

节点在执行前会验证二进制的 CRC32、内部 SHA-256、Robot Profile 哈希和关节顺序。验证失败时不会移动机器人。

### 停止动作

```json
{
  "protocol_version": 1,
  "command_id": "partner-0002",
  "type": "motion.stop"
}
```

停止响应会在 `stopped_command_id` 中指出被停止的播放命令。新的播放命令也可以抢占当前动作；被抢占动作会先产生 `stopped` 状态，原因为 `preempted`。

### 状态反馈

`runtime/node_status.json` 始终保存最新状态。典型运行状态：

```json
{
  "protocol_version": 1,
  "timestamp": "2026-07-23T06:00:00+00:00",
  "command_id": "partner-0001",
  "type": "motion.play",
  "status": "running",
  "motion_id": "annoyed_shaking_head",
  "loop": false,
  "playback_rate": 1.0,
  "duration_us": 14180256,
  "elapsed_us": 3500000,
  "progress": 0.246822,
  "cycle": 0
}
```

状态含义：

- `ready`：Blender 节点和定时器已经启动。
- `accepted`：命令与执行文件验证通过。
- `running`：动作正在执行；非循环动作的 `progress` 从 0 到 1。
- `completed`：非循环动作到达正式轨迹终点，或停止命令执行完成。
- `stopped`：播放被新动作抢占。
- `failed`：协议、文件、完整性或运行时执行失败；原因写入 `error`。
- `duplicate`：`command_id` 已经处理过，因此没有重复执行。

播放器直接读取最终 `.trajectory.bin` 的官方整数样本，根据单调时钟选择最邻近样本并提交完整关节批次。Blender 定时器默认每 10 ms 调度一次，不会修改或重新插值轨迹数据；最终终点样本必定被应用。

协议实现：

- [`behavior/closed_loop.py`](behavior/closed_loop.py)：文件接收、协议校验、命令去重和定时器。
- [`behavior/motion_player.py`](behavior/motion_player.py)：二进制验证、时钟播放、循环、抢占和完成判断。
- [`behavior/status_writer.py`](behavior/status_writer.py)：原子状态 JSON 输出。

### 左右眼屏与素材组合

左右眼是两个独立的 Blender 屏幕对象，但共用同一播放时间轴。每一帧会同时更新左右屏，因此可以播放双眼相同的表情，也可以将睁眼、眨眼、wink 等左右素材组合成非对称表情。

`eye_display.screens.left` 与 `eye_display.screens.right` 显式绑定物理屏幕；字段在 JSON 中的排列顺序不会改变左右关系。播放预先配好的完整表情时使用一个 clip：

```json
{
  "eyes": {
    "clip": "blink_once",
    "loop": false
  }
}
```

需要动态组合左右素材时，分别指定素材 ID：

```json
{
  "eyes": {
    "left_clip": "open_wide",
    "right_clip": "wink",
    "loop": false
  }
}
```

左右序列必须具有相同帧数，并按照共同 FPS 同步推进。`clip` 与 `left_clip`/`right_clip` 不能同时出现；动态组合必须同时提供有效的左右素材。这样 LLM 或固定行为表既可以选择经过设计的完整表情，也可以安全地匹配现有单眼素材。

详见 [多模态架构](docs/multimodal_architecture.md) 和 [Robot Description 接口](robot/robot_description_schema.md)。

## 测试

测试启动时读取 `configs/robot.json` 指向的 URDF 和 Robot Description，并校验 URDF 哈希。关节名称、数量、目标值、对象名和可用的 UI 筛选均从 Description 动态取得；更换机器人后先重新构建资产，同一套测试无需改写关节名。

```bash
python3 robot/build_robot_assets.py
```

普通 Python 测试：

```bash
python3 -m unittest discover -s tests/unit -t . -p 'test_*.py' -v
```

Behavior 编排、命令接收、Controller、Pose、URDF 分类及媒体 Manager 分包测试；其中 BehaviorExecutor 会验证全部模态组合、预验证顺序、执行顺序和后端失败语义。

Motion Authoring 的 Blender 集成测试：

```bash
ROBOT_CONFIG=configs/labubu_10cm.json blender --background --python-exit-code 1 \
  blender/labubu_10cm_scene.blend --python tests/integration/blender/test_motion_authoring.py
```

通用 URDF fixtures 的端到端构建与 Blender 运动验收：

```bash
python3 -m unittest tests.integration.test_urdf_fixtures -v
```

该测试覆盖最小旋转关节、直线关节、无位置限制的连续关节和非人形机器人；构建器使用临时 JSON/`.blend`，只有交叉校验成功后才替换正式产物。

Blender 集成测试：

```bash
blender --background --python-exit-code 1 blender/robot_scene.blend \
  --python tests/integration/blender/test_zero_position.py

blender --background --python-exit-code 1 blender/robot_scene.blend \
  --python tests/integration/blender/test_control_panel.py

blender --background --python-exit-code 1 blender/robot_scene.blend \
  --python tests/integration/blender/test_pose_workflow.py

blender --background --python-exit-code 1 blender/robot_scene.blend \
  --python tests/integration/blender/test_audio_backend.py

blender --background --python-exit-code 1 blender/robot_scene.blend \
  --python tests/integration/blender/test_eye_clip.py
```

`--python-exit-code 1` 不可省略，否则 Blender 中的 Python 异常可能仍返回成功退出码。

当前正式声明并自动验证的音频格式是 WAV。无头测试会使用真实 Blender `aud.Sound` 解码并注入记录型输出设备；物理扬声器、PulseAudio 和系统音量需要在有音频设备的交互环境中人工验收。

## 演示渲染

```bash
./demo/render_robot_demo.sh
./demo/render_robot_demo.sh --quick /tmp/robot_demo.mp4
```

动画脚本优先根据 Robot Description 选择语义为 `arm` 的关节；没有手臂时会选择前几个可控关节，因此不依赖示例机器人的具体关节名。

## 测试素材

重新生成占位音频和眼睛素材：

```bash
python3 tools/generate_test_assets.py
python3 tools/generate_test_assets.py --audio
python3 tools/generate_test_assets.py --eyes
```

素材生成在 `tests/fixtures/media/`，只用于测试和演示，不是运行时生成依赖。

## 目录

```text
audio/       音频命令校验和 Blender 播放后端
behavior/    多模态命令编排、动作闭环节点、文件接收器和 Blender 运行时
blender/     通用 URDF 导入、场景启动、动画和渲染代码
configs/     当前机器人及模型适配配置
controller/  绝对关节控制和手动姿态会话
expression/  眼屏 clip 校验、屏幕创建和播放后端
poses/       按 robot.id 隔离的用户姿态
robot/       URDF 解析、Description 生成和资产构建
runtime/     Behavior 命令，以及闭环节点 command/status JSON
tests/       Python/Blender 测试，以及 fixtures 测试素材
tools/       可重复生成测试素材的开发工具
ui/          Blender Robot Control 面板
urdf/        示例或用户提供的 URDF、mesh 和许可证
```

## 替换机器人时的检查清单

1. 将 URDF、mesh 和许可证放入 `urdf/<robot>/`。
2. 更新 `configs/robot.json` 的路径、显示名和眼屏挂载参数。
3. 运行 `python3 robot/build_robot_assets.py`。
4. 检查自动生成的 `part`、`side`、`role` 语义；非标准关节命名可能需要扩展 `semantics()`。
5. 运行全部 Python 和 Blender 测试。
6. 在控制面板中确认关节方向、限制、零位和眼屏位置。

## 示例模型版权

`urdf/unitree_g1/` 来自 Unitree 的公开机器人描述资源，其许可证和上游说明保留在该目录。示例资产的版权与许可不因本项目的通用化而改变。
