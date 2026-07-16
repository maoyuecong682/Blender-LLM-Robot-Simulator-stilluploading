# Blender-LLM-Robot-Simulator 项目完整解析

> 以下是对 `Blender-LLM-Robot-Simulator` 项目的完整结构与功能说明，供你深入理解整个项目。阅读后你应当能对项目的架构、各模块职责、数据流和当前进度有整体且细致的把握。

---

## 一、项目概述

**项目名称**：Blender-LLM-Robot-Simulator（Blender LLM 驱动机器人行为仿真平台）

**核心目标**：构建一个以 Blender 为仿真引擎、由 LLM（大语言模型）驱动机器人多模态行为的统一平台。当前使用 **Unitree G1**（29 自由度人形机器人）作为测试身体，未来计划替换为 **38cm Labubu** 机器人。

**开发节奏**：按"Day 1 ~ Day 8"迭代推进，每天交付一个可验证的功能模块。

**技术栈**：
- **Blender 4.5.11 LTS** 作为仿真与渲染引擎（PYTHONPATH 约定：`~/.local/opt/blender-4.5.11/blender`）
- **Python 3.10/3.11**（系统 Python 用于单元测试与工具脚本；Blender 内嵌 Python 用于场景运行时）
- **URDF**（Unified Robot Description Format）作为机器人机械模型的权威数据源
- Shell 脚本（bash）串联自动化流水线

---

## 二、顶层目录结构

```text
Blender-LLM-Robot-Simulator/
├── README.md                          # 项目说明与每日进度
├── .gitignore                         # 忽略 __pycache__、blend1、runtime/*、*.mp4 等
├── 基于Unitree现成URDF的Blender多模态遥操仿真系统.pdf  # 项目设计文档（中文）
│
├── robot/                             # 机器人结构描述与 URDF 解析（Day 2-3）
│   ├── urdf_parser.py                 # 无依赖 URDF XML 解析器
│   ├── generate_robot_description.py  # URDF → robot_description.json 生成器
│   ├── robot_description.json         # 【核心接口】上层模块唯一读取的机器人身体描述
│   └── robot_description_schema.md    # robot_description.json 的 Schema 文档
│
├── urdf/                              # Unitree G1 官方 URDF 与 mesh 资源
│   └── unitree_g1/                    # g1_29dof_mode_11.urdf + STL 网格
│
├── blender/                           # Blender 场景与工具脚本
│   ├── initial_import.blend           # 预导入的 G1 场景文件（所有 Blender 测试/运行的入口）
│   ├── import_unitree_g1.py           # URDF → Blender 场景的自动导入脚本
│   ├── animate_arms.py                # 100 帧手臂动画 Demo（Day 4）
│   ├── setup_demo_camera.py           # 演示摄像机自动布置
│   ├── render_day4_demo.py            # Day 4 一键渲染流水线
│   ├── start_day5_ui.py               # 启动 Day 5 手动调参 UI
│   └── open_g1.sh                     # 用 Blender 打开 G1 场景的快捷脚本
│
├── controller/                        # 关节控制器（Day 4）
│   ├── joint_controller.py            # 关节校验与绝对角度控制核心
│   ├── blender_interface.py           # Blender 后端：绝对旋转矩阵应用
│   └── manual_pose_controller.py      # 可编辑手动姿态会话管理
│
├── poses/                             # 手动调参姿态文件存储（Day 5）
│   └── unitree_g1/                    # 按机器人 ID 分目录
│
├── ui/                                # Blender 侧边栏 UI（Day 5）
│   └── robot_control_panel.py         # Robot Control 调参面板（关节/音频/眼屏统一界面）
│
├── behavior/                          # 行为层（Day 7）
│   ├── behavior_executor.py           # 统一行为路由：校验与分发多模态 JSON 命令
│   └── blender_runtime.py             # 构建完整 Blender 运行时（装配所有模块）
│
├── expression/                        # 眼屏表情系统（Day 8）
│   ├── eye_clip_manager.py            # 眼屏 clip 校验与管理（与 Blender 解耦）
│   └── blender_eye_backend.py         # Blender 双眼发光屏幕后端
│
├── audio/                             # 音频模块（Day 8）
│   ├── audio_manager.py               # 音频 clip 校验与管理（与 Blender 解耦）
│   └── blender_audio_backend.py       # Blender aud 播放后端
│
├── scripts/                           # 独立可执行工具脚本
│   ├── audio_manager.py               # v0.1 音频管理器（System + Blender 双后端）
│   ├── audio_command_executor.py      # 音频 JSON 命令执行与去重
│   ├── create_eye_screens.py          # 创建 Blender 双眼屏 Mesh 对象
│   ├── eye_clip_manager.py            # v0.1 眼屏播放器（static + sequence）
│   ├── eye_command_executor.py        # 眼屏 JSON 命令执行与去重
│   ├── generate_eye_assets.py         # 生成眼屏 PNG 素材
│   └── generate_placeholder_audio.py  # 生成占位 WAV 音频素材
│
├── assets/                            # 多模态素材资源
│   ├── audio/clips/                   # hello/happy/error WAV + meta.json
│   └── eyes/clips/                    # normal_idle(静态)/blink_once(7帧序列) PNG + meta.json
│
├── runtime/                           # 运行时命令文件（轮询机制入口）
│   ├── audio_command.json             # 当前音频命令
│   ├── .audio_command_state.json     # 音频命令去重状态
│   ├── eye_command.json               # 当前眼屏命令
│   └── audio_commande_state_json_readme.md  # 去重机制说明
│
├── tests/                             # 测试套件
│   ├── test_*.py                      # 纯 Python 单元测试（不启动 Blender）
│   ├── blender_zero_position_test.py  # Blender 后台零位回归测试
│   ├── blender_day5_ui_test.py        # Blender 后台 UI 烟雾测试
│   └── blender_eye_clip_test.py       # Blender 眼屏集成测试
│
├── demo/                              # 演示脚本与输出
│   ├── open_day5_ui.sh                # 启动 Day 5 调试界面
│   ├── render_day4_demo.sh            # Day 4 完整演示流水线（测试+渲染）
│   └── output/                        # 演示视频输出（不提交 Git）
│
├── configs/                           # 配置文件目录（预留）
├── docs/                              # 开发记录文档
│   ├── audio_today_log.md
│   ├── audio_video_work_report.md
│   └── eye_clip_today_log.md
│
└── llm/                               # LLM 行为规划模块（Day 6，预留）
```

