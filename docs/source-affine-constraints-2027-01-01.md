# 2D 父骨继承和脚部 Transform 约束：输入、坐标系与实测

父骨怎样传递坐标系，与另一个目标如何驱动脚骨，是两件不同的事。普通父子变换直接乘矩阵；`noScale` 必须先把**子骨本身的指向**交给父骨变换，再归一化。先把父骨正交化再转子骨，在非均匀父缩放下方向就会错。`noRotationOrReflection` 使用首轴拉伸与垂直高度，不保留旋转/反射。父骨轴退化时返回含骨名和 JSON 路径的诊断，不用接近零的行列式求逆。

**来源。** 固定 [4.2 原始 JSON 读入](https://github.com/EsotericSoftware/spine-runtimes/blob/0cc0803ea7003a51a1939b87262c8bedb4986494/spine-ts/spine-core/src/SkeletonJson.ts)、[Bone](https://github.com/EsotericSoftware/spine-runtimes/blob/0cc0803ea7003a51a1939b87262c8bedb4986494/spine-ts/spine-core/src/Bone.ts)、[TransformConstraint](https://github.com/EsotericSoftware/spine-runtimes/blob/0cc0803ea7003a51a1939b87262c8bedb4986494/spine-ts/spine-core/src/TransformConstraint.ts)。工程使用独立实现的单位骨架空间数学子集，不包含商业 SDK。通用原生四种约束模式不是 Spine 特殊继承的替代品。

**原始骨架。** [Stretchyman 的 55 个源骨骼](https://github.com/EsotericSoftware/spine-runtimes/blob/0cc0803ea7003a51a1939b87262c8bedb4986494/examples/stretchyman/export/stretchyman-pro.json) 与 [Raptor 的 76 个源骨骼](https://github.com/EsotericSoftware/spine-runtimes/blob/0cc0803ea7003a51a1939b87262c8bedb4986494/examples/raptor/export/raptor-pro.json) 共测 3 套设置：作者原始 setup、镜像且非均匀、双负缩放。393 个世界矩阵与独立 3×3 几何/轴投影对照最大差 2.28×10⁻¹³。普通乘法在原 Raptor 即错 5 个；两套扰动各错 12 个。Stretchyman 原始姿态的普通乘法碰巧一致，不能拿它作为特殊继承正确的证据；两套扰动各错 17 个。

**原始约束。** 在同一源文件中保留作者两项足部世界绝对约束的真实目标、偏移、混合默认值及顺序 8/9。跨 2 套 setup，4 组运行均正确传播两级后代，脚锚点对独立仿射点变换误差 ≤7.11×10⁻¹⁵；把源偏移错当世界偏移会偏 34.99–70.43 个源单位。Y 轴剪切保留长度，并按目标行列式决定偏移符号。同帧重写记录先后，歧义同序写入与依赖自身后代的目标给出定位错误。源码中的四项 IK 和四项路径约束未在此运行；不声称整部角色动画重现。原生四模式及 1000 帧不漂移由原 `affine` 测试覆盖。

[继承数据](../reports/v1.0.1/host/spine-inheritance/observations.json) · [脚约束数据](../reports/v1.0.1/host/spine-inheritance/constraints.json)。独立数学对照不是厂商二进制或真机。仓库不分发上述模型；自行取得对应固定版本，按下列命令重放：

```sh
python -m unittest tests.test_spine_inheritance tests.test_spine_constraint tests.test_rig_import
python -m tools.spine_inheritance_case /path/to/folder-with-raptor-and-stretchyman-json --out out/inheritance.json
python -m tools.spine_constraint_case /path/to/stretchyman.json --out out/feet.json
```
