# 龙骨导入：是否真的能播放，而不只是读出文件？

以本项目原创的两段耳朵动作分别运行官方 DragonBonesJS 5.7.000 的对象解析器、二进制解析器、Armature.advanceTime 和 Animation.gotoAndStopByTime。直接读取骨骼世界矩阵，不用截图猜变换。对每一种格式/动作，播放取 99 个时刻（含 1/8 帧步长和越过末尾），再乱序定位 10 次。两段共 436 次，真实上游两种格式输出相同。

旧版导入器读到原生的非线性 tween 就拒绝文件。现在支持带百分权重的入场、出场、入出组合，以及省略端点的单段单调时间三次贝塞尔。不能简单用 CSS 的 ease 代替：原引擎先将权重量化到 1%，再将曲线按段采样并量化。按官方播放状态实际时钟对照，最大世界矩阵误差低于 1e−8。按请求的理想时间，434/436 一致：两种格式各有一次，96 次小步累加使请求的第 8 帧实际尚差约 1e−14 帧，离散 held 键仍显示上一姿态，X 差 6 单位；直接 seek 到第 8 帧则正确。本项目的绝对帧采样没有刻意复现这种累加误差；逐帧原数可离线重跑。明确不支持的多段曲线、非单调控制点、二进制显式端点变体不会静默退为线性。本测试仅覆盖**骨平移时间轴**；色彩/FFD/事件等不能据此签收。

* [官方补间定义](https://github.com/DragonBones/DragonBonesJS/blob/07615912ecb360437bc2eb7506cce46f49347094/DragonBones/src/dragonBones/animation/BaseTimelineState.ts)，[官方对象解码和曲线量化](https://github.com/DragonBones/DragonBonesJS/blob/07615912ecb360437bc2eb7506cce46f49347094/DragonBones/src/dragonBones/parser/ObjectDataParser.ts)。
* 离线：`python -m unittest discover -s tests -p test_dragonbones_curves.py`。证据文件 [motion.json](../reports/v1.0.1/host/dragonbones-source/motion.json) 内含原始矩阵及原创小二进制；不是第三方资产。
* 从源码独立重放：按[固定核心准备方法](dragonbones-inheritance-2027-01-01.md)拉取 → `node tools/dragonbones-tween-binary.mjs out/dragonbones-src fixtures/import/dragonbones-ear-easing.json out/dragonbones-src/easing.dbbin` → `node tools/dragonbones-motion-oracle.mjs out/dragonbones-src fixtures/import/dragonbones-ear-easing.json out/dragonbones-src/easing.dbbin out/dragonbones-src/eased.json`。基础动作可以直接用仓库的 ear.json/ear.dbbin 对替换相应输入。
