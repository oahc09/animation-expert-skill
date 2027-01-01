---
name: animation-expert-skill
description: 解释、选型、实现、诊断、反推或验证实时动画，适用于帧动画、2D 和 3D 骨骼、曲线与互动控制。纯渲染 API、普通视频剪辑或静态图像处理不触发。
license: MIT
compatibility: Python 3.10+ for routing and diagnosis. Numerical tools require requirements.txt. Full development uses CMake, C++17, Node.js, FFmpeg, JDK 17 and Android SDK/NDK as applicable.
allowed-tools: Read Bash
metadata:
  author: animation-expert-skill contributors
  version: "1.0.0"
  last-updated: "2027-01-01"
  keywords: real-time animation, frame animation, skeletal animation, IK, motion analysis, 动画诊断, 步态, 蒙皮
  description_en: Explain, select, implement, diagnose, reconstruct or verify real-time animation. Use for frame sequences, 2D and 3D rigs, curves and interactive motion.
  description_zh: 解释、选型、实现、诊断、反推或验证实时动画，适用于帧动画、2D 和 3D 骨骼、曲线与互动控制。纯渲染 API、普通视频剪辑或静态图像处理不触发。
---

# 实时动画专家

先读输入中的平台、素材、时长、刷新率、预算、互动、变更限制和目标效果。只补问会改变结论的缺项。设备未知时给符号预算。缺少绑定姿态时列出缺项，停止给出确定的重定向结果。

用 `python animctl route "问题"` 初筛意图，再根据上下文选择。按 [主题索引](index/topics.json) 读取相关知识卡。尚未收录的主题查 [计划书](docs/animation-expert-skill_v1.0.0_Development_Plan_2026-12-28.md) 第 4 节，标明设计状态。按 [来源锁](sources/lock.json) 中的 commit、path 和 lines 定位原文。REVIEW 或 BLOCKED 先复核，Spine 仅限研究。

- explain 用一个有单位的手算样例说明原理和退化输入。
- select 先排除不满足预算、素材、授权或交互需求的方案，再比较可编辑性与实测成本。
- implement 给可复现的最小输入和运行命令，保留 CPU 比较路径。
- diagnose 找到首个异常时刻，依次核对输入、时钟、采样、混合、FK/IK、形变、GPU 和合成。一次只改变一个因素。
- reconstruct 只使用已授权片段。按时间戳拟合并留出完整片段验证，遮挡和单帧不足以下唯一结论。
- verify 分列静态核对、CPU、真机与人工证据，缺必要证据用 BLOCKED。禁止把建议阈值写成实测值。

依次输出结论、约束、候选比较、算法与源码、验证命令、风险、尚缺证据。纯渲染问题只交接数据格式和同步需求。

## 可执行入口

用 `python animctl doctor --check sources,toolchain,assets` 复核固定来源、构建前置条件和已登记资源。分发前查 [依赖与许可清单](licenses/README.md)，按实际构建核对 APK 内的声明。

需要数值与图像工具时，在项目虚拟环境安装 `requirements.txt`。入口会优先使用 `out/venv`。从项目根目录执行。

- [选型与诊断](knowledge/decision/README.md) 可用 `python animctl select fixtures/selection.json` 或 `python animctl diagnose frame "具体异常"`。领域可选 frame、2d、3d。匹配分数只用于安排验证顺序。
- [反推](knowledge/reconstruction/README.md) 使用 `python animctl reconstruct subject.json --out out/track`。检查授权来源、时间戳、留出段和遮挡标记。
- [动作打磨](knowledge/polish/README.md) 用于起跳发飘、触地生硬、耳朵和衣物同步僵直。先找触发、离地、触地帧，再调整预备、重心和跟随。小羊示例运行 `python animctl polish`，保留原回放用于同屏比较。
- [表情、毛发、步态与环境交互](knowledge/studio/README.md) 使用 `python animctl studio --case B` 观察眼神、风场和落地反馈，使用 `--case C` 对比不同腿长的走跑切换。跟随镜头下按世界坐标测脚滑，分开核对动作和事件。
- [四个综合案例与签收](cases/README.md) 使用 `python animctl replay --case all --seed 42`。本机回放与独立真值、真机测量分开记录。
- [验证](knowledge/verification/README.md) 使用 `python animctl verify --case all`。先用 `python animctl capture` 在专用 Android 设备采集 D，再运行 `python animctl benchmark --target android`。真机或呈现时间缺失时保留 BLOCKED。

## v1.0.1 候选能力

输入是 Spine 或 DragonBones JSON 时，先问清源版本、用途和是否只有 setup pose。使用 `animctl import-check` 输出字段覆盖，不支持的字段不能以默认值掩盖。分层角色先用 `inspect-mask`/ `propose-rig` 说明哪些父子关系来自作者；只有轮廓时使用 `--input-mask`，列出孔、孤岛和短支，不能从中直接认定膝盖或骨树。近邻两肢串扰先比图距离与 BBW；极姿折面再看 ARAP、面积符号与固定区域漂移。遇到换装抽动，先区分附件 ID、FFD owner、拓扑和显示名，才考虑平滑或改动作。具体输入、阈值和未验边界见 [v1.0.1 证据表](docs/v1.0.1-implementation-status-2027-01-01.md)。

### v1.0.1 候选：按证据边界定位能力

`python animctl capability "换装后围巾错位" --limit 4` 会列出优先检查的假设、可以推翻它的实验、已跑的证据边界及回退办法。需要端侧或功耗预算时分别用 `--scope physical` 或 `--budget-ms 8`；无同条件证据时返回 `UNVERIFIED`。能力查询不等价于验收，111 张三类知识卡也不等于 111 道独立盲题。来源清单是研究引用，不授权复制第三方运行时或资产。
