# 三维蒙皮与网格穿插：两条可复跑的证据

## SK05：同一只手，为何两种格式都能读对？

[Spine 的逐影响局部点](https://github.com/EsotericSoftware/spine-runtimes/blob/4.2/spine-ts/spine-core/src/attachments/Attachment.ts#L86-L149)与[Rive 的共享顶点逆绑定](https://github.com/rive-app/rive-runtime/blob/main/src/bones/skin.cpp#L43-L112)并不是同一种输入。二者最后都是对变换点做加权和。共享顶点使用 `root⁻¹ × world × inverseBind × p`；已在关节局部的点使用 `root⁻¹ × world × q`。再次乘逆绑定会重复变换。[Unity 的根空间顺序](https://github.com/needle-mirror/com.unity.2d.animation/blob/master/Runtime/SpriteSkinUtility.cs#L346-L410)、[Rive 的字节权重解码](https://github.com/rive-app/rive-runtime/blob/main/src/bones/weight.cpp#L49-L89)、[Creature 的双四元数分支](https://github.com/kestrelm/Creature_WebGL/blob/master/CreatureMeshBone.js#L907-L987)用于核对约定；此实现不移植这些库。Blob 前缀分别为 `ffff260d`、`79a74ed6`、`bce59249`、`3f7bd0b5`、`9de4d662`。

用 [Tomás Laulhé 的 CC0 RobotExpressive（Don McCurdy 转换）](https://github.com/mrdoob/three.js/blob/6d66eb5ce55167d65df7bdc71adde915581e47dc/examples/models/gltf/RobotExpressive/README.md) 双手的 1,108 个顶点，分别保留作者权重（最多 4 个影响）、对同一真实网格重新计算热扩散权重（最多 12 个）。4 段作者动作各取 3 个姿态。在非单位缩放、平移、反射和剪切的呈现根下，Mesa llvmpipe 的真实 GLES3 变换反馈回读了 **159,552** 个三维顶点，另有交换调色板、重复逆绑定、丢失渲染根、独立局部点负对照。2/4/8 档上传的权重为归一化字节，索引为无符号字节，shader 直接使用这两条顶点流。实测 GPU 对同精度 CPU 的最大三维误差 <0.000003 根空间单位；两表示差 <0.000002。反例重复逆绑定偏差 2.82–3.06、漏根逆矩阵偏差 4.36–4.65。不能用漂亮截图替代这些读回。

**取舍**：在测过的 12 个姿态内，误差预算 0.01 时，作者双手均能选 4 影响，扩散右手选 8、扩散左手须回退 CPU 全权重。预算不是其他动作的保证。标量双四元数统一半球，拒绝对非刚性缩放、反射走刚体路径；该可选路径并非在 GPU 上实测的线性蒙皮。

[数据和每项预算](../reports/v1.0.1/host/skin3d/report.json) · [同一姿态的误差热图](../reports/v1.0.1/host/skin3d/influence-error.webp)。单位是呈现根空间，不是像素；未跑手机硬件、能耗或原厂图形后端。

## T03：起点、终点都不相交，也不代表没穿过

两个胳膊形状沿线性轨迹交换位置。旧版端点和逐面定向门禁均为绿，但独立 GEOS 在途中检出正面积相交。现在先做 swept AABB 粗筛，再将两三角形的 18 个“边与对方顶点”的定向写为二次式；根之间符号不变，在每个开区间内检查严格分离轴。只接触一条边不算穿插。共享边在两面保持正定向的前提下天然分离；共享一点不跳过。仅显式分属不同语义层才允许正面积重叠。同层拒绝后会缩步，并如实报告锚点残差，不用“安全”冒充“达到目标”。

- 双臂交叉从 t=0.32 开始，新结果最多走 1/4 步，锚点仍差 8.25，明确暂未到位。
- 细小目标在 128 个等距样本之间穿过，128/128 帧都看不到。分析得到 t=0.031175 开始，GEOS 核实见证帧相交面积 0.000078125；保守步长是 1/64。
- 112 组独立随机仿射运动，56 阳性、56 阴性，各自用 513 个时点和独立 GEOS 复核；原六种围巾解法 × 3 种拖动的 18 个步长均未改变。
- 可缓存的简单凹笼 MVC 保留负权。6 个 U 型轮廓探针最小权重 −0.04309；仿射再现误差 1.78e−15，错误裁掉负权后偏差 0.17363。凹区外、边界、重合、自交、反向目标分别处理。笼有效并不意味着内网格有效，仍要走步长门禁。

[数据与见证区间](../reports/v1.0.1/host/swept-faces/report.json) · [轨迹示意](../reports/v1.0.1/host/swept-faces/timeline.webp)。浮点、直线顶点轨迹、二维正定向有效网格；不是任意曲线运动、3D 碰撞、精确算术或通用 SLIM。

## 复跑

```sh
python -m unittest tests.test_skin3d tests.test_planar_deform tests.test_simple_cage tests.test_swept_faces
python -m tools.swept_case --out out/swept-faces
python -m tools.deform_portfolio --out out/deform-regression
# 额外依赖：PyOpenGL、可用 EGL/GLES3；使用已固定哈希的授权 GLB。
EGL_PLATFORM=surfaceless python -m tools.real_skin_feedback --asset out/real-motion/RobotExpressive.glb --out out/skin3d
```
