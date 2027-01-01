# 多骨薄片残差与多页换装验证（2027-01-01）

## 多骨姿态：按实际厚度变化插值，不强行外推

原创三段骨带有两道独立转轴，63 顶点、80 三角。目标保持中心线与 8px 截面厚度；9 个极值与零角交叉姿态用于制作，18 个中间姿态从未参与制作。接口以**基础蒙皮之后**的顶点为输入，将稀疏残差转回作者给定的当前局部方向，不二次蒙皮。表格只保存 16/63 个顶点、288 个有符号 16 位分量，位移 scale 按表固定。越界返回原姿态和明确状态，不冒充成功。

|18 个姿态；同样几何与输入|普通 LBS|按角度线性插值|作者指定弯曲坐标|
|---|---:|---:|---:|
|平均顶点 RMS（px）|0.093405|0.055481|0.006512|
|对参考形变的最坏局部主应变误差|9.638%|4.353%|0.642%|
|不同材质 ID 像素（含轮廓）|150|199|14|
|共同内部错色像素|0|0|0|

角度线性并不总更好：虽然平均几何更接近，它在本例的轮廓比不修还差。两根刚性骨混合后的横截面损失与 `1-cos(angle)` 有关；弯曲坐标使用 `sin²(angle/2)`，在正负分支分别插值，保留不同方向的作者修正。通用属性默认仍按线性度数。并非任意形体和关节可采用本模型。九个锚点未移动，18 次从该帧基础形变到修正结果的**线性**行进，全步长无翻面。不能外推任意连续的关节运动、3D 自碰撞或物理设备性能。

查看 [相同姿态差分，红色为错像素](../reports/v1.0.1/host/multi-pose/difference.webp)、[拉伸热图及留出误差曲线](../reports/v1.0.1/host/multi-pose/strain-and-error.webp)、[三姿态对照](../reports/v1.0.1/host/multi-pose/ribbon.webp)。完整浮点指标和量化表在同目录。

```sh
python -m tools.multi_pose_case --out out/my-ribbon
python animctl apply-correctives fixtures/binding/ribbon-table.json fixtures/binding/ribbon-pose.json --out out/pose.json
```

## 多页换装：画对像素，也要能从真实源格式找到像素

直接调用固定 [DragonBonesJS ObjectDataParser](https://github.com/DragonBones/DragonBonesJS/blob/07615912ecb360437bc2eb7506cce46f49347094/DragonBones/src/dragonBones/parser/ObjectDataParser.ts)、[TextureAtlasData](https://github.com/DragonBones/DragonBonesJS/blob/07615912ecb360437bc2eb7506cce46f49347094/DragonBones/src/dragonBones/model/TextureAtlasData.ts) 和 [BaseFactory](https://github.com/DragonBones/DragonBonesJS/blob/07615912ecb360437bc2eb7506cce46f49347094/DragonBones/src/dragonBones/factory/BaseFactory.ts) 做开源读取/检索参照；原创图素打包，未分发上游角色或运行时代码。两个衣装页加公共与私有各一页；同一名字在同页、不同页、不同资源库各有明确优先级。回退必须同时打开全局与相应候选页开关。不拿猜测的同名文件替代缺页。

- 固定上游 96 个真实查询与自有实现逐项一致；8 个裁剪后的非方形/旋转区域解包逐像素还原原作者图。72×64 原始画布和裁边偏移独立保留。
- 原生换装状态及固定源顺序，在真正 Chrome Canvas2D 合成 37 帧，总计 170,496 个像素与独立未打包图一致。故意漏掉裁边、变更旋向、选错第二页，同样图素分别出现 612、1,142、1,649 个不同像素。
- 一幅已经可见的完整帧在下一套衣装的**第二个槽**缺页时保持整帧字节一致；恢复资源后才展示新帧。不是靠清空画布、跳过缺纹理绘制来通过。原生 24 组角色/围巾/动作与手动锁槽、同名异拓扑、根姿态及排除策略见旧门禁。
- 公开工具仅接受明确的同目录 PNG，声明直通或预乘编码。低透明度色因 8-bit 量化不可逆；显式处理，不能承诺恢复所有原色。此验证不是 DragonBones GPU 渲染或实体手机，也不是 Spine 全格式支持。

```sh
python animctl atlas-region fixtures/wardrobe/atlas/pages.json --bank outfit --name hood --out out/hood.png
node tools/dragonbones-atlas-oracle.mjs <已锁定上游源码目录> fixtures/wardrobe/atlas/pages.json out/original-atlas.json
python -m tools.source_atlas_case --source out/original-atlas.json --chrome <可启动的Chrome> --out out/atlas-comparison
```

[真实换装图](../reports/v1.0.1/host/source-atlas/wardrobe.webp) · [逐帧记录](../reports/v1.0.1/host/source-atlas/report.json) · [固定上游输出](../reports/v1.0.1/host/source-atlas/oracle.json)。