---

## 三、核心架构与数据流

### 3.1 分层架构

```text
┌────────────────────────────────────────────────┐
│  LLM Layer (llm/)          [Day 6 - 预留]       │
│  行为规划、自然语言→多模态命令                    │
├────────────────────────────────────────────────┤
│  Behavior Layer (behavior/)  [Day 7]            │
│  统一 JSON 路由 → Joints / Audio / Eyes         │
├──────────┬──────────┬──────────────────────────┤
│  Joints  │  Audio   │  Eyes                    │
│Controller│ Manager  │  Clip Manager   [Day 8]  │
├──────────┴──────────┴──────────────────────────┤
│  Blender Backends (blender_interface /          │
│  blender_audio_backend / blender_eye_backend)   │
├────────────────────────────────────────────────┤
│  Robot Description (robot/robot_description.json)│
│  唯一机器人身体接口 [Day 3]                      │
├────────────────────────────────────────────────┤
│  URDF + Mesh (urdf/)        权威机械数据 [Day 2] │
└────────────────────────────────────────────────┘
```

### 3.2 核心数据流

**URDF → Robot Description → Controller → Blender**：

```text
URDF XML (g1_29dof_mode_11.urdf)
    │  urdf_parser.py（解析 links/joints/visuals/limits）
    ▼
robot_description.json（29 个可控 revolute 关节 + origin + axis + limits）
    │  joint_controller.py（JointController 加载校验）
    ▼
JSON 关节命令 {"joints": {"joint_name": radians}}
    │  validate_values() → 名称/类型/范围校验
    ▼
BlenderInterface.set_joint_values()
    │  rest_matrix = origin × axis_rotation(target)
    ▼
Blender link Empty.matrix_local = rest_matrix  ← 绝对角度，永不累积
```

**多模态行为命令流**（Day 7+8）：

