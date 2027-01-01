# 刚体接缝辅助拟合：何时修正，何时不改

对**明确指定的直立机械人形**，网格中的独立颈件可能比关节比例模板更有辨识力。输入仅为无标签三角形和比例树，不使用原骨骼或权重拟合。先按相对尺度焊接接缝，分别找出头、胸两个实体；只有一个细小连通件同时穿过二者的接触带、且到两侧真实三角面的最近距离较小，才移动头颈两个关节。所有其他世界坐标保持不变，局部坐标由父节点重算。手动锁点优先。连续皮肤、没有连接件或多解均不自动猜测。

| 原版模型 / 体素分辨率 | 关节命中（修正前 → 后） | 有效有向边 F1（前 → 后） |
|---|---:|---:|
| RobotExpressive / 32 | 12/14 → 13/14 | 9/13 → 10/13 |
| RobotExpressive / 48 | 12/14 → 14/14 | 11/13 → 13/13 |

命中阈值固定为模型包围盒对角线的 5%。[RobotExpressive 来源与 CC0 许可](https://github.com/mrdoob/three.js/blob/6d66eb5ce55167d65df7bdc71adde915581e47dc/examples/models/gltf/RobotExpressive/README.md)。3,237 个三角面；模型原始关节仅用于事后计分。这是开发样本，不是盲测。即使 48 级全命中，头部与用户初始模板差异仍触发 `PRIOR_TOO_FAR`，程序返回 `REVIEW`（退出码 3），不替设计者签字。独立的 [CesiumMan（Cesium, 2017，CC BY 4.0）](https://github.com/KhronosGroup/glTF-Sample-Assets/blob/6927e3f720516e33929f0361d564a2c075f4b3d2/Models/CesiumMan/README.md) 有 4,672 个三角面，焊后为一个连续部件；程序保持候选未变。这个对照只证明能拒绝，不证明第二个人物的关节准确率。

```sh
python animctl fit-mesh-rig --rigid-connectors --geometry triangles.json --template tree.json --resolution 48 --out out/mech.json
python -m tools.rig_connector_case --asset /path/to/RobotExpressive.glb --control /path/to/CesiumMan.glb --out out/connectors
python -m unittest tests.test_rig_connectors tests.test_portable_rig
```

[原始参数与逐关节误差](../reports/v1.0.1/host/rig-connectors/report.json) · [正面/侧面：粉为旧候选，绿为新候选，橙为作者关节](../reports/v1.0.1/host/rig-connectors/overlay.webp) · [可编辑输出](../reports/v1.0.1/host/rig-connectors/candidates.json)。

**交付包的实际问题。** 上一候选的仓内测试能运行 `compare-deform`，但从 ZIP 解包到空目录运行，缺少 `tools.swept_faces`，退出 2。本次保持显式打包清单，补齐内部依赖，对打包模块的内部导入做完整性检查，并在独立解包目录真实执行命令。18 组变形结果可生成；DragonBones 四槽位也可采样；同一机械人形从仓库与独立包分别运行，候选字节相同，两者均保持 `REVIEW`。[实测记录](../reports/v1.0.1/host/rig-connectors/package-check.json)。ZIP 是知识与分析工具，不是含全部开发运行时的 SDK。
