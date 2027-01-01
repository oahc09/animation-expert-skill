# DragonBones 四种继承开关的源运行时差分

原生数据中的 `inheritTranslation`（平移）、`inheritRotation`（旋转）、`inheritScale`（缩放）和 `inheritReflection`（镜像）不是四个独立矩阵相乘。特别是负缩放的父骨，选择性继承旋转可能改变子骨旋转方向；剥离父骨旋转时不能顺手剥离剪切、非均匀缩放。旧版导入器直接拒绝这些字段。

**验证依据**：[固定提交 Bone.ts](https://github.com/DragonBones/DragonBonesJS/blob/07615912ecb360437bc2eb7506cce46f49347094/DragonBones/src/dragonBones/armature/Bone.ts)、[Transform.ts](https://github.com/DragonBones/DragonBonesJS/blob/07615912ecb360437bc2eb7506cce46f49347094/DragonBones/src/dragonBones/geom/Transform.ts)。从 37 个固定版本的核心 TS 文件运行官方对象解析器和 Armature/Bone；不依赖本项目的矩阵算法生成期望值。把上游 Y 向下的世界基转换为本项目 Y 向上，然后直接比较两个基向量和位移的 6 个分量。

| 输入 | 检查 | 结果 |
|---|---|---|
| 2 个根旋转 × 4 组正负缩放 × 16 组继承开关 | 128 个三层骨架、逆序声明 | 384 个世界矩阵一致 |
| 固定种子 144 组五层含镜像/剪切链 | 每骨随机继承；不借用官方父矩阵 | 720 个世界矩阵一致 |
| 公共 import-check，及非法字符串布尔值 | 保留原件，非法类型必须失败 | 两者均通过 |

最大绝对差 $6.40 × 10^{-14}$。这是 **5.5 JSON、5.7.000 官方核心、非奇异普通骨 setup pose**，不是 DragonBones 所有版本/曲面骨/动画约束/全骨架翻转的通用通过，也不宣称执行了 Spine 软件。图中橙线是局部 X、青线是局部 Y，行列差异来自镜像及继承组合。完整矩阵、按骨误差、固定来源清单及示例方向图见 [证据目录](../reports/v1.0.1/host/dragonbones-source/)。

离线回归：`python -m unittest discover -s tests -p test_dragonbones_reference.py`。如需重新从原运行时制作金标，在项目根目录、安装 adapters/web 已锁定 TypeScript 后运行：

```sh
python -m tools.fetch_dragonbones_core --dest out/dragonbones-src
python -m tools.dragonbones_pose_case --out out/dragonbones-src/probes.json
node tools/dragonbones-oracle.mjs out/dragonbones-src out/dragonbones-src/probes.json out/dragonbones-src/official.json
python -m tools.db_pose_compare --oracle out/dragonbones-src/official.json --out out/dragonbones-src/compare.json
```
