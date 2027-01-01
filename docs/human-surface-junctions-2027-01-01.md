# 双足：从实际网格分叉找关节，遇到不能解释的衣物就拒绝

四足的方法不能宣称已覆盖人形。这里测试了两个不同于先前供体的公开双足网格，记录了**首次预测、开发修复和真正拒绝**。两个人物由同一家制作、共享相近的 19 骨规则，不能算两家独立来源。

|输入|三角面|原卡通先验，点/边|首版成人比例，点/边|截面交会，点/边|
|---|---:|---:|---:|---:|
|Cesium Man|4,672|5/14, 2/13（需复核）|7/14, 2/13|14/14, 13/13|
|Rigged Figure|256|4/14, 1/13（需复核）|10/14, 7/13|14/14, 13/13|

初版输出全部写盘冻结后才读取原作者枢轴；上表右列则是在已观察失败后改进的**开发集成绩**，不可当作新的盲测：固定人体比例把髋关节放得过高，模型头部比例不同又使颈点偏高。新入口按高度取截面，追踪“双腿并入一个骨盆”“双臂并入躯干”、以及颈部面积在前后多层内收窄的位置，再用同一 48 级体素树求解。较短尺度的颈窄判据对两个样本均拒识，原失败保留；宽尺度判据才成立。评分距离始终为真实包围盒对角线的 5%，方向边同时要求两个位置和作者父子关系，不用邻近关节重新命名。两例分别破坏单腿和单臂后 4/4 拒绝。

[同一投影叠加](../reports/v1.0.1/host/human-junctions/overlay.webp)中橙色是原作者，青色是几何估算；阈值内并非每个像素都重合。[逐节点误差、原始失败与冻结指纹](../reports/v1.0.1/host/human-junctions/report.json)。

**A 姿势方法遇到另一作者的 T 姿势**：旧的人脸/动态骨历史案例 [pixiv 官方 VRM](real-vrm-face-2027-01-01.md)，36,470 面。A 姿势方法在读取该角色的人体关节评分前冻结，仅由表面无法严谨分离手臂与躯干，结果 **REVIEW、0 输出**。不把它排除以宣称清晰姿势之外也通用。

```sh
python animctl fit-human-rig --geometry unlabeled-surface.json --resolution 48 --out new-human.json
# 或从安装包运行
python -m tools.advisor fit-human-rig --geometry unlabeled-surface.json --out new-human.json
```

默认 A 模式需要 Y 向上、角色直立、双臂自然向斜下伸展的可见双足形态。输入是世界空间三角形，不读皮肤权重与作者节点。可选已有人工枢轴 `--pins` 与自动结果有别；本表无锁点。不支持的姿势/衣物返回退出码 3 与可读原因；非法输入不是通过。

来源与许可：[Cesium Man](https://github.com/KhronosGroup/glTF-Sample-Assets/blob/6927e3f720516e33929f0361d564a2c075f4b3d2/Models/CesiumMan/README.md)、[Rigged Figure](https://github.com/KhronosGroup/glTF-Sample-Assets/blob/6927e3f720516e33929f0361d564a2c075f4b3d2/Models/RiggedFigure/README.md)，©2017 Cesium，CC BY 4.0；输出为三角形灰色投影和骨架比较，不使用品牌贴图或重发原件。原资源 SHA-256 分别为 `b7001eaeea8254bd44773bcd247e78696d94169388fbb2a1800fc69434e777d9` 和 `d6be85417d3e256861ee733eea6916093a7af7c79c16366181fd8abcaeb38cf5`。后者与前者并非完全不同的骨架定义。

## 明确指定水平 T 姿势时

另加 `--pose t`，不是将 A 姿势的拒绝改成成功。先只看未标记三角面：头发和衣物在肩高可同时形成数十条闭环，但在身体两侧的多个横向切面仍能找到各自连续的水平手臂。新方法在两侧分别跟踪闭环，拒绝多条互相矛盾的手臂；还需找到鞋踝以上的双腿轨迹和颈部收缩。没有输入作者的骨骼位置、权重或骨名，且不自动在多个姿势间挑最高分。

[pixiv 官方原件及授权说明](real-vrm-face-2027-01-01.md)（© 2022 pixiv Inc.）。先冻结无标记输入的预测（SHA-256 `4cc46903023a9c545e62bb87fa86fae739b4f94a4b78c9274b1e25b7dc1c43ee`），再按原件 `VRMC_vrm.humanoid` 中的名称与父子链评分。[逐关节及拒识记录](../reports/v1.0.1/host/human-junctions/tpose-score.json)与[同相机叠图](../reports/v1.0.1/host/human-junctions/tpose-overlay.webp)：14/14 个预先指定的关节在包围盒对角线 5% 以内，最差 2.94%；13/13 条边的父子方向和两端位置均正确。能看到骨盆、肩、肘仍有偏差；没有复原手指、面部或 154 个原始控制节点。生成算法设计时已看过该角色表面，这是**未知答案对照，不是独立盲测**。

取掉单侧手臂的 1,632 面或单侧胫部的 1,312 面分别拒绝；两个斜臂的 Cesium 模型也拒绝。平移后同时等比缩放 2.2 倍再还原，最大坐标漂移 3.68e−16。只确认这组几何变换，不承诺镜像、绑骨方向任意或已摆动作的模型。

```sh
node tools/extract-quadruped-surface.mjs authorized.vrm /path/to/three local-case/OfficialVRM
python animctl fit-human-rig --pose t --geometry local-case/OfficialVRM/unlabeled-surface.json --out local-case/OfficialVRM/horizontal-v1-before-author-truth.json
# 隔离评分：上面的入口只接收 geometry；保存预测后才向评分程序提供 *.score-only.json。
# 对 CesiumMan/RiggedFigure 在相同目录结构保存 --pose t 的拒绝文件（退出码 3），然后：
python -m tools.score_tpose_reference local-case local-scores
```
