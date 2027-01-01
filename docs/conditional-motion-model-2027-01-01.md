# 条件动作补间模型｜2027-01-01

**可用于固定骨架的局部动作补间，不能据此推荐总是用模型。** 这是从真实美术制作的骨骼关键帧拟合的低秩条件模型；不是下载来的扩散模型，不是人体动捕，也不是给样条改名。输入姿态相同、参与训练的帧顺序打乱后，对照六段的误差都变大。

## 数据、权利和运行方法

- 原作品：Tomás Laulhé（Quaternius）的 [RobotExpressive；上游 CC0 1.0 声明](https://github.com/mrdoob/three.js/blob/6d66eb5ce55167d65df7bdc71adde915581e47dc/examples/models/gltf/RobotExpressive/README.md)。Don McCurdy 转换为 glTF 并调整面部/材质。使用八个实际节点 ID 的局部旋转轨，没有下载音乐、视频或执行第三方代码。
- [固定的原始 GLB](https://raw.githubusercontent.com/mrdoob/three.js/6d66eb5ce55167d65df7bdc71adde915581e47dc/examples/models/gltf/RobotExpressive/RobotExpressive.glb) SHA-256：`047f5e5fb3bb6d378bd1df16ca6137f2a596c99b3a1b5690b4020c05aaf6f319`。商业使用参照原始 CC0 声明。本仓库保存训练参数、案例生成器、照原骨架可编辑的两个局部键补丁，不重复搬运原模型。
- 下载上面固定的 GLB 后执行：`OPENBLAS_NUM_THREADS=1 python -m tools.learned_motion_case --asset path/to/RobotExpressive.glb --out out/real-motion/results`。要播放修改后的作品，打开输出的 `Walking-editable.glb` 或 `WalkJump-editable.glb`，在 glTF 播放器选择名字带 `__conditional_edit` 的新动画。源文件和原来 14 条动画不被改写。无网络也能训练和编辑，依赖 NumPy、SciPy、Pillow。
- `motion-prior.npz` 不是样本表。保存 416 维时间/姿态均值、14 行由训练数据拟合的方差加权主成分、窗口形状和正则系数。实验输入限定为该固定素材；通用训练/推断 API 在 `tools.learned_infill`，按相同骨架和坐标传入 13×8×4 的本地四元数。静止姿态对齐符号、单位化，30 Hz；任意未观察的四元数可填 NaN。保留位置的 True 不允许改写。
- 12 个完整动画用于训练，187 个非静止窗口；Walking、WalkJump 整段排除在训练之外。不是跨角色盲测。条件均值由可见维度解带正则的小型线性方程得到；带 seed 的可选后验采样不参与误差统计。没有额外联网推断。

## 对照结果与边界

| 六段相同动作空窗（每段 54 个未知旋转键） | 平均旋转误差 |
|---|---:|
| 样条 | 9.69° |
| 动作库最近邻 | 15.16° |
| 真实训练条件模型 | 16.38° |
| 相同训练数据，时间打散 | 19.68° |

各方案只接收可见区，不使用隐去的旋转或留出真值调整结果。锁定键数值误差为零。导出并重新解析 glTF，在编辑区外多测 194/180 个网格外时刻，最大角误差均小于 0.000005°。报告另列各段 P95/最大误差、速度峰、踝端位移和参考接触区间，不把骨骼代理当作物理脚底。该模型在两个 WalkJump 窗口优于样条，三个 Walking 窗口均落后；**不替换默认样条**。真实第三方角色泛化、像素插帧和独立评审，不在这组证据内。待验证的接地处理不能改写已锁定键。

[原始分段结果](../reports/v1.0.1/host/learned-infill/report.json) · [关键帧对照](../reports/v1.0.1/host/learned-infill/comparison.png)

### 后处理：有独立脚控轨时再修脚步

该角色的左右脚控制节点（3/67）并不位于待编辑髋/膝关节（55/57、60/62）的下方。因而可以把它们当作**仍然可见的约束**，而不用读取被遮住的原始腿部真值。解算按两个骨段的实际长度做双关节 IK，必要时限制不可达目标；进入/退出生成区可以平滑改变跟随控制轨的比例。没有提供脚控轨时，不把此结果解释成自动推断接地；镜像或明显非均匀缩放的父节点也不在本求解器适用范围。

六段原来踝端到参考姿态的中位距离为 0.175–0.415；带过渡的 IK 降至 0.007–0.025 个场景单位。所有锁定旋转仍逐值相同，导出复读 <0.000009°。一段有 2 个不可达目标，已显式限制。直接追到控制点和缓入缓出各有取舍：WalkJump 最后一段边界速度峰分别约 787/524°/s。不能说带过渡始终最好。[逐段报告](../reports/v1.0.1/host/foot-controls/report.json)。

复跑：`python -m tools.foot_control_case --asset path/to/RobotExpressive.glb --weights reports/v1.0.1/host/learned-infill/motion-prior.npz --out out/foot-controls`。此外已有单独的[像素域验收](pixel-and-skeletal-infill-2027-01-01.md)。
