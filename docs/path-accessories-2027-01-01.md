# SK09：跟随围巾和尾巴的两种时间标尺

[可运行的路径工作台](../lab/path.html)提供原创围巾和尾巴两条形状。拖动控制点会重建弧长；拖动进度只更新位置、切线和箭头，不重建。重置恢复原控制点与画面。用仓库根作静态站点根，无需远程服务或下载角色。

## 走多远，不能只看 Bézier 参数

比较取自同一原创三次曲线。在 20 个等进度区间，用独立 SciPy 数值积分计算每一步沿**真实曲线**走的距离，而非两点之间的直线距离。

| 路径解释 | 意义 | 最大等距步长相对误差 |
|---|---|---:|
| 原生 `PathSampler`，自适应弧长 | 编辑器希望匀速行走时使用 | 0.00350% |
| 固定 DragonBones 源，constantSpeed | 4 段粗估配合 10 段距离表 | 14.41% |
| 固定 DragonBones 源，预存段长 | 选中曲线后按三次参数取点，本来就不承诺等距 | 47.49% |

这些误差是本曲线，不是所有源素材的质量。原先已有的 100 单位直线、25% 位置、闭环跨零、下游切线继承、原子失效与拉伸的原生用例保留。[弧长图](../reports/v1.0.1/host/path-accessories/arc-error.webp) · [数值](../reports/v1.0.1/host/path-accessories/comparison.json)。

## 用上游真实解析器区分兼容行为和几何正确性

[上游 PathConstraint.ts](https://github.com/DragonBones/DragonBonesJS/blob/07615912ecb360437bc2eb7506cce46f49347094/DragonBones/src/dragonBones/armature/Constraint.ts#L278-L351) 的固定 37 份核心文件经过字节复核；测试使用原解析器和工厂建骨架及路径，调用原更新及采样，并没有修改上游。

- 等价的单骨单权原始文件，原点和整体平移两种，× 2 种速度方式 × 19 个位置，共 76 个有限结果。独立 `SourceOpenPath` 位置与源码最大差 1.05e−8 px。要采样蒙皮后的路径，调用者必须提供完整世界坐标，不能偷偷拿静止坐标顶替。该源 profile 只接收开路径，不支持的闭合源文件明确拒绝；引擎自身高精度模式可闭环。
- 同一组坐标的**未加权**对照中，上游 `_updatePathVertices` 按顶点数而非标量数结束步进，6 个顶点缺最后 6 个世界坐标分量；76 个采样无法得到有限位置。完整记录保留为 null，未当作成功值或静止姿态。引擎自身读取完整控制点。
- [原切线计算](https://github.com/DragonBones/DragonBonesJS/blob/07615912ecb360437bc2eb7506cce46f49347094/DragonBones/src/dragonBones/armature/Constraint.ts#L601-L630) 在这条加权曲线上近似固定为 0.180 rad，整条平移后约 −0.132 rad；真实导数不随平移而改变。本仓库保留正确导数，不为复刻源差异而错转附件。[固定源码的原始位置和角度](../reports/v1.0.1/host/path-accessories/official.json)。
- 真实云端 Chrome 159 两个饰件各测试原态/拖动、每态 5 个进度。实际浏览器与 C++ `PathSampler` 最大差 4.63e−13 px；独立积分定位最大差 0.00071 px。拖动改变 16,441 与 13,026 像素，重置后逐像素还原。没有外部请求，没有真机或完整 Spine/龙骨引擎兼容的结论。[交互实图](../reports/v1.0.1/host/path-accessories/accessories.webp)。

```sh
python animctl build --target cpu,web
python -m tools.fetch_dragonbones_core --help
python -m tools.path_accessory_case --chrome <Chrome可执行文件> --native out/cpu/path_samples --core <已校验的DragonBones核心目录> --out out/path-accessories
```

## 相邻绝对旋转约束的实际回归（SK08）

目标偏移也必须参与最短弧选择。局部旋转起点 +170°，目标 −170°，目标再偏移 +170°（最终面向 0°），权重 0.5，期望结果是 +85°。原 `4a01ce68` 的同一真实 C++ 入口返回 −95°：终点相同，但走了错误的半圈。修复后返回 +85°；显式 `extraTurns=1` 反而应该走长弧，仍得到 −95°。零混合与满混合控制不变，镜像/剪切父系、局部与世界、分数混合和显式绕圈的 480 组独立向量 `atan2(cross,dot)` 基准均通过。[两版角度原始记录](../reports/v1.0.1/host/path-accessories/absolute-offset.json)。这个修复不等于导入全部第三方约束。
