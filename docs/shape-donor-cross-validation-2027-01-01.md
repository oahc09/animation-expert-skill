# 四足动物：复用已纠正的角色，不要把同种动物的成功当作跨类别能力

已确认同一工作室、同一骨骼命名和分工的情况下，可用一组纠正过的角色代替「每次都套用同一只鹿」。从三角面积、躯干宽高和脚距建立形状描述，比较表面的面积加权分位数，按距离挑最近供体，然后按身体比例传递已确认的修正。目标只提供静止三角面，不需要它的皮肤权重或作者骨架。不给工作室信息或角色不具备四足支撑时不猜；可选 `--max-distance` 让调用者限制候选范围。此方法不默认代替通用算法。

**先看如何切分数据。** 11 个同作者的真实模型，预先固定 14 个定位点、9 条变形父子边，4 个脚部 IK 是独立控制器，不算作变形边。先保存全部预测，再用 Three.js 实际读回每份 glTF，移动各控制器并检查其他节点未被拖动，最后按作者节点与世界位置计分。所有模型此前都已检查过，所以以下是**回溯交叉验证，不是盲测**。

|比较条件|点（容差为包围盒对角线 5%）|有效空间父子边|
|---|---:|---:|
|旧方法：只用鹿（此前 8 个新增模型）|98/112|58/72|
|新方法：逐个留下，每次不让目标自身或改名副本进入供体库（11 个）|154/154|99/99|
|同样这 11 个，改为整类留出：目标的犬科、牛科等全部排除|140/154|82/99|

不能拿第一行 8 个的分母和后面 11 个直接比较。只看相同 8 个目标，新方法逐个留出的结果为 112/112、72/72；整类留出的结果是 100/112、57/72，**原有鹿先验的边反而多命中 1 条**。牛的最近供体从公牛变成驴，仍全中；公牛的最近供体从牛变成柴犬后只中 2/9 边，狼去掉犬科后选中牛，只有 5/9 边。距离小并不证明骨骼做法相同，不要把匹配结果直接当最终绑骨。两套留出共 22 份 glTF，均实际加载并独立移动 4 个 IK，无远程资源请求，未附原模型。

```sh
python animctl fit-four-foot-rig --method compound-sections --geometry target-surface.json --out uncorrected.json
python -m tools.shape_donor_bank propose target-surface.json uncorrected.json fixtures/rig/quaternius-shape-donors.json --family "Quaternius Ultimate Animals" --out proposed.json
python -m tools.rig_control_layout proposed.json fixtures/rig/quaternius-family-control-layout.json --family "Quaternius Ultimate Animals" --out editable.gltf
# 建自己的库：record 仅使用已经授权且已人工确认的供体枢轴，再将各记录放进一个 JSON 数组。
python -m tools.shape_donor_bank record donor-surface.json donor-uncorrected.json donor-corrections.json --label "finished-donor" --family "my-studio" --out donor-record.json
```

[独立逐模型分数、三方解析器拓扑与误差](../reports/v1.0.1/host/shape-donor/folds.json) · [已授权 CC0 来源、原始资产记录与旧基线](author-family-rig-calibration-2027-01-01.md)。本库只包含由合法原件测出的分布描述与归一化修正数值，不包含模型、贴图、动作或音轨。
