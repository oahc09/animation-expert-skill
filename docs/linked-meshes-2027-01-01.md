# SK03 / SK16：关联网格的几何共享与形变所有权

同一份顶点数据不表示能继承同一份形变。我们把附件名字、所在槽、皮肤、几何来源、直接时间线来源分开记录。合并多个皮肤时，先收集再解析；父附件尚未出现不算错误，引用成环则指出闭环位置。

**源码依据。** [官方 Spine 4.2 固定源码](https://github.com/EsotericSoftware/spine-runtimes/blob/0cc0803ea7003a51a1939b87262c8bedb4986494/spine-ts/spine-core/src/SkeletonJson.ts) 延迟解析链接，以指定皮肤和原槽找父件；允许继承时记录父件本身，不递归到变形链根。[Slot](https://github.com/EsotericSoftware/spine-runtimes/blob/0cc0803ea7003a51a1939b87262c8bedb4986494/spine-ts/spine-core/src/Slot.ts) 说明相同附件、序列索引和变形清除的不同路径。这里是自写只读数据解析器及离散演示，不附商业 SDK，也不声称兼容它的全部文件。

**实际源数据。** 固定 [Mix-and-Match 原件](https://github.com/EsotericSoftware/spine-runtimes/blob/0cc0803ea7003a51a1939b87262c8bedb4986494/examples/mix-and-match/export/mix-and-match-pro.json) 内 6 个 linkedmesh 对应 3 个去重加权父网格。直接使用原骨骼索引及原始权重；每件用 3 套受控仿射姿态，各测无形变、有逐影响点形变。36/36 与独立 NumPy 按顶点分组累加相符。使用的是人为控制的姿态，不是原片播放或厂商运行时对拍。包中只交付聚合指标，不分发这些原始顶点、图集或角色截图。

**能看见的错误。** [原创双槽丝带的六个状态](../reports/v1.0.1/host/linked-meshes/states.webp) 显示 setup → FFD → 同源切换并调层 → 跨 owner 清除 → 隐藏 → 恢复。把变形来源错误地等同于最底层几何，第三次切换仍残留 FFD：同材质、同拓扑、同图层时，有 2,857 / 14,616 个像素不同。42 次直接寻帧和倒寻与从头播放的像素一致。不是物理 GPU 记录或供应商图像金图。

```sh
python -m tools.linked_meshes fixtures/wardrobe/linked-ribbon.json --at-us 300 --out out/linked-pose.json
python -m tools.linked_mesh_visual --out out/linked-visual
python -m unittest tests.test_linked_meshes tests.test_dragonbones_asset tests.test_rig_import
# 可选：自行合法取得固定完整 JSON；不写回原件
python -m tools.linked_mesh_case /path/to/mix-and-match-pro.json --out out/linked-source.json
```

[源数据测量](../reports/v1.0.1/host/linked-meshes/source.json) · [像素及负对照记录](../reports/v1.0.1/host/linked-meshes/visual.json)。图素为 CPU 平涂；不声称解码纹理或实现整个 Spine 工程。独立视觉/真机验收另计。
