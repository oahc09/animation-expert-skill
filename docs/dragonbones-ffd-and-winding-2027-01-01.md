# 稀疏变形：从导出数据到逐面的实际检查（SK06）

原版的稀疏起点是**标量下标**，不是顶点编号。因此 `offset=3` 从第二个顶点的 Y 开始。非加权网格在绑定坐标上加局部偏移；加权网格的同一偏移先乘槽绑定矩阵的线性部分，再按**每个实际影响骨**乘各自逆绑定矩阵的线性部分。两步都不加平移。切换附件时，用皮肤、槽、显示索引和显示名共同识别 owner，不能按相同顶点数复用脸形。

## 实际对照，而非自测

- 格式基准为固定 [DragonBonesJS ObjectDataParser](https://github.com/DragonBones/DragonBonesJS/blob/07615912ecb360437bc2eb7506cce46f49347094/DragonBones/src/dragonBones/parser/ObjectDataParser.ts#L1790-L1871) 和[官方 Pixi 8 网格写入方法](https://github.com/DragonBones/DragonBonesJS/blob/07615912ecb360437bc2eb7506cce46f49347094/Pixi/8.x/src/dragonBones/pixi/PixiSlot.ts#L265-L349)。对照运行真实上游骨架、时钟、显示索引、形变轨和官方 CPU 顶点计算；用普通 `Float32Array` 接收其顶点，而非声称跑过 Pixi GPU。
- [自编真实格式输入](../fixtures/ffd/dragonbones-cheek.json)含两骨、两网格，两种存储方式、交换的骨调色板、不同的旋转/剪切/平移绑定矩阵，且首尾换装返回原脸。每种输入测 16 个向前采样及 8 个各从起点重建的乱序采样，三种输入累计 72 帧、288 个最终顶点。C++ 实际 `DeformBuffer` 稀疏段与完整段逐点相同。与源实现逐影响最大差约 1.91×10⁻⁷、最终世界顶点最大差约 7.80×10⁻⁷；在普通输入的整个回放里，7 次试用上个 owner 均被拒绝；最后回到原脸时无残留。
- 为区分原姿态本身的旋转/镜像与追加形变折叠，面检查以同一姿态**零 FFD**的有向面积为分母。原轨换装后的第二面两次低于其参照面积 5%，但仍正向；把极端键值翻倍后，9 个采样面的有向面积反转。二者均保留，并不篡改原动画来让画面“通过”。定帧不保证任意时刻均安全；跨帧碰撞另见 T03。

[状态对照图](../reports/v1.0.1/host/source-ffd/faces.webp)（白色圆环=上游顶点，绿色=方向正常，黄色=正向但近退化，红色=反转）· [汇总](../reports/v1.0.1/host/source-ffd/report.json) · [全部原始坐标](../reports/v1.0.1/host/source-ffd/samples.json)。

```sh
python -m tools.db_mesh_ffd fixtures/ffd/dragonbones-cheek.json --clip switch --slot face --frame 4 --out out/cheek.json
cmake --build out/cpu --target mesh_ffd_replay
python -m tools.source_ffd_case --core /path/to/pinned/dragonbones-core --pixi /path/to/pinned/PixiSlot.ts --native out/cpu/mesh_ffd_replay --out out/ffd-check
```

本入口只读取指定 5.5 JSON 中默认皮肤所选槽的 mesh、线性或保持键及非循环时间。不读取 DBDT、atlas、Spine 文件、曲线缓动或 Surface，不把二次生成的测试模型算作独立美术盲测。非均匀 `ParameterGrid`、缺角确定性回退、重复键拒绝、平移对位移无效及蒙皮后的世界修正由原生 `rig` 测试另行复核。
