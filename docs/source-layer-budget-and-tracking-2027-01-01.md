# 同层动画预算与遮挡后重识别（2027-01-01）

**不要把所有“权重”解释成同一种插值。** 自有 `layerBudget` 从高到低依次使用剩余值，适合自定义覆盖；在 DragonBones，同级各状态使用进入此层时的同一份额度，下一层才扣除。比如同一骨的两个状态权重 0.8 和 0.9 都生效，下一层得到 0，而不是替它们归一化为 0.47 和 0.53。孤立一个骨、一个时间点的 `dragonBonesLayerBudget` 仅读取受支持的本地 XY 平移，同一状态实例必须有独立名字、权重和遮罩，不能替代源库全部状态机。

**实际上游参照。** 用[固定 DragonBonesJS 源实现](https://github.com/DragonBones/DragonBonesJS/blob/07615912ecb360437bc2eb7506cce46f49347094/DragonBones/src/dragonBones/animation/AnimationState.ts)解析原创三骨角色的动作，真实驱动 Armature，在 8 种配置下分别采 5 个非整帧，核对 120 个局部位移和 120 个世界矩阵。复用旧通用模式有 20/40 帧不相符，最坏差 17.123 个角色坐标单位；显式龙骨模式 40/40 符合，最大误差 3.56×10⁻¹⁵。旧模式保持不变。该成果不能代证 Spine mixingFrom 或 Rive 混合，也没启用厂商角色。

```sh
npm --prefix adapters/web run build
python -m tools.db_layer_input fixtures/rig/dragonbones-layers.json --out out/layers.json
node tools/dragonbones-mix-oracle.mjs <固定DragonBones核心源码> fixtures/rig/dragonbones-layers.json out/oracle.json
node tools/db-layer-compare.mjs out/layers.json out/oracle.json out/comparison.json source
```

**遮挡后的真观测与猜测分开。** 在两个已有观察器共同确认的画面，保留最多 5 张历史局部贴图；若当前观察器均看不清，历史模板需独立找到近邻像素、排除重复强匹配与色度不符，还需连续两帧成立才输出。遮挡期不填预测，候选点也不能反过来训练记忆。官网 RobotExpressive 原文件及授权遵照[既有记录](full-character-passes-2027-01-01.md)和同包角色文件索引。输入只有 RGB 和第一帧种子；遮挡与相机位移是受控生成的，真实动作来自文件。评分来自连续射线判断可见的原表面，不能把误识别算作恢复。

|片段|末段输出数：原→新|隐面误报：原→新|说明|
|---|---:|---:|---|
|Dance|0→6|11→11|只找回手，手部 RMSE 5.66px；整段已观测点 P95 5.07→7.34px|
|Wave|133→165|0→1|覆盖提升，不是全指标改善|
|ThumbsUp|60→104|4→4|10→18 次真实重新识别|
|Yes|214→258|1→2|手部与脸/躯干分开记录|
|Walking（本次未调参的新片段）|70→104|6→11|真实长度仅29帧，只测源帧2–28；不补帧、不跨圈。P95 1.43→1.68px|

五组均对整块遮挡的 120/120 种子帧返回未知。**不更换默认**：新方法提高覆盖，但并不解决对称材料、舞蹈肩部和重复纹理。保留逐部位统计、原始阈值和两组方法的比较，不称任意视频可恢复完整 3D 网格。完整重跑：`python -m tools.observe_patch_bank --asset <原RobotExpressive.glb> --out out/my-bank-comparison`。