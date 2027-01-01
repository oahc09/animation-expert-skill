# SK03/SK04 · 来源显示列表、隐藏槽和换装

以前的通用 `import-check` 不是动画显示列表播放器；同一份原创 DragonBones 5.5 JSON 经旧入口返回 2，第一个不支持项是 `/armature/0/type`。保留旧的严格入口，新增 `animctl sample-slots`，按动作绝对帧采样显示索引、顺序和换装后的附件。它只承诺该 JSON 图像插槽子集，不解码纹理、网格或二进制动画的显示轨。素材标签相同不代表同一个附件：运行时 ID 包含所属皮肤、槽、来源索引和名称。

```sh
python animctl sample-slots fixtures/wardrobe/dragonbones-display-lists.json --animation turn --frame 4.25 --skin winter --out out/slot-frame.json
```

**实例。** 原围巾有短/长两个附件，冬季为针织/兜帽。第 4.25 帧选第二项并把它画在最后；换成冬季显示兜帽，而非重新选第一项。第 7 帧围巾变为 -1，逻辑槽还在但不绘制。冬季新增的挂件不会因为有素材就自动冒出来：它的原始被选索引仍为 -1。缺省回退、排除指定槽，以及普通替换保留/覆盖替换清空未提供的显示列表，均以来源运行时对照。

**如何核验。** 使用 [DragonBonesJS 固定提交](https://github.com/DragonBones/DragonBonesJS/tree/07615912ecb360437bc2eb7506cce46f49347094/DragonBones/src/dragonBones) 的 ObjectDataParser、BaseFactory.replaceSkin、Armature、Slot 与动画时间轨。只把底层绘制回调设为空，官方负责解析、驱动槽和换装，绝不把这些空回调叫作官方画面。19 个自然前进/随机时间状态 + 6 组排除/覆盖组合各取三个阶段：共 37 状态、148 条逐槽记录与来源完全一致。C++ 独立读取同一产出的 SlotFrame 并走原生 SlotResolver.draw，106 个可绘附件和顺序一致。两条排序路径再用原创 72×64 像素素材实际绘图：官方逻辑顺序用 Pillow，候选原生绘制顺序用真实 Chromium 159 Canvas2D，每状态差异均为 0，倒置次序的反例每帧至少 28、最多 731 像素不相等。具体图见 [九个抽样](../reports/v1.0.1/host/source-display-lists/slots.webp)。这不等于 DragonBones GPU 成图或商业 Spine 像素通过。

**不能掩盖的差异。** 在这个源版本，公开 `gotoAndStopByTime(t);advanceTime(0)` 的 7 个乱序目标中有 4 个保留 setup 显示/次序；从初态 `play;advanceTime(t)` 能得到真实目标状态。本实现的绝对采样对齐后者，不模拟前者。两条原始输出都保留在 [官方导出](../reports/v1.0.1/host/source-display-lists/oracle.json)。本程序未替代原生遮罩/网格、独立 Spine 资产、纹理依赖或物理设备上的组合换装验收。

```sh
python -m tools.fetch_dragonbones_core --help
node tools/dragonbones-slot-oracle.mjs out/dragonbones-src fixtures/wardrobe/dragonbones-display-lists.json out/slot-source.json
cmake --build out/cpu --target display_list_replay
python -m tools.db_slot_compare --source out/slot-source.json --fixture fixtures/wardrobe/dragonbones-display-lists.json --exe out/cpu/display_list_replay --out out/slot-compare.json
python -m tools.db_slot_pixels --comparison out/slot-compare.json --oracle out/slot-source.json --art fixtures/wardrobe/pixel-art.json --chrome /path/to/chrome-headless-shell --out out/slot-pixels
```