```text
{"joints": {...}, "audio": {...}, "eyes": {...}}
    │  BehaviorExecutor.validate()
    ├─► JointController.validate_values() → BlenderInterface
    ├─► AudioManager.validate() → BlenderAudioBackend (aud)
    └─► EyeClipManager.validate() → BlenderEyeBackend (发光材质+纹理)
```

**运行时 JSON 轮询机制**（用于外部进程触发）：

```text
外部进程写 runtime/audio_command.json
    │  audio_command_executor.py 轮询
    │  SHA256 + mtime 去重（同一版本不重复执行）
    ▼
AudioManager.play_audio(clip_name, backend)
    ├─ system: paplay → aplay → ffplay（Ubuntu 桌面播放）
    └─ blender: robot_speaker (aud.Device)
```

---

## 四、各模块详细解析

### 4.1 Robot Description（robot/）— Day 2-3

#### `urdf_parser.py`
- **职责**：无外部依赖的轻量 URDF XML 解析器
- **输入**：URDF 文件路径
- **输出**：结构化 dict，包含 links（name + visuals/mesh/scale/origin）和 joints（name/type/parent/child/origin/axis/limits）
- **关键实现**：使用 `xml.etree.ElementTree` 解析，提取 `<link>` 的可视几何（mesh）和 `<joint>` 的运动学参数

#### `generate_robot_description.py`
- **职责**：将 URDF 解析结果转换为上层统一接口 `robot_description.json`
- **关键逻辑**：
  - 过滤掉 `type="fixed"` 的关节（不可控）
  - 从 G1 关节命名约定（`left_shoulder_pitch_joint`）自动派生语义标签：`part`（arm/leg/waist）、`side`（left/right/center）、`role`（shoulder_pitch/elbow/knee...）
  - 每个关节保存 `blender_object`（对应 Blender link 对象名）、`axis`（旋转轴）、`origin.xyz` + `origin.rpy`（零位变换）、`limits`（上下限/力矩/速度）
  - `default: 0.0`（URDF 零位）
- **验证**：`--check` 模式验证现有 JSON 是否与 URDF 同步

#### `robot_description.json`（format_version: 2）
- **这是整个项目最核心的数据接口**，被 Controller、UI、LLM、Behavior 层共同读取
- **包含**：29 个可控 revolute 关节的完整运动学描述
- **关节分布**：
  - 腿部（12 个）：左右各 6 个（hip_pitch/hip_roll/hip_yaw/knee/ankle_pitch/ankle_roll）
  - 手臂（16 个）：左右各 8 个（shoulder_pitch/shoulder_roll/shoulder_yaw/elbow/wrist_roll/wrist_pitch/wrist_yaw）
  - 腰部（3 个）：waist_yaw/waist_roll/waist_pitch

### 4.2 Blender 导入（blender/）— Day 2

#### `import_unitree_g1.py`
- **运行方式**：`blender --background --python blender/import_unitree_g1.py`
- **流程**：
  1. 调用 `urdf_parser.parse_urdf()` 解析 URDF
  2. 为每个 link 创建 Blender Empty 对象（显示为 PLAIN_AXES，0.04 大小），存入 `Unitree_G1` collection
  3. 为每个 visual 导入 STL mesh，parent 到对应 link Empty
  4. 按 URDF joint 层级建立父子关系，设置 `matrix_local` 为 joint origin 变换
  5. 在 link 对象上存储自定义属性：`urdf_joint_name`、`urdf_joint_type`、`urdf_axis`、`urdf_limit_*`
  6. 保存为 `blender/initial_import.blend`
- **输出**：`initial_import.blend` — 这是所有后续 Blender 操作的入口场景

### 4.3 关节控制器（controller/）— Day 4

#### `joint_controller.py`
- **核心类**：`JointController`
- **设计原则**：完全不依赖 Blender，可在纯 Python 中单元测试
- **后端接口**：`JointInterface`（Protocol）— 只要求 `set_joint_values(values, joints)` 方法
- **公开 API**：
  - `set_joint_value(name, value)` / `set_joint_values({name: value})` — 设置绝对目标角度
  - `apply_command({"joints": {...}})` — 接受标准 JSON 命令
  - `get_joint_value(name)` — 读取当前记录值
  - `reset_joint(name)` / `reset_all_joints()` — 恢复 Description 默认值
  - `validate_values(values)` — 单独校验（用于 Behavior 层的两阶段提交）
