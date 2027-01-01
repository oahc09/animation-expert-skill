# 第三方实际角色：面部通道与可见网格 · 2027-01-01

项目自己的 FaceMixer 及 VRM 1 morph/bone 适配路径驱动了 pixiv 的已绑定角色。与官方运行时同相机、同材质、同灯光对比，17 个状态、每幅 360×320，**逐像素 RGB 相同**。这证明本样本与已声明功能，不是全部 VRM 或所有角色的认证。

## 从输入到图像

1. `adapters/web/face.ts` 的 FaceMixer 接收有角色 ID 的原始 AU，处理输入镜像、通道校准、缺失和时间状态。预览镜像不改变角色左右。
2. [独立适配器](../adapters/web/vrm-face.mjs) 的 `faceMixerChannels` 把项目表情映射到此角色的 blinkLeft/right、happy、aa/ou 与 gaze；这是本项目的映射选择，并非 VRM 规定“笑必然等于 happy”。`expressionFrame` 解析角色自身的 morph 绑定、二值阈值和按区 block/blend 的规则。禁止默默略过材质/纹理表情。
3. 注视先按内外和上下各自的范围饱和。在当前 +Z 向前约定中，归一化旋转为绕 Y 的 yaw 乘绕 X 的 pitch。对原骨，世界中这段增量必须以**父静止世界坐标系**转换到局部后再作用于眼睛的静止局部旋转。两条候选路径不调用官方 expression/update 或 lookAt/applyYawPitch；只有参照路径调用它们。
4. 同一 Three.js renderer 渲染真实 MToon 皮肤、眼白、虹膜和口腔等部分。逐个比较 authored morph、两眼原骨四元数和七个实际皮肤化表面的 4,106 顶点，另渲染关闭指定部件的版本找出真正可见的口腔/虹膜像素。

[17 帧效果](../reports/v1.0.1/host/vrm-face/face.webp) · [官方 / 漏实现 / 独立实现](../reports/v1.0.1/host/vrm-face/ablation.webp) · [逐状态原始测量](../reports/v1.0.1/host/vrm-face/report.json)。

| 状态 | 朴素实现错像素 | 修正后 | 另外核对 |
|---|---:|---:|---|
| 开心叠眨眼、元音 | 8,864 | 0 | 原件先限制受影响区域，再加各个目标的贡献 |
| 悲伤、元音和右眼 | 1,038 | 0 | 闭眼与口形可受不同规则影响 |
| 开心+惊讶+噘嘴+双眼闭合 | 9,221 | 0 | 单纯相加会产生源人物没有的表情 |
| 左向/右向极限注视 | 5,461 / 5,016 | 0 / 0 | 忽略原眼骨朝向会让眼睛停在中性位置 |
| 朗读形状叠注视 | 5,305 | 0 | 手工通道回放，不是真人录音 |
| 单眨 / 双闭 / 回到中性 | 0 | 0 | 单眨只压掉对应虹膜的可见贡献；双闭为 0，恢复为原图 |

原眼四元数分量最大偏差 ≤2.23e−16，世界顶点欧氏距离最大 6.68e−16 m。中性时两侧可见虹膜分别 2,215 和 2,221 像素；角色左眼闭合后画面右侧为 0、左侧仍 2,215，另一侧相反。七对固定上下唇缘从中性 0.333–0.406 mm 打开到 aa 的 13.907–18.020 mm；当前 17 个离散状态未发生此七对上下颠倒。口腔材质的可见贡献从中性 105 像素增加到 aa 的 2,174 像素。它们是对这套角色、视角和离散动作的实测，**不是**任意姿态全表面连续碰撞证明。量产测试应另查极端组合和其它拓扑。

## 输入、授权、复现
- [官方源角色，固定提交](https://github.com/pixiv/three-vrm/blob/d381848d37a6342b9e4b0c1dc94a91e0d0b95648/packages/three-vrm/examples/models/VRM1_Constraint_Twist_Sample.vrm)，(c) 2022 pixiv Inc.，原件 10,776,032 字节，SHA-256 `12c2b97e95e700783a6a550dc0eee2d7880aeedccef9ae67bc4c5a2f0f2631a2`。以原件 VRMC_vrm.meta 读取的 [VRM Public License 1.0](https://vrm.dev/licenses/1.0/) 为准：everyone、corporation、允许再分发和修改。本库只存测试代码、报告、署名的实测图；没有再发布模型或其贴图。
- [VRM 1.0 规范固定提交](https://github.com/vrm-c/vrm-specification/tree/94e82dd346fa6cf0337c4421728640e5252dd38e/specification/VRMC_vrm-1.0)；参照运行时使用 [@pixiv/three-vrm 3.7.0](https://www.npmjs.com/package/@pixiv/three-vrm/v/3.7.0) 和 [Three.js 0.186.0](https://www.npmjs.com/package/three/v/0.186.0)。项目运行时没有新增第三方依赖。
- 先按仓库说明准备 Web 构建及 Python/Playwright；额外比较环境仅在外部目录按发布锁安装，Chrome 保持正常进程沙箱。无外部模型、浏览器或审阅许可时，不把旧截图当作本机运行。

```sh
npm run build --prefix adapters/web
node adapters/web/check-vrm-face.mjs
# 在工作树之外的空目录复制以下两个文件；不要把模型或 node_modules 提交
cp fixtures/verification/vrm-reference/package*.json "$VRM_DEPS/"
npm ci --ignore-scripts --prefix "$VRM_DEPS"
python -m tools.vrm_face_case --asset "$MODEL" --deps "$VRM_DEPS/node_modules" --chrome "$CHROME" --out out/vrm-face-new
```

独立手工/盲审、实体显示器、真人输入和多姿态连续唇部碰撞没有签收。当前 profile 不含 VRM 材质或纹理绑定、VRM 0 向前轴转换、表情型注视；不能将它们当成功能通过。
