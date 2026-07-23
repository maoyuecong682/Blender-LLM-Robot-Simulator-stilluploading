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
```

`robot_description.json` 是上层唯一的机器人身体接口。控制器、UI 和行为层不解析 URDF，也不应写死厂商、型号或关节名称。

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

进入 3D Viewport，按 `N`，打开 `Robot` 标签。面板支持：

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
behavior/    多模态命令编排、统一文件接收器和 Blender 运行时
blender/     通用 URDF 导入、场景启动、动画和渲染代码
configs/     当前机器人及模型适配配置
controller/  绝对关节控制和手动姿态会话
expression/  眼屏 clip 校验、屏幕创建和播放后端
poses/       按 robot.id 隔离的用户姿态
robot/       URDF 解析、Description 生成和资产构建
runtime/     唯一 Behavior JSON 命令文件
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
