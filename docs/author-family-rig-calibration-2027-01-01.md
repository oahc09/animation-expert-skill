# 同一作者工具链：把一次修正用于一组新的四足角色

**为什么做这个。** 静态轮廓能看见四只脚，不知道作者把膝盖枢轴放在哪里。新入口让有权限的制作方从一只**已完成的供体**学习修正，再由用户显式选用同一种绑定约定。默认无标签算法、以前的预测、拒绝门槛与金图不变。不要求每只待测角色提供骨骼或蒙皮。不同家族不可混用。

以 Quaternius 的 Deer 为供体：14个原始枢轴相对纯几何预测的偏移，分别按站姿宽、站姿躯干高和前后足间距归一，冻结成[登记模板](../fixtures/rig/quaternius-deer-corrections.json)。目标只读取匿名静态三角面；8个角色的预测全部落盘后，才打开独立存放的作者骨树计分。推断模块冻结 SHA256 `c0310e721df405cc4cd373808abccb4c556545d8fa76d4df209e80e9186dcc3a`，模板 `5ced670329b14918e7993c5700ab0336c6c74f8b12ee50e63c6796084520326d`。两只同一毛色变化的马不重复计数；这一批的8只都是之前未看过的模型，却仍属于**同一作者家族**，不是外部独立盲测。

|新角色|原始→标定点 / 14|两端及方向正确的可比边 / 9|
|---|---:|---:|
|羊驼|6→14|1→9|
|驴|8→14|3→9|
|马|8→14|3→9|
|哈士奇|10→12|3→7|
|柴犬|10→12|3→7|
|狼|12→12|7→7|
|公牛、母牛|拒绝 / 拒绝|无输出，两只都计入总样本|

无需逐角色锁点。产出率 **6/8**；有输出的角色，点命中率 **54/84→78/84**（对角线5%阈值），可比边 **20/54→48/54**。若把拒绝视为未产出，则是 78/112 个点。九条可比边之外，输出模板还提议四条足端边，而原作者将足端作为独立 IK 控制目标，不能算对。按原程序把全部提议边纳入精确率，六只合计空间边 F1 由 **0.303→0.727**，**没有达到0.90**。不能用二次标定代替完整自动绑定。视觉：[八个源外形、作者枢轴与新输出](../reports/v1.0.1/host/family-rig/eight-animals.webp)；[逐角色哈希、原/新空间误差、拒识及边](../reports/v1.0.1/host/family-rig/eight-animals.json)。

### 复验

- [作者与许可](https://quaternius.com/packs/ultimateanimatedanimals.html)；[锁定评估资产镜像](https://github.com/trebeljahr/quaternius-showcase/tree/e47a86cdc6a7c57ea8c8e515602953da2e24c50e/public/glb/animals_pack)。原模型没有复制进仓库。
- 依[已有说明](sectioned-quadrupeds-2027-01-01.md)安装同版 Three。对表内每个模型先拆出无标签三角面/独立原作者骨树，使用下列实际入口。多个候选必须分文件，不覆写；缺脚会返回空骨架而不是从模板补一条腿。

```sh
# N 是模型名；ROOT 中每个 N 的文件按此结构保存
node tools/extract-quadruped-surface.mjs ROOT/N.glb PATH_TO_THREE ROOT/N
python -m tools.freeze_quad_prediction ROOT/N/unlabeled-surface.json ROOT/N/untouched-baseline.json
python -m tools.calibrated_sections apply ROOT/N/untouched-baseline.json fixtures/rig/quaternius-deer-corrections.json --family 'Quaternius Ultimate Animals' --out ROOT/N/frozen-calibrated.json
# 当八份原/新预测均固定后，再计分
cp fixtures/rig/quaternius-deer-corrections.json ROOT/locked-prior.json
python -m tools.score_calibrated_sections --root ROOT --out out/new-family-result
```

制作方可以对自己的角色使用 `learn DONOR_RIG CORRECTED_WORLD_POINTS --family NAME --out new-preset.json`，其中修正文件是稳定骨 ID 到世界坐标 [x,y,z] 的映射。可选目标 `--pins` 强于标定，重算直接受影响的局部位移并保留原始文件。这里没有预测未授权角色的解剖或四足 IK 边类型。
