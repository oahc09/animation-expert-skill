# 两骨 IK：逐关节非均匀伸缩与分支连续性（SK07）

以前的 `ChainIK2D` 把整个骨链放在一个公共的仿射父空间中：它可以处理父层镜像/缩放，但**不等于上臂自身以不同的 X/Y 比例拉伸**。后者的旋转和缩放不可交换。新接口 `solveScaledHinge2D` 显式输入上臂带符号比例、不含比例的两段长度、公共父矩阵、实际目标、世界平面弯曲方向和上一帧角度，返回局部两角、世界关节/尖端、残差和可达状态，不改写输入姿态。

设长度为 `a,b`，上臂缩放为 `sx,sy`，肘角为 `E`。去除肩旋转后，尖端向量是 `(sx*(a+b*cos(E)), sy*b*sin(E))`。其平方长度对于 `cos(E)` 是二次函数。区间内若有极值就在极值处分段，再在每一单调段寻找根。**同一弯曲方向也可能有两个有效肘角**，不直接取第一根，而是选离上一帧肩角、肘角最近的一组。可达区间来自实际椭圆，不是 `a+b`。不可达时约束到父空间半径边界，并报告真实世界坐标残差；非均匀父变换下不宣称在世界欧氏距离下全局最优。

| 比较 | 结果 |
|---|---|
| 真实 DragonBones 5.5 JSON → 官方解析和 IK 求解，对照原生等尺度、正反弯、父镜像、太远/太近/边界 32 组 | 肘与尖端最大差 3.21×10⁻¹⁵ |
| 用不同的前向矩阵组合生成 240 个有真解的目标，包含父剪切和负尺度 | 全部命中，最大误差 1.29×10⁻¹⁴；其中 68 个在选择弯曲方向后仍有 2 个根 |
| 独立 SciPy 残差最小化，24 组从扰动角度开始 | 最大目标残差 2.37×10⁻¹⁴；同样 24 组误用圆形假设后，在真实骨架上的端点误差中位数 1.74、最大 37.77 个模型单位 |
| 长 3、4，目标距 5；目标距 9 | 前者肘角 90° 且到点，后者残差 2；另有完全折叠、空心不可达、共线、零长和奇异父矩阵测试 |

[DragonBones 约束实现](https://github.com/DragonBones/DragonBonesJS/blob/07615912ecb360437bc2eb7506cce46f49347094/DragonBones/src/dragonBones/armature/Constraint.ts#L93-L180)是等尺度的可执行源码对照。[Spine 的非均匀尺度分支](https://github.com/EsotericSoftware/spine-runtimes/blob/0cc0803ea7003a51a1939b87262c8bedb4986494/spine-ts/spine-core/src/IkConstraint.ts)供概念定位，没有拷贝、嵌入或声称运行该商业运行时。[Godot FABRIK](https://github.com/godotengine/godot/blob/b729a56c899680fdc5093270d727c5c8f31479a9/scene/resources/2d/skeleton/skeleton_modification_2d_fabrik.cpp)是多段迭代思路；这里的两骨椭圆解不是任意多段拉伸求解器。零长和奇异配置给出明确失败，不生成伪姿态。

[实际两个有效肘角的可视化](../reports/v1.0.1/host/scaled-hinge/branch-choice.webp) · [指标和拒绝情况](../reports/v1.0.1/host/scaled-hinge/report.json) · [完整输入、上游数据与回放](../reports/v1.0.1/host/scaled-hinge/samples.json)。

```sh
cmake --build out/cpu --target scaled_hinge_samples rig_test
ctest --test-dir out/cpu -R '^rig$' --output-on-failure
python -m tools.scaled_hinge_case --core /path/to/pinned/dragonbones-core --native out/cpu/scaled_hinge_samples --out out/scaled-ik
```