- **校验规则**：
  - 关节名必须存在于 Description
  - 值必须为有限数值
  - 默认拒绝越界值（`clamp=True` 时截断到上下限）
- **自定义异常体系**：`JointControlError` → `UnknownJointError` / `JointLimitError`

#### `blender_interface.py`
- **核心类**：`BlenderInterface`
- **关键机制 — 零位矩阵重建**：
  ```python
  matrix = rest_matrix(origin) @ rotation(value, axis)
  obj.matrix_local = matrix
  ```
  - `rest_matrix` 始终从 Description 的 `origin.xyz` + `origin.rpy` 计算，**从不从物体当前姿态读取**
  - 这保证了：重复发送同一角度不会累积旋转；新控制器能正确恢复零位
- **原子性**：先完成所有矩阵构建，再一次性写入场景并更新 view layer

#### `manual_pose_controller.py`
- **核心类**：`ManualPoseController`
- **职责**：在 JointController 之上管理可编辑姿态会话
- **功能**：
  - `new_pose()` / `reset_pose()` / `reset_all()` — 姿态生命周期管理
  - `save(path)` / `load(path)` — 姿态文件持久化（JSON，format_version: 1）
  - `dirty` 属性跟踪未保存修改
  - 加载时校验 `robot_id`、单位和完整关节集合（防止跨机器人错误复用）

### 4.4 UI 面板（ui/）— Day 5

#### `robot_control_panel.py`
- **Blender 侧边栏面板**：`3D Viewport → N → Robot`
- **功能区域**：
  1. **关节调参**：body_part/ side 筛选 → joint 下拉 → Target 滑块（弧度）+ Live Update + Apply/Reset
  2. **音频控制**：play hello / play happy / play error 按钮
  3. **眼屏控制**：normal_idle / blink_once 按钮
  4. **状态栏**：显示当前操作结果或错误
- **操作符**：`ROBOTCONTROL_OT_apply` / `reset_joint` / `reset_pose` / `reset_all` / `play_audio` / `play_eye_clip`
- **Live Update 机制**：滑块拖动时实时通过 `ManualPoseController → JointController → BlenderInterface` 更新场景，clamp 后偏差通过防止递归的 `_SYNCING` 标志同步回滑块

### 4.5 音频模块（audio/ + scripts/）— Day 8

#### 双后端架构
| 后端 | 用途 | 实现 |
|---|---|---|
| `system` | Ubuntu 桌面直接播放 | `paplay → aplay → ffplay` 优先级链 |
| `blender` | Blender 场景内播放 | `aud.Device` + `robot_speaker` Speaker 对象 |

#### `audio_manager.py`（scripts/ 版本 — v0.1 完整版）
- **核心类**：`AudioManager`
- **流程**：加载 `meta.json` → 校验 clip_name/WAV 路径/backend → 选择播放器 → 执行
- **Blender 后端细节**：
  - 创建或复用 `robot_speaker` Speaker 对象
  - 加载 WAV 为 Blender Sound，绑定到 Speaker
  - 将 Speaker parent 到 `head_link`（跟随头部移动）
  - 通过 `aud.Device().play()` 立即播放

#### `audio/audio_manager.py`（audio/ 版本 — 重构后与 Blender 解耦）
- 与 scripts/ 版本功能等价，但采用 **Manager + Backend（Protocol）** 分离模式
- `AudioBackend` Protocol 定义：`play(path, volume, loop)` / `stop()` / `pause()` / `resume()`
- `validate()` + `execute_validated()` 两阶段模式（匹配 Behavior 层需求）

#### `audio_command_executor.py`
- **命令去重机制**：SHA256 + mtime_ns 组合标识文件版本
- 读取 `runtime/audio_command.json` → 解析 `{"audio": {"clip_name": "...", "backend": "..."}}` → 去重检查 → 执行 → 保存状态

### 4.6 眼屏/表情模块（expression/ + scripts/）— Day 8

