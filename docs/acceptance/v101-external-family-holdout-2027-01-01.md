# T01 / T08：新来源的冻结预测和失败证据（未签）
## 输入版本
候选运行时 `09f4c668559d2838becbd29f951f19697c9b06bf`。源资产与答案独立保管，预测器仅获取匿名网格或原始 RGB 和首次可见查询点。以下是真实外部留出试验，**不是独立人员签收**。同一实现者完成操作；揭盲后归入开发诊断，禁止重复使用作未看过的验收集。本提交不包含外部原件、未来标签、真实视频或保护的音频。

| 外部来源 | 固定提交/文件标识 | 许可与用途 |
|---|---|---|
| [AGChow 机器人](https://github.com/AGChow/3D-Godot-Robot-Platformer-Character/blob/fecf5b23e825cabedb9a6c9872d03ee57b5fdd61/3DGodotRobot.glb) | Git blob ea3bfaa232d2ed886c95edb0e9fb7c0b5129b99c；6072三角/25骨 | AGChow, [CC0 1.0](https://github.com/AGChow/3D-Godot-Robot-Platformer-Character/blob/fecf5b23e825cabedb9a6c9872d03ee57b5fdd61/LICENSE)；已确认字节 |
| [GDQuest Mannequiny](https://github.com/gdquest-demos/godot-3d-mannequin/blob/d48a4fdb49a3930f38cdbeb854cf5be3ae4b6b2a/godot/assets/3d/mannequiny/mannequiny-0.3.0.glb) | Git blob 09030cadd8bdc8db42eb78aa9bd95017cef3a986；13932三角/45骨 | GDQuest, Luciano Muñoz and contributors, [CC BY 4.0](https://github.com/gdquest-demos/godot-3d-mannequin/blob/d48a4fdb49a3930f38cdbeb854cf5be3ae4b6b2a/LICENSE)，仅分析 |
| [Ai2 RoboTrack-Bench 2026-11-23](https://huggingface.co/datasets/allenai/RoboTrack-Bench) | revision bc0dc38cafc0737505c42592401efa342c3f4fa5；DROID clip 1_19824535 / 2_19824535，在看未来标签前按首两个不同 episode 固定；RGB-only 1280×720 15Hz 415/360帧 | Shao 等，[RoboTrack](https://allenai.org/blog/robotrack)；DROID 源视频按 License 节 CC-BY-4.0（Attribution 节写 MIT，采用更保守 CC-BY），人工标注 ODC-BY；本次只做离线工程/教育评价，未复制公开原件，不取 Ego-Exo4D。 |
| [MPI Sintel](https://sintel.is.tue.mpg.de/license) | 未下载 | NC/禁止再分发，不纳入可商业复用范围 |
| [Blender Studio Dog](https://studio.blender.org/characters/dog/v1/) | 待授权实际文件 | 官方介绍称 CC-BY，但下载条件和可分离 deform 骨未核验；不绕过账户/订阅 |
| [TAP-Vid DAVIS](https://github.com/google-deepmind/tapnet/blob/main/tapnet/tapvid/README.md) | 未下载 | 官方数据格式 pickle 及多来源视频，未确认逐 clip 授权，不运行未知反序列化。 |
| [Spring benchmark](https://darus.uni-stuttgart.de/dataset.xhtml?persistentId=doi%3A10.18419%2FDARUS-3376) | 未下载 | CC BY 4.0，外部渲染而非真实拍摄，可作后续光流留出；整包大，本轮不下载。 |

## T01：14骨的减枝对照
原模型副本只用 Three.js 0.186.0 的现有 GLTFLoader 网格入口输出 triangle soup，作者骨树单存，确保预测不读名字/权重/父级/骨位置。Y-up 源默认姿势，不强行旋回 T pose。初始 A/T 和已有 measured/cartoon 都在阅读作者骨真值前冻结，资产族从未参与原算法开发。之后按作者语义命名、父子路径减枝（不做最近点匹配）选择14个关节和13条空间骨边；以包围盒对角线 PCK@.05，两个端点都正确且有向边匹配才计空间 F1。

| 原件 | A、T、历史 measured | 历史 cartoon（仅候选） | 结论 |
|---|---|---|---|
| AGChow | 都主动拒判（轮廓多重、不可信肢体接合） | CANDIDATE，9/14 点、6/13 空间边，F1=.461538 | 目标 .90 未达；大头躯干和分离机械部件，不能因为腕/腿两侧对称就承诺自动正确 |
| Mannequiny | 都主动拒判（两腿无法连续分离） | REVIEW，1/14 点、0/13 边，F1=0 | 默认已不对称运动 pose，拒判不是标准A/T失败；强行固定比例严重失真 |

冻结 A/T SHA: AGChow 517d0475cbca62c70920b4f8cf009e59e8dec010d278d09ead13823cdae9d097；Mannequiny f2d8458122cef3e6b2d1eb228cb4b72ef34a33e73451bf5686522b736257e9b7；历史预测 9caa7be3cd67d45a962d824468af687e4338a171c23fa7067180f6399a41f0e5 / f69872f7632ac7cbd28d5a28cf56b4e01c15d4393cfc1c04544774a71d74373b。不能替代上一轮同族 154/154、99/99 的局部结果，也不能提升跨族结论。原图和预测叠加已目视核对。新的资产选择规则不读标签，路由为 A/T；历史比例只是诊断。

## T08：真实遮挡的负结果
两段 RGB MP4 经 ffprobe 确认没有音频流。标签和视频按源修订 SHA 256 校验。原预测进程只读 query-only 输入，8点分别启动单独 tracker、不分享其他点，逐帧输出 null 或坐标；冻结后另读未来标签计算可见率/误报/空间误差。未调阈值。

| 原始视频 / 标签 SHA256 | 冻结预测 SHA256 |
|---|---|
| 1_19824535: 1cf182e79b8cf0c74e0f84e45248340f616e4c64fddd5a5d630c77dd436ddbf5 / bbde7d4909e82ea4ced54a3b6d340c4d2dc941c80a07e9fe8280b082e3592ace | 63f091866eb71ad71805a190bb89644e4fd1eaf894949279f8aba96957bb2a69 |
| 2_19824535: 8f211c13326642d76e77841a54df33131bd2f8d40c6a8d92b84cfdd46dc81ed7 / dea7d096d41b29610851cb78d00c1570b2271dbb1fe55fff31878a246ee9400a | 05b3e3dba092d3da040d8f51ebd2655230194bd9895eed7f6716c3ecb1df21a4 |

| clip | GT 可见/遮挡 | 旧可见命中/遮挡错误 | identity 可见命中/遮挡错误 | 旧 → 新 P95（原生px，条件可见） | 旧→ 新 AJ |
|---|---:|---:|---:|---:|---:|
| 1 | 1194/424 | 54/12 | 2/0 | 11.47→23.39 | .033208→.000837 |
| 2 | 1002/392 | 97/3 | 88/0 | 183.28→2.95 | .085506→.086529 |
| 合计 | 2196/816 | 151/15 | 90/0 | 不直接合并条件样本 | 不以零误报代替覆盖 |

AJ 使用 256×256坐标 1/2/4/8/16px 阈值均值，原生误差只含预测可见且真值可见点，不能与上个无噪声闭环 RMSE 混淆。真实发生14次遮挡后的可见恢复，两旧实现均未成功识别任何一次；拒识2个低纹理查询。固定三帧图对照显示大多数帧长期丢失，不是数据未读到。适用范围为室内真实操作 RGB，不代表所有视频或 3D 真值，数据作者的人工标注不代替独立签收。T08 **PARTIAL**。

## 可复跑入口
原件持有人自行获取上述固定原始文件，确认许可及摘要。与实施者隔离的保管人先运行现有 `node tools/extract-quadruped-surface.mjs MODEL.glb THREE_DIRECTORY STAGE_A`，隔离 `authored-pivots.score-only.json`；只给预测器网格。隔离 DROID 未来标签。实际执行方式已整理为：

```sh
python -m tools.external_asset_holdout rig unlabeled-surface.json --out frozen-rig.json
python -m tools.external_asset_holdout score-rig frozen-rig.json authored-pivots.score-only.json --asset AGChow --out rig-score.json
python -m tools.external_asset_holdout queries point_tracks.npz --clip CLIP --out query-only.json
python -m tools.external_asset_holdout video video.mp4 query-only.json --out frozen-track.json
python -m tools.external_asset_holdout score-video frozen-track.json point_tracks.npz --out score.json
```

严格先查询提取和预测阶段、冻结输出/源码哈希，再由独立保管人执行评分；不可把完整标签目录交给预测者。本报告两组初始散列来自现场原始预测记录（归档原件保留）；复跑工具 JSON 排版可能不同，比较结构与实际坐标。环境：Python3.12.16、NumPy2.6.0/OpenCV5.1.0.95/Pillow13/SciPy1.17/Three0.186；不是上次 3.14 清洁 CI 跑的签收版本。这个附加诊断不改变 CI 或发布门禁。

## 第三作者的清晰人形：Orange Juice Games
[原作者 CC0 声明](https://orange-juice-games.itch.io/male-base-mesh)，[镜像原始 GLB](https://github.com/BoQsc/Godot-3D-Male-Base-Mesh/blob/e7807327a8ebcc637831995a231dae701b6d4f56/Original/male_base_mesh.glb)，固定 blob d479680210d4192d880580786d899a80cdd4ff56（93936B，1804三角/56作者骨）。原文件 Y-up/横向沿Z，源介绍说T pose，但实际骨绑定是双臂斜下的A pose；未读取标签前根据三角 soup 横向宽度明确右手坐标旋转 (-Z,Y,X)，保留原始非规范姿势不改文件。原预测 99201e42584280e05c261077568b5df958326241cee1023d419c9109b4466b73，规范后预测 9f149f9aab5dd824fca45f0bba7c376e160edb975a57c1cb6753a19cf526ff5a。两套冻结后才按原作者骨名称及层级解开标签。

原A/T/历史 measured对未规范轴均拒绝；规范后A/T拒绝，历史 measured 13/14关节（PCK=.928571）、13/13有向拓扑正确，但仅9/13空间边（F1=.692308, chest 锚点误差0.07336 × AABB对角线，使四条相邻边失分）。固定 cartoon 仅2/14、0/13，不可作为默认。这是清晰可见人形的真实独立样本，标签已暴露，不用胸部实测调整之后再报独立验证。评分器的 `--asset OrangeJuice --canonical-yaw` 表示同一个已冻结的坐标旋转，只作用于标签的评分坐标，不把标签提供给预测器。仍需不同新作者检验真实关节和空间边。

T08 新增连续外观的候选，真实混合收益和退步见[新记录](../continuous-appearance-audit-2027-01-01.md)；非默认，正式仍 PARTIAL。

仍需新的独立开发样本改进跨族几何与持续视觉跟踪、并由不同来源再盲验；T11/T17/T19/T22 仍需[两台物理设备预检](v101-device-preflight-2027-01-01.md)、真人录音及真正独立评审。已有门禁保持，不提前合入。
