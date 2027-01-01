# 四足骨架：从无标签静态三角面提议，不是通用自动绑定

输入仅为 Y 朝上、前方 +Z 的世界坐标三角面。以多个低截面找持续的四个脚印，沿分离的肢体截面向上跟踪，用躯干的实际厚度和前后腿间距估计 14 节点；脚不全、互相遮挡或找不到躯干时返回 REVIEW 及空骨树。不能重建不可见的骨骼。传统体素算法与人工锁点仍是默认；另选 `--method sections` 才用新算法。

```sh
python animctl fit-four-foot-rig --method sections --geometry fixtures/mesh-rig/four-foot.json --out out/animal.json
```

|真实静态模型|预测点 / 14|同时命中两端及拓扑的边 / 实际可比边|用途|
|---|---:|---:|---|
|Khronos Fox|14|13 / 13|开发集。旧 32 级体素为 12 点、8 边|
|Quaternius Deer|8|3 / 9|初版主动拒绝；根据无标签蹄部截面改进，非留出|
|Quaternius Stag|8|3 / 9|同上|
|Quaternius Fox|10|3 / 9|冻结算法后引入；同资产作者的留出，不是独立人评|

阈值始终为模型包围盒对角线 5%；四个独立 IK 脚目标不当作作者骨树中的四条边。四个模型各移去一只前足，全部拒绝输出。Khronos 成绩不代表跨角色达标。未获授权的商用模型未使用；不下载音频。这里不是对生理关节位置的医学测量。

**复验顺序。** 模型来源：[Khronos Fox](https://github.com/KhronosGroup/glTF-Sample-Assets/tree/main/Models/Fox)、[Quaternius 官方动画动物包](https://quaternius.com/packs/ultimateanimatedanimals.html)、[本次使用的 CC0 资产镜像及版本](https://github.com/parrisdigital/repo-magical-kingdom/tree/214dec451d66358af7be4df42ad44c9bdf0a8cb8/public/assets/world/quaternius/animals)。逐文件 SHA 随报告。Quaternius 使用 Three 的 GLTFLoader、MeshoptDecoder 展开静止三角面；另存骨树仅供计分。不要用骨树或动画做预测输入。对每个 `Deer/Stag/Fox` 先执行：

```sh
node tools/extract-quadruped-surface.mjs MODEL.glb PATH_TO_THREE OUT/NAME
python -m tools.freeze_quad_prediction OUT/NAME/unlabeled-surface.json OUT/NAME/section-v2-prediction.json
```

将对应原始几何 GLB 保存在同级 `OUT/NAME.glb` 后执行 `python -m tools.quad_sections_case --khronos KhronosFox.glb --others OUT --out out/quad-evaluation`。评分前重算预测并要求与冻结记录完全相同。图中金色为作者骨架，青色为推断。详见 [原始记录](../reports/v1.0.1/host/quad-sections/report.json) 和 [对比图](../reports/v1.0.1/host/quad-sections/overlay.webp)。