#### 硬件结构
```text
head_link
├── left_eye_screen   (YZ 平面，正面 +X，位于 (0.09, 0.04, 0.43))
└── right_eye_screen  (YZ 平面，正面 +X，位于 (0.09, -0.04, 0.43))
```
- 两块独立的发光 Mesh，各自拥有独立材质和 PNG 贴图
- 材质节点：`EyeTexture（TexImage）→ EyeEmission（Emission, Strength=2.0）→ EyeOutput`

#### `eye_clip_manager.py`（scripts/ 版本 — v0.1 Blender 集成版）
- **核心类**：`EyeClipPlayer`
- **两种 clip 类型**：
  | 类型 | 示例 | 实现 |
  |---|---|---|
  | `static` | `normal_idle` | 左右各一张 PNG，持续显示 |
  | `sequence` | `blink_once` | 左右各 7 帧 PNG，12 FPS，通过 Blender timer 逐帧推进 |
- **blink_once 动画**：左眼先闭，右眼延迟 2 帧（错峰眨眼），播放完自动恢复 `normal_idle`
- **重入保护**：generation 计数器 + timer 回调检查，新播放触发后旧 timer 自动失效

#### `expression/eye_clip_manager.py`（expression/ 版本 — 重构后与 Blender 解耦）
- `EyeBackend` Protocol：`display(left, right, loop)` / `stop()` / `clear()`
- 支持独立左右眼 clip、loop 控制
- `validate()` + `execute_validated()` 两阶段模式

#### `eye_command_executor.py`
- 与 audio 执行器同模式：SHA256 + mtime 去重

### 4.7 行为层（behavior/）— Day 7

#### `behavior_executor.py`
- **核心类**：`BehaviorExecutor`
- **职责**：接收统一 JSON 对象，路由到各模态管理器
- **命令格式**：
  ```json
  {
    "joints": {"joint_name": radians, ...},
    "audio": {"action": "play", "clip": "hello", "volume": 1.0, "loop": false},
    "eyes": {"action": "play", "clip": "blink_once", "loop": false}
  }
  ```
- **两阶段提交**：`validate()` 方法先全部校验（关节/音频/眼屏独立校验），成功后再 `apply_command()` 原子执行
- **错误处理**：未知 section 报错，模态不可用时（对应 manager 为 None）报错

#### `blender_runtime.py`
- **工厂函数**：`create_blender_behavior_executor()` — 一次性装配 JointController + AudioManager(BlenderAudioBackend) + EyeClipManager(BlenderEyeBackend)

### 4.8 `scripts/` vs 模块目录的关系

项目中存在两套平行的模块实现：

| 功能 | scripts/ 版本 | 模块目录版本 |
|---|---|---|
| 音频管理 | `scripts/audio_manager.py`（v0.1，含 System + Blender 后端） | `audio/audio_manager.py`（v0.2 重构，Manager/Backend 分离） |
| 眼屏管理 | `scripts/eye_clip_manager.py`（v0.1，Blender 紧耦合） | `expression/eye_clip_manager.py`（v0.2 重构，Backend Protocol 解耦） |

重构后的模块目录版本采用了统一的 **validate → execute_validated** 两阶段模式 + **Backend Protocol** 解耦，专为 Behavior 层的统一路由设计。UI 面板仍引用 scripts/ 版本的便捷函数（`play_audio()` / `play_eye_clip()`）。

---

## 五、数据接口约定

### 5.1 robot_description.json（format_version: 2）
- 所有上层模块**唯一**读取的机器人身体接口
- 由 URDF 自动生成，**严禁手工复制机械参数**
- 未来替换身体时：生成符合同一接口的新 JSON + 准备 `blender_object` 一致的 Blender 场景

### 5.2 Manual Pose 文件（format_version: 1）
- 保存相对于 Robot Description 零位的绝对关节目标
- 必须包含 `robot_id`、完整关节集合，加载时校验兼容性
- 存储路径：`poses/{robot_id}/{pose_name}.json`

### 5.3 多模态行为命令
- 统一 JSON 对象，可包含 `joints`/`audio`/`eyes` 三个可选 section
- Behavior 层两阶段提交保证原子性

---

## 六、测试体系

### 纯 Python 单元测试（不启动 Blender）
```bash
python3 -m unittest discover -s tests -p 'test_*.py'
```
- 覆盖：JointController 单关节/多关节/非法输入/范围限制/原子性/clamp/reset
- 覆盖：ManualPoseController 编辑/保存/加载/兼容性
- 覆盖：AudioCommand 解析与去重
- 覆盖：EyeCommand 解析与去重
- **当前通过：31 项**

