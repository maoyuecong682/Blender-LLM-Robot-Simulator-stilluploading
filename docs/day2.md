# Day 2：将 Unitree G1 放进 Blender

## 先认识四个概念

- **URDF**：机器人的装配说明书，使用 XML 描述身体结构。
- **link**：刚性身体部件，例如骨盆、上臂和小腿。
- **joint**：连接两个 link 的关节，记录旋转轴和活动范围。
- **mesh**：link 的三维外观；本项目使用 STL 文件。

项目采用 Unitree 官方 `g1_29dof_mode_11.urdf`。它是 29 自由度、腰部可动、没有灵巧手的最新模型之一，适合作为当前仿真身体。

## 文件如何流动

```text
官方 URDF + meshes
        └── import_unitree_g1.py → initial_import.blend
```

Day 2 验证 URDF 可以被项目解析并导入 Blender。Day 3 直接从 URDF 生成上层使用的
`robot_description.json`，不保留重复的 raw JSON 中间文件。

## 生成 Blender 文件

安装 Blender 并确保终端可以执行 `blender` 后运行：

```bash
blender --background --python blender/import_unitree_g1.py
```

脚本不依赖第三方 URDF 插件：它创建 link 层级、导入 STL 外观、保存关节元数据，并生成 `blender/initial_import.blend`。

打开 `.blend` 后，在 Outliner 中展开 `Unitree_G1` 集合即可看到各个 link。选择一个 link，在 Object Properties → Custom Properties 中可以查看关节名、类型、轴和范围。

## Day 2 验收

- [x] 官方 G1 URDF 和所需 mesh 已进入项目
- [x] 可以读取 link、joint 和 mesh
- [x] 可以从 URDF 读取 link、joint 和 mesh
- [x] G1 已由本机 Blender 成功导入
- [x] 已生成 `blender/initial_import.blend`

## 打开可视化界面

可以直接运行项目提供的启动脚本：

```bash
./blender/open_g1.sh
```

进入 Blender 后，把鼠标放在中央 3D 视图中并按 `Home`，即可让整个 G1 自动进入视野。按住鼠标中键旋转视角，滚轮缩放，`Shift + 鼠标中键` 平移。