### Blender 后台集成测试
```bash
# 零位回归测试
blender --background blender/initial_import.blend --python tests/blender_zero_position_test.py

# UI 烟雾测试
blender --background blender/initial_import.blend --python tests/blender_day5_ui_test.py

# 眼屏集成测试
blender --background blender/initial_import.blend --python tests/blender_eye_clip_test.py
```

### 一键演示流水线
```bash
./demo/render_day4_demo.sh                    # 完整：测试 + 渲染 1280x720 MP4
./demo/render_day4_demo.sh --quick /tmp/x.mp4  # 快速冒烟：3 帧 640x360
```

---

## 七、当前开发进度

| Day | 模块 | 状态 |
|---|---|---|
| Day 1 | 项目骨架、Git 仓库 | ✅ 完成 |
| Day 2 | URDF 导入 Blender | ✅ 完成 |
| Day 3 | Robot Description 自动生成 | ✅ 完成 |
| Day 4 | 关节控制器 + 零位机制 + 测试 | ✅ 完成（17 项单元测试通过） |
| Day 5 | 手动调参 UI 面板 | ✅ 完成 |
| Day 6 | LLM 行为规划 | 🔲 预留（llm/ 目录已创建） |
| Day 7 | Behavior 行为层（统一路由） | ✅ 完成 |
| Day 8 | Audio + Eye 多模态模块 | ✅ 完成（31 项测试通过） |

---

## 八、关键设计原则

1. **Robot Description 是唯一真相源**：所有模块不解析 URDF、不硬编码关节名
2. **绝对角度、零位重建**：`origin_matrix × rotation(value)` 保证无累积误差
3. **模块解耦**：Joint / Audio / Eye 三个模态完全独立，通过 Behavior 层统一路由
4. **两阶段提交**：`validate()` → `execute_validated()`，保证多模态命令的原子性
5. **Backend Protocol 抽象**：每个模态定义最小后端接口，便于替换（如 Blender → 真实硬件）
6. **JSON 命令 + 文件去重**：外部进程通过写 JSON 文件触发，SHA256+mtime 防止重复执行
7. **可替换身体**：未来换 Labubu 只需重新生成 robot_description.json + 导入新 Blender 场景

---

## 九、未来路线图

1. **LLM 接入**：`llm/` 目录实现 LLM 行为规划，将自然语言指令转为多模态 JSON 命令
2. **身体替换**：从 Unitree G1 切换到 38cm Labubu（生成新 URDF → 新 robot_description.json → 新 Blender 场景）
3. **音频扩展**：正式语音替换占位 WAV、TTS 集成、口型同步
4. **眼屏扩展**：更多表情 clip（happy/sad/angry）、MP4/GIF 支持
5. **时间轴同步**：姿态动作 + 音频 + 眼屏动画的统一时序编排
6. **真实硬件后端**：将 Blender Backend 替换为真实机器人控制接口

---

## 十、常用命令速查

```bash
# 生成 / 检查 Robot Description
python3 robot/generate_robot_description.py
python3 robot/generate_robot_description.py --check

# 运行所有纯 Python 单元测试
python3 -m unittest discover -s tests -p 'test_*.py' -v

# Blender 后台零位测试
blender --background blender/initial_import.blend --python tests/blender_zero_position_test.py

# 启动 Day 5 调试 UI（交互式 Blender）
./demo/open_day5_ui.sh

# 一键演示渲染
./demo/render_day4_demo.sh

# 命令行播放音频
python3 scripts/audio_manager.py hello --backend system

# 命令行播放眼屏
python3 -c "from scripts.eye_clip_manager import play_eye_clip; play_eye_clip('blink_once')"
```

---

以上是对 `Blender-LLM-Robot-Simulator` 项目的完整解析。项目是一个精心分层、接口清晰、测试完备的机器人仿真平台，当前已打通从 URDF 机械模型 → Blender 场景 → 关节控制 → UI 调参 → 多模态行为（音频+眼屏）的完整链路，LLM 行为规划是下一步的核心待实现模块。
