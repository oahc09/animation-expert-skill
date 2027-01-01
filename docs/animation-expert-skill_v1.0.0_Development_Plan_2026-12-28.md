# animation-expert-skill v1.0.0 开发任务计划书

2026-12-28 修订 · 面向移动端实时图形、互动主题、系统 UI 与跨平台引擎 · 状态为待实施

## 1. 交付目标与取舍

给定一组帧、一套骨骼、一段动作描述或一次异常记录，技能应能检查输入、选择算法、解释源码依据、输出最小复现、计算误差并建议下一步。首版以**帧动画、2D 骨骼、3D 骨骼**为三条必过主线。用同一个互动角色验证三者与曲线、物理、状态切换的组合能力。

本文件交付调研与开发计划。已静态查阅的文件列于第 8 节。文中的接口、路径、阈值、工期口径和用例是拟定设计，尚无本项目运行数据。各模块独立于 MAGE、CocosAirJS，集成走薄适配层。

|深度|v1.0.0 必交范围|明确边界|
|---|---|---|
|A 生产问题验证|时间、帧合成、曲线、骨架、蒙皮、混合、状态、移动端基准、诊断|交付可编译参考内核、可运行样例和真机证据|
|B 算法验证|重定向、形变、矢量、弹簧、XPBD、烘焙、压缩、运动反推|每项交付一个限定输入的可执行实验及负例|
|C 知识与选型|DQS、FABRIK、Motion Matching、VAT、群体动画、动作生成、完整 AE/Rive 导入|交付原理卡、适用条件、成本模型和验证设计，不宣称运行支持|

**首版结束条件**为 A、B 全通过，C 卡片通过评审，独立干净环境可复跑。CPU 构建仅供内部验证，缺真机证据时不得发布。优先 C++17 参考内核、Android Java/JNI + GLES 3.0、TypeScript 对照播放器。Vulkan、Metal、D3D12、WebGPU 只约定数据接口。

## 2. 知识树与学习顺序

每个叶节点登记唯一 topic_id、先修项、概念、公式与单位、退化输入、实现位置、测试、反例和来源。下表左到右表示知识向工程转化的顺序。跨分支用引用连接，避免重复维护。

|一级领域|二级与三级知识|必须能解释的问题|模块|
|---|---|---|---|
|动画表现|预备、挤压拉伸、弧线、节奏、跟随、重叠、夸张、姿态可读性|怎样用重心、停顿与相位差表现重量|M04、M14|
|数学与几何|仿射、齐次坐标、逆矩阵、TRS、剪切、反射、四元数、对偶四元数|镜像后为何弯曲方向反了|M05–09|
|数值与信号|误差传播、采样、混叠、滤波、积分、约束稳定性|高刷下为何仍有抖动|M01、M13–14|
|时间与事件|单调时钟、循环、倒播、变速、暂停、拖动、同步标记|跨多圈如何保证事件语义|M01、M10|
|栅格帧|图集、裁边、轴心、GIF/APNG/WebP、局部更新、色彩、透明度|跳帧为何残影|M02–03|
|曲线与矢量|Tween、Bezier、Hermite、B 样条、弧长、描边、遮罩、路径拓扑|为何时间相同速度不同|M04、M12|
|骨架与绑定|局部与全局姿态、插槽、换装、IK、权重、网格、逆绑定|贴图正确而关节错位如何查|M05–09|
|动作系统|Pose、分层、遮罩、加法、混合树、状态机、Root Motion、重定向|转身时脚滑如何量化|M09–11|
|形变与仿真|Morph、FFD、弹簧、PBD/XPBD、布料、毛发、碰撞|何时只用解析弹簧|M12–14|
|实时特效|材质参数、粒子、噪声场、顶点位移、风场、GPU 实例化|如何同步角色与环境|M14–15|
|资源与执行|glTF、轨道压缩、烘焙、缓存、多线程、LOD、生命周期|怎样用内存换取计算成本|M06、M15–17|
|观测与重建|轨迹跟踪、参数拟合、时间对齐、逐帧差异、感知评估|观测能否区分两种算法|M18–19|
|专家系统|需求澄清、条件路由、来源追溯、回归、失败复盘|证据不足时如何给出可验证的建议|M00、M20–21|

学习顺序为 M01 → M02/M04 → M05/M06 → M07/M08 → M09/M10 → 综合案例。先让同一输入在 CPU 上产生正确结果，再引入缓存、并行、GPU。每次优化保留关闭开关和基线。

## 3. 技能包组织与运行契约

### 3.1 建议目录

|路径|内容与责任|
|---|---|
|`SKILL.md`|触发场景、反例、工作流、最少输入、输出模板、验证等级。只装载入口索引|
|`index/topics.json`、`routes/*.yaml`|知识依赖图与可解释选择规则，按任务读取相关卡片|
|`knowledge/<topic>/`、`sources/lock.json`|理论、源码笔记、公式、许可证、快照、术语别名|
|`schemas/`、`fixtures/`|描述格式、生成器、手算真值、错误样本、授权记录|
|`reference/cpp/`、`adapters/android/`、`adapters/web/`|纯 CPU 核心、Java 生命周期与 GLES 样例、TS 对照|
|`labs/Mxx/`、`cases/`|专项实验、组合场景、故障注入、预期诊断|
|`tools/animctl/`、`tests/`、`reports/`|统一命令、自动断言、可追溯报告。大文件只在报告中索引|

入口支持 explain、select、implement、diagnose、reconstruct、verify 六种意图。先从输入提取目标平台、素材类型、时长、刷新率、预算、互动方式、变更限制和目标效果。缺设备信息可先给符号预算，缺绑定姿态时停止输出确定的重定向结果。纯渲染 API 问题只传递格式与同步需求给相应渲染技能。

### 3.2 共用数据结构

- Clip 使用 int64 微秒时间，JSON 中用十进制字符串传输，TS 读作 BigInt。track 存 target、property、interpolation、times、values、可选 in/out tangents。导入后检查严格递增，量化撞键报错并指出原索引。
- Frame 保存 rect、sourceSize、trimOffset、pivot、durationUs、blend、dispose、alphaMode、colorSpace、atlasRotation。像素坐标左上原点，明确 pivot 相对未裁切原图。
- Rig 保存 stableId、parent、restLocal、inverseBind、slot、constraint、jointMap。统一列向量、右手、米、弧度、四元数 xyzw。2D 画布 Y 向下只在适配边界转换。保留源坐标说明与逆变换。
- Pose 为连续 TRS 数组。Clip 与 Rig 只读共享，采样游标、弹簧状态、事件队列属于实例。RenderPacket 持有资源代次、矩阵区间、纹理句柄和只读绘制指令。
- Trace 记录输入时刻、映射时刻、循环序号、事件、过渡理由、约束结果、矩阵、上传字节、耗时和失败原因。所有报告绑定版本、设备、输入哈希、随机种子与命令。

### 3.3 单次更新顺序

1. 读单调时间和带时间戳输入，处理暂停、跳转、速度变更，生成有方向的时间区间。
2. 评估状态机，分层采样局部姿态，提取根位移并只应用一次。收集事件，延至本轮完成后派发。
3. 混合局部姿态，做 FK，按依赖求解 IK 和次级运动，更新受影响子树。顶点按约定先 Morph 再蒙皮。
4. 冻结渲染快照并交接 GPU，在渲染完成后回收旧资源。脚本回调产生的操作进入下一轮。
5. 对纯轨道允许任意时刻直接求值。对弹簧、事件和状态机，从检查点恢复后重放输入。回放必须保存随机状态、速度和约束乘子所需状态。

## 4. 模块任务单

每张任务单均需提交知识卡、实现或规则、正负样本、自动断言及报告。下列编号 S 对应第 8 节原文件，列出的产物位于对应模块目录。依赖为开工前置项，测试基础设施 M19 可先交付空载框架。

### M00 技能入口与证据索引

**依赖**　无　　**参考源码**　S01、S03、S24

**实施**　从实际问题提取意图和缺失项，索引按主题、算法、平台三级过滤。为源码登记仓库、commit、路径、符号、blob、许可、阅读结论及失效检测。

**交付**　SKILL.md、topics.json、source-lock、查重与断链检查器。

**验收**　六类意图各 5 例，至少 28/30 路由正确。10 个无关问题不触发。模拟文件漂移必须标为待复核。

### M01 时钟、采样与事件

**依赖**　M00　　**参考源码**　S01、S07

**实施**　拆开逻辑时间和展示时间。循环用 floor 除法和非负余数，往返用周期 2D 的三角映射。前进取 (a,b]，倒退取 [b,a)，零点事件仅归下一圈，seek 默认静默。超长跨越用区间计数，保留事件总数并显式报告合并。

**交付**　Clock、Timeline、EventCursor、clock_vectors.json。

**验收**　D=100ms，事件 20/80ms，从 10 到 250 依次命中 20、80、120、180、220，反向顺序相反。暂停无事件，D=0 拒绝。模拟 1 小时 60/90/120Hz，使用同一终点时间戳时结果一致。

### M02 序列帧与图集

**依赖**　M01　　**参考源码**　S01、S07

**实施**　定长按 floor(t·fps) 取样，变长建累计结束时间表，用 upper_bound 得帧。先还原旋转和裁切，再按原始轴心定位。循环、单播和往返分开定义末端。

**交付**　FrameSampler、atlas_inspect、带锚点的测试图集。

**验收**　帧长 40/80/30ms，查询 0/39/40/119/120/149/150ms，循环期望 0/0/1/1/2/2/0。单播 150ms 停 2。裁边和旋转后锚点偏差 ≤0.5px。

### M03 动图合成、流式解码与缓存

**依赖**　M02　　**参考源码**　S02

**实施**　首版接动画 WebP 和独立 PNG，GIF/APNG 提供处置语义对照卡与合成模拟。区分覆盖、源上混合、保留、清背景、恢复先前。缓存处置后画布及下一帧索引，随机访问从最近检查点重放。后台解码按代次取消过期上传。

**交付**　CanvasCompositor、WebPAdapter、CachePlanner、内存账本。

**验收**　四象限透明测试逐帧对照顺序解码，随机 seek 100 次展示态一致。手算 2×2 恢复先前样本逐像素相等。极小预算给出最低需求或拒绝，连续换资源不展示旧帧。

### M04 属性曲线、空间路径与动作表现

**依赖**　M01　　**参考源码**　S09、S17

**实施**　分离段选择、时间重映射和属性插值。Bezier 时间曲线先求 x(u)=t，再取 y(u)，牛顿失败退二分。空间路径自适应细分生成弧长表。制作同一跳跃的匀速、预备、落地缓冲三版。

**交付**　CurveSampler、ArcLengthLUT、曲线与速度图、动作评审表。

**验收**　线性和端点误差 ≤1e-6。控制点 (0.42,0),(0.58,1) 在 t=0.5 得 0.5。非退化圆弧匀速样本等时段弧长偏差 ≤1%。预备版记录反向位移和落地峰值。

### M05 2D 骨骼、插槽与换装

**依赖**　M04　　**参考源码**　S12、S13、S24

**实施**　定义自有 JSON，拓扑排序骨架和约束，缓存世界仿射矩阵。按 slot 顺序生成绘制列表。区分无权重顶点替代坐标和有权重局部偏移。换装只换 attachment，保留动作相位。

**交付**　Rig2D、SlotResolver、Mesh2D、骨骼和权重调试层。

**验收**　父骨矩阵 T·R 对局部点先旋转 90° 再平移 (10,20)，子点 (3,0) 得 (10,23)。镜像、换装、隐藏、双骨变形共 4 组通过。循环依赖打印完整链。

### M06 3D 资产导入与姿态采样

**依赖**　M04　　**参考源码**　S03、S06、S17

**实施**　用成熟 glTF 读取器解析 2.0 的 skin、节点和动画通道，校验 accessor、stride、joint 索引和可选逆绑定。STEP、LINEAR、CUBICSPLINE 分派采样。缓存按实例和 clip 版本失效。

**交付**　GltfAdapter、PoseSampler、FK3D、双关节资产与导入诊断。

**验收**　缺逆绑定按规范单位矩阵处理。旋转 q 与 -q 在线性模式无跳转。2 秒样条通过第 5 节手算。随机跳转 1000 次和无缓存基线一致。越界或不支持的扩展有明确错误。

### M07 蒙皮与绑定空间

**依赖**　M05、M06　　**参考源码**　S08、S21、S14

**实施**　用 CPU 双精度标量做真值。先按骨索引匹配 inverseBind，再用网格逆变换回局部。权重异常分类处理，超过四影响保留全量 CPU 对照并输出截断误差。对照 LBS 扭转塌陷与 DQS 的刚体适用范围。

**交付**　SkinCPU、绑定调试器、影响权重热图、DQS 选型卡。

**验收**　标准绑定姿态还原原顶点。非单位网格、骨索引置换、双骨等权、镜像分别验证。零和权重拒绝，禁止 NaN。截断超过预算自动回 CPU。

### M08 IK、约束与退化输入

**依赖**　M05、M06　　**参考源码**　S05、S12

**实施**　两骨解析 IK 用余弦定理求夹角，极向量控制弯曲平面。处理目标过近、过远、极向量共线和零长度。约束后更新后代。补充 CCD 与 FABRIK 比较卡。

**交付**　TwoBoneIK、约束排序器、目标轨迹和残差图。

**验收**　骨长 3、4，目标距离 5 时肘角 90°，可达末端误差 ≤1e-4 单位。距离 9 时伸展 7、残差 2。连续穿越奇点时采用上一有效平面并记录退化。

### M09 混合、遮罩与加法层

**依赖**　M06　　**参考源码**　S04、S07

**实施**　逐骨计算有效权重，低于阈值补 rest pose。旋转统一半球后归一。由参考姿态计算增量层，明确局部右乘顺序。分开绝对层、叠加层和面部轨道。

**交付**　PoseMixer、逐骨权重表、上身挥手实验。

**验收**　0 和 10 按 1:3 混合得 7.5，零权重回 rest。遮罩外骨骼不变，增量权重 0 为恒等。相反符号四元数不产生零向量。

### M10 状态机、交互与中断

**依赖**　M01、M09　　**参考源码**　S10、S23、S07

**实施**　定义条件、优先级、退出窗口、过渡时长和可中断性。抢占从当前混合姿态继续，触发器消费一次。限制单次更新最多 16 次即时跳转并返回路径。

**交付**　GraphRunner、transition_trace.json、状态图检查器。

**验收**　待机→行走→奔跑途中插入点击，切换瞬间姿态保持连续。两个条件同帧命中按固定优先级。零时循环被拦截，零步刷新无重复触发。

### M11 根运动与重定向

**依赖**　M08、M09　　**参考源码**　S20、S06

**实施**　用源与目标 rest pose 建立关节局部基变换，映射旋转增量，按腿长比修正根平移。跨圈分段积累根变换，移除姿态中已消费的分量。足接触区间加 IK 校正。

**交付**　RetargetMap、RootDelta、双比例双足样例、足滑曲线。

**验收**　直线每圈前进 1m，0.9→1.2 圈得 0.3m。腿长比 1.2 的无锁足轨道前进 0.36m。平地可达锁足段最大漂移 ≤1cm。缺必要髋骨时停止并列出缺项。

### M12 矢量路径、Morph 与 FFD

**依赖**　M04、M07　　**参考源码**　S18、S14、S09

**实施**　同拓扑三次路径逐控制点插值，检查绕向和闭合起点。相对 Morph 加偏移，绝对 Morph 修正基形系数。实现双线性四控制点 FFD。记录遮罩与描边顺序。

**交付**　PathMorph、MeshMorph、FFD2D、三组形变图。

**验收**　矩形平移 10px 的中间形平移 5px。绝对目标 12、基形 10、权重 0.25 得 10.5。FFD 中心受单角位移的 1/4。拓扑不符报错并建议重采样。

### M13 弹簧与次级动力学

**依赖**　M01、M08　　**参考源码**　S11、S19

**实施**　单自由度采用解析弹簧，重定向目标保留速度。摆耳使用固定步长 XPBD 距离约束，步内累积乘子，每个新子步清零。外层插值仅用于显示。

**交付**　Spring1D、EarChain、步长扫描表。

**验收**　临界阻尼手算通过。30/60/120Hz 输入在相同时刻解一致。固定根 5 节链、重力 9.81、步长 1/120s、刚性距离约束 16 轮，10 秒最大相对伸长 ≤2%。长暂停不爆炸。

### M14 程序化动画与环境联动

**依赖**　M10、M13　　**参考源码**　S11、S23

**实施**　输入统一为时间、方向、强度、置信度，死区、滤波、滞回后驱动头部跟随、眨眼、呼吸、耳朵和风场。用固定种子生成粒子，材质时间与动作时钟对齐。

**交付**　InputReplay、行为参数表、风场与着色器示例。

**验收**　录制输入回放 10 次事件序列相同。传感器不可用时拖动可驱动等价风力，断流 500ms 启动回中。禁用次级层后基础动作不变。

### M15 GPU 蒙皮与烘焙

**依赖**　M07、M09　　**参考源码**　S15、S21、S08

**实施**　实现 GLES 3.0 四影响顶点着色器，对照 CPU。按设备上限选择 uniform 调色板或骨矩阵纹理，容量不足分批或回 CPU。烘焙局部 TRS 并按帧复采样，动态 IK 启用时切实时路径。

**交付**　SkinGPU、BakeClip、能力探测表、GPU 顶点回读样例。

**验收**　同输入 100 个时刻逐顶点比对。容量恰好和超 1 骨两组通过。切烘焙保留归一相位，事件不重发。无真机时只可标 CPU 通过。

### M16 删键、量化与动画 LOD

**依赖**　M06、M15　　**参考源码**　S22、S03

**实施**　分别压缩 TRS，试删中间键后同时测局部与末端误差。时间和位移量化记录范围，常量轨道单存。远景降采样，事件仍按逻辑时间执行。

**交付**　ClipOptimizer、误差与字节曲线、LOD 策略表。

**验收**　可压缩线性 101 键降至 2 键。对高频反例不强压。1m 骨链最大末端误差 ≤1mm，旋转 ≤0.1°。LOD 切换事件计数与全速相同。

### M17 Android 生命周期与并发

**依赖**　M03、M15　　**参考源码**　S02、S15

**实施**　Java 侧提交帧时间，JNI 批量传入输入。工作线程解码与采样，GL 线程消费不可变快照。用 generation 拒绝迟到结果，资源释放等待使用结束。处理 onPause、Surface 重建和内存压力。

**交付**　Android 样例、Perfetto 标记、资源计数器、TS 时钟对照。

**验收**　前后台 100 次、重建 20 次、切场景 100 次，无旧资源闪现或崩溃。销毁后在途任务归零，资源计数回基线。拒绝传感器权限仍可交互。

### M18 动画反推与参数拟合

**依赖**　M04、M13　　**参考源码**　S16、S11

**实施**　用带时间戳的已授权参考片段，金字塔 LK 跟踪特征，前后向误差过滤，拟合平移、尺度与旋转。比较缓动和弹簧模型，按完整留出片段评估。遮挡区间单独标记。

**交付**　TrackFit、候选参数 JSON、残差曲线与叠加视频。

**验收**　合成 1080p、200px 平移、纹理充分、无遮挡样本，留出段轨迹 RMSE ≤1px。纯色和全遮挡拒绝确定结论。重采样 30/60fps 后仍按时间戳比较。

### M19 数值、图像与性能验证

**依赖**　M00，最终接入 M17　　**参考源码**　S08、S21、S02

**实施**　先交标量与图像比较器，后接实际设备。对齐时间、相机、色彩与透明度。输出首个超差时刻、失败关节、热图和性能原始记录。

**交付**　animctl verify、benchmark、报告 schema、CI 作业。

**验收**　注入错一帧、错骨索引、漏处置、过期上传和遮罩泄漏全部检出。缺截图或设备时返回 BLOCKED，不能静默通过。

### M20 专家决策、故障库与知识扩展

**依赖**　M00、M19　　**参考源码**　S02、S04、S12、S15、S22

**实施**　硬约束先过滤，再按实测成本、可编辑性与互动需求比较。每个结论输出候选、否决原因、来源和最小验证。补全 C 类卡与跨技能边界。

**交付**　rules.yaml、diagnostics.jsonl、选型模板、盲测题库。

**验收**　三主线各 8 个独立故障，首选根因至少 20/24 正确，前 3 至少 23/24。缺证据样本全部给补证方法。不得虚构设备结果。

### M21 综合实验与独立签收

**依赖**　M01–M20　　**参考源码**　S01、S02、S05、S13、S21

**实施**　按第 6 节运行三条主线和一个组合案例，冻结样本与版本，由未编写该实现的人在干净环境重跑。核对出处、依赖、失败恢复和报告完整性。

**交付**　release-manifest.json、案例手册、复跑日志、签收表。

**验收**　四个场景均可从入口执行，全部硬门槛通过。每个报告可追到输入、命令和构建。删除一项证据后发布检查必须失败。

## 5. 核心算法与独立真值

以下算例必须直接写入测试数据。禁止用待测实现批量生成自己的正确答案。

### 5.1 帧合成与预算

内部采用预乘 Alpha。源上合成 C = Cs + (1−αs)Cd，α = αs + (1−αs)αd。半透明红覆盖不透明蓝，在同一线性空间应得 (0.5,0,0.5,1)。遵守具体解码格式的色彩语义，不能拿不同色域的数值直接比较。展示当前帧后再做处置。若使用已返回完整画布的解码 API，不再重复合成。

1264×2800 RGBA8 每帧 14,156,800 字节，60 帧约 810.06 MiB，3 帧约 40.50 MiB。30fps 全量上传约 405.03 MiB/s，仅为像素载荷。另算画布备份、解码器、CPU 与 GPU 双份、行对齐、mipmap 和在途资源。若预算 64 MiB，三帧缓存加两张同尺寸独立画布已经超限，须优化复用或降低分辨率。禁止根据文件压缩率推算纹理驻留。

### 5.2 时间与旋转

对段长 h 秒、归一段内时间 u，Hermite 结果为

```text
(2u³−3u²+1)p0 + (u³−2u²+u)h·m0
+ (−2u³+3u²)p1 + (u³−u²)h·m1
```

p0=0、p1=1、m0=1、m1=0、h=2、u=0.5 时得 0.75。若得到 0.625，先查时间单位和切线缩放。旋转 LINEAR 先统一半球再 SLERP，极小角退化为归一线性插值。glTF 三次旋转对四分量作样条后归一，不能逐段随意翻转原始键值。四元数角误差用 2·acos(clamp(abs(dot(q,r)),0,1))，比较前先归一。

### 5.3 骨骼与蒙皮

列向量下 Gᵢ = Gparent·Lᵢ。若逆绑定矩阵 Bᵢ 已把绑定网格局部坐标送入关节绑定局部，则当前网格局部矩阵 Jᵢ = inverse(Gmesh)·Gᵢ·Bᵢ，位置为 Σ wᵢJᵢ[p,1]。不得额外重复乘绑定矩阵。测试点 (1,0,0) 经两个分别沿 X、Y 平移 2 的矩阵等权混合得 (2,1,0)。非均匀尺度另测法线与切线正交性，近奇异矩阵报告不可逆。

DQS 研究卡须演示绕骨轴正负 90° 等权混合时 LBS 的截面收缩。比较双四元数符号选择、归一与尺度限制。[Kavan 等人的研究页](https://users.cs.utah.edu/~ladislav/dq/)提供论文和参考材料。首版不承诺 DQS 生产路径。

### 5.4 约束与次级运动

两段长度 a、b 和距离 d，肘关节内角为 acos(clamp((a²+b²−d²)/(2ab),−1,1))。先验证骨长，再限制可达范围。IK 的弯曲方向、关节限位和目标权重分开记录。

令 y=x−target，解析弹簧满足 y''+2ζωy'+ω²y=0。临界阻尼 y(t)=[y₀+(v₀+ωy₀)t]exp(−ωt)。取 y₀=1、v₀=0、ω=10、t=0.1，期望 2/e。欠阻尼、过阻尼及 ζ=1±1e−6 都要检查连续性。

XPBD 距离约束 C=|x₁−x₂|−L，柔度 c，逆质量 w，子步 h。令 α=c/h²，Δλ=(−C−αλ)/(Σwᵢ|∇Cᵢ|²+α)，Δxᵢ=wᵢ∇CᵢΔλ。两端固定且分母为零时跳过并记诊断。输入帧率不决定迭代次数，记录积压步数与超预算策略。

## 6. 端到端案例与故障定位

|案例|制作与操作脚本|独立验收证据|
|---|---|---|
|A 全屏帧动画|生成 1264×2800、60 帧、30fps 的透明前景与静态背景。比较全量驻留、3 帧滚动、分层。第 0.8s 倒播，1.2s 跳转，随后重建 Surface|逐帧编号、透明边缘 ROI、内存峰值、上传量、随机访问首帧延迟。低内存设备只做全量理论对照|
|B 2D 互动小羊|原创分层素材含身体、两耳、眼睛、脚和围巾。0–2s 呼吸，2s 眨眼，3s 风吹，4s 换装，5s 触摸打断，6s 回待机|眼帧编号、耳尖轨迹、换装前后相位、插槽顺序、无传感器回放。姿态不跳、围巾不穿到身体背后|
|C 3D 双足|自制低模与长腿变体，行走切奔跑，上身挥手，跨圈转向，足锁定，切换实时与烘焙|骨骼树、根轨迹、屏幕叠图、足滑、CPU/GPU 顶点误差和耗时。分别关闭 IK、压缩、根运动定位误差|
|D 综合回归|同一 Android 场景播放帧背景、2D 角色和 3D 道具。连续输入、暂停、内存压力、销毁再创建。TS 端只复核共享时钟与轨道|统一事件日志、资源代次、重放指令、对照截图。遮挡区与高对比边缘单列，禁用某层不改变其他层时钟|

### 诊断顺序

先找首个不一致时刻，逐层比较输入 → 时钟 → 局部采样 → 混合 → FK/IK → 变形 → GPU → 合成。确认首个错误层后只改一项变量。以下每一格各建一条故障注入记录，每行 8 条。

|主线|输入与时间|变换与求解|数据与渲染|运行时|
|---|---|---|---|---|
|帧|错帧长、尾帧重复|裁切锚点错误、图集旋转错误|Alpha 黑边、漏处置|旧帧迟到、缓存超限|
|2D|事件重复、速度突变|镜像弯曲反向、约束乱序|插槽遮挡、变形数组误用|换装重置、弹簧重启|
|3D|切线漏乘秒数、旋转长弧|逆绑定错序、根位移重复|权重截断、调色板越界|共享游标串扰、LOD 漏事件|

每条记录包含触发输入、正确结果、唯一注入项、可观察现象、竞争解释、最小区分实验、修正与复测。盲测更换资产和时间点，移除答案字段。

### 专家回答合同

举例输入为“全屏动画 64MiB，要求任意拖动，还能吹动角色”。应先说明分辨率、缓存和拖动延迟的冲突。推荐静态背景独立、眼睛局部帧、身体骨骼、耳朵受风。若只有扁平视频，先给可运行的顺序播放和检查点方案，明确缺分层素材时无法保证换装。输出格式固定为结论、约束、候选比较、算法与源码、验证命令、风险、尚缺证据。不得承诺单张画面能唯一反推运动参数。

## 7. 工程实施、测试和发布

### 7.1 v1.0.0 统一开发与发布

**唯一交付版本为 v1.0.0，覆盖 M00–M21 全部 22 个模块。** 下表按职责分工，可按依赖并行开发。各组完成后直接进入同一版本的集成验证，不单独发版。

|工作范围|必交模块|集成检查|
|---|---|---|
|技能入口与时间系统|M00、M01|干净环境跑通时钟测试，故意注入错误时测试必须失败|
|帧与曲线|M02–M04|场景 A 离线逐帧通过，缓存账本完整|
|骨架与求解|M05–M08|场景 B、C 静态绑定与采样通过，形成 CPU 真值|
|动作与交互|M09–M14|场景 B、C 输入脚本可重放，手算样本通过|
|设备与运行时|M15–M17|真机报告齐全，场景 A–D 可运行|
|反推、验证与专家决策|M18–M20|M19 先提供比较器，再接入真机。参数拟合、故障注入与盲测通过|
|整体验收|M21|在干净环境独立复跑四个场景，核对所有证据并签收|

**发布规则**　以同一提交生成一份 `release-manifest.json`，记录 `version = "1.0.0"`、22 个模块的验收结果、四个场景报告和真机证据。发布检查逐项核对模块编号，缺项、重复、未执行、阻塞或失败均不得发布。修复后重跑受影响测试及完整集成验收，全部通过后统一签收 v1.0.0。

M04 完成后可并行开发两套骨架，M18 可以提前用合成片段验证。核心开发负责数学与 CPU 基线，平台开发负责解码、JNI 和 GPU，工具开发负责数据与规则，验收者独立维护预期值。人员不足时合并开发角色，保留独立签收。

### 7.2 自动化入口设计

以下为待实现 CLI 合同。开发启动时建立 CMake、CTest、Gradle Wrapper、TS 锁文件及统一启动脚本。可执行文件缺失应报错，禁止返回模拟成功。

```bash
./animctl doctor --check sources,toolchain,assets
./animctl build --target cpu,web,android
./animctl test --suite math,time,frame,rig,pose,graph
./animctl replay --case B --seed 42 --trace out/B.json
./animctl verify --case all --reference fixtures/golden --out out/verify
./animctl benchmark --target android --runs 5 --seconds 60
./animctl evaluate --suite routing,diagnosis,reconstruction
./animctl release-check --manifest release-manifest.json
```

返回码 0 通过，1 断言失败，2 输入或依赖缺失，3 证据不全。CI 每次改动执行静态校验、CPU 和 TS 测试。设备作业单列，发版必须关联同一提交。基准变更需单独说明差异，不允许测试失败后自动更新真值。

### 7.3 阈值和测量方法

以下为首版建议合同，不能外推为任何机型的实测表现。正式跑测前冻结设备与预算，调整阈值必须保留原始结果和理由。

|维度|方法|硬门槛|
|---|---|---|
|数值|米制、1m 标准骨架，对比双精度真值|CPU 位置最大误差 ≤1e−5m，旋转 ≤0.01°。GPU 高精度位置 ≤1e−4m。压缩另用 M16|
|帧与图像|固定同一采样时刻、分辨率和色彩。透明像素比较预乘结果|无损合成参考每通道 ≤1/255。受控 GPU 场景每个关键 ROI 至少 99% 像素最大通道误差 ≤3/255，关键点 ≤1px。漏帧、闪帧单独判失败|
|时序|逻辑事件按时间戳比对，区分呈现抖动和源帧率|事件顺序、个数完全一致。固定步回放同构建同输入结果一致|
|性能|至少两台 Android 真机，优先 Adreno 与 Mali 各一台。记录 SoC、OS、驱动、温度、实际刷新率、构建和电源模式|先固定 60Hz 场景 D，1 个 20 骨 2D、1 个 64 骨 1 万顶点 3D、30fps 帧背景。建议动画 CPU P95 ≤2ms，整帧 P95 ≤16.67ms，超刷新周期占比 ≤5%。高刷独立报告|
|资源|分别记录 CPU 堆、解码画布、纹理、上传中资源和共享内存|各场景不超过事先登记预算。无预算记 BLOCKED。释放后自有资源计数归零，驱动缓存单列|
|表现|两人独立评估预备、节奏、重心、跟随、衔接，每项 1–5 分|每项平均 ≥3，任一项分差 ≥2 回看对应帧。人工评价不能覆盖数值失败|

同设备同版本预热 15 秒，对照组与实验组交错各跑 5 次，每次 60 秒。分列 CPU 采样、约束、解码、上传、GPU 时间和显示间隔，报告每轮 P50/P95/P99 及峰值。GPU 计时不可用时注明缺测，不以 CPU 提交耗时代替。温控降频需记录并复跑，保留原始数据。性能提升只对相同画质和负载下的实测结果下结论。

### 7.4 失败处置和发布清单

- [ ] 资源版本不支持时保留原文件并报告字段。解码失败显示最后有效帧或明确占位，不能沿用错误代次。
- [ ] GPU 容量不足先分批，再回 CPU。帧预算超限先降远景采样与次级特效，不删逻辑事件。记录每次降级及恢复条件。
- [ ] 状态图无穷过渡冻结在最后有效姿态并输出路径。约束出现非有限值停止该链更新，测试记失败。
- [ ] 每个 M 模块绑定实现提交、测试清单、预期、实际结果、证据路径和复核者。PASS、FAIL、BLOCKED、未执行分列。
- [ ] 仓库只收自制或允许再分发的样本。每个外部依赖核查许可证、NOTICE、版本和资源权利，无法确认则移除分发项并保留研究链接。
- [ ] 在全新目录复跑第 7.2 节，保存环境清单与报告摘要。缺任一 A/B 证据或 C 卡片、许可未决、异常未复测时不得签收。

## 8. 一手源码阅读索引

以下 24 项含 22 份实现文件、1 份格式规范和 1 份许可文本。行号指向本次读取的版本。链接含动态分支，blob 是文件对象标识，不能用作仓库 commit。M00 首次入库时解析到提交并比对 blob，若已变化则重新审查。每条末尾的测试或设计建议为本项目推导。Spine 仅作受许可约束的实现研究，不随技能打包。

- **S01** [pixijs/pixijs · AnimatedSprite.ts L635–718](https://github.com/pixijs/pixijs/blob/dev/src/scene/sprite-animated/AnimatedSprite.ts#L635-L718)（dev，blob `91bc859793a573aad5cfe1c5a4964a6d142434a5`）  
  从 ticker 推进帧位置，按帧时长消耗余量，支持负向推进。对超长跳转用前缀表替代逐帧追赶。
- **S02** [webmproject/libwebp · anim_decode.c L480–565](https://github.com/webmproject/libwebp/blob/main/src/demux/anim_decode.c#L480-L565)（main，blob `8f20ea6c228095fa0bcb8ed328dc0178ffa87e04`）  
  解码矩形后按混合方式与处置后的画布合成。跳转缓存必须说明存的是展示态还是处置后状态。
- **S03** [guillaumeblanc/ozz-animation · sampling_job.cc L470–515](https://github.com/guillaumeblanc/ozz-animation/blob/master/src/animation/runtime/sampling_job.cc#L470-L515)（master，blob `aa14d8dde9a728da1267e4d899886a9fa27d98b7`）  
  分开更新平移、旋转、缩放轨道缓存及解压，再对热数据插值。缓存属于播放实例。
- **S04** [guillaumeblanc/ozz-animation · blending_job.cc L432–451](https://github.com/guillaumeblanc/ozz-animation/blob/master/src/animation/runtime/blending_job.cc#L432-L451)（master，blob `d7b3166c02cb99060e1bc444c2dba54832dcbc88`）  
  常规层混合后补静止姿态，归一化后再叠加增量。改变顺序会改变零权重区域。
- **S05** [guillaumeblanc/ozz-animation · ik_two_bone_job.cc L350–385](https://github.com/guillaumeblanc/ozz-animation/blob/master/src/animation/runtime/ik_two_bone_job.cc#L350-L385)（master，blob `84066fb74846ca27b5fbf7998638bf3a67252d38`）  
  软化目标后计算中关节与起始关节修正。把可达性和最终修正分开输出。
- **S06** [guillaumeblanc/ozz-animation · local_to_model_job.cc L84–102](https://github.com/guillaumeblanc/ozz-animation/blob/master/src/animation/runtime/local_to_model_job.cc#L84-L102)（master，blob `2c95c3eeb59c1772c8683637f92e62d34cdf0f13`）  
  按父索引累乘，根使用外部矩阵。运行前必须保证拓扑顺序。
- **S07** [mrdoob/three.js · AnimationAction.js L810–860](https://github.com/mrdoob/three.js/blob/dev/src/animation/AnimationAction.js#L810-L860)（dev，blob `7aaf6e58fb8b7fe34886939b3ac9fb298710b28e`）  
  有符号 loopDelta 处理一次跨多圈。回调次数不能代替经过的圈数。
- **S08** [mrdoob/three.js · SkinnedMesh.js L333–379](https://github.com/mrdoob/three.js/blob/dev/src/objects/SkinnedMesh.js#L333-L379)（dev，blob `ee8a0e3a03a640be30becd9ef40a2e8b0cb2fe29`）  
  CPU 顶点先进入绑定空间，再按骨骼矩阵和逆绑定矩阵累加，最后返回网格空间。
- **S09** [airbnb/lottie-android · BaseKeyframeAnimation.java L105–147](https://github.com/airbnb/lottie-android/blob/master/lottie/src/main/java/com/airbnb/lottie/animation/keyframe/BaseKeyframeAnimation.java#L105-L147)（master，blob `b7e6a407acbb284176c6c2221b3c7243e8c012a6`）  
  段内线性进度与插值后的进度分开，离散轨道和静态轨道走短路径。
- **S10** [godotengine/godot · animation_node_state_machine.cpp L911–952](https://github.com/godotengine/godot/blob/master/scene/animation/animation_node_state_machine.cpp#L911-L952)（master，blob `87b4378be55665f93f7c3175696186c45e2cd588`）  
  递归检查可用过渡。独立记录候选、条件和最终选择，便于复现卡死。
- **S11** [androidx/androidx · SpringForce.java L250–313](https://github.com/androidx/androidx/blob/androidx-main/dynamicanimation/dynamicanimation/src/main/java/androidx/dynamicanimation/animation/SpringForce.java#L250-L313)（androidx-main，blob `700d1534498e288cc4ab482dd6fa6951713b85ec`）  
  阻尼比分三类求解。临界附近需专测浮点消减误差。
- **S12** [EsotericSoftware/spine-runtimes · Skeleton.ts L198–242](https://github.com/EsotericSoftware/spine-runtimes/blob/4.2/spine-ts/spine-core/src/Skeleton.ts#L198-L242)（4.2，blob `1d23b8a537fc8f216fdcc259223c702b5918be18`）  
  排序 IK、变换等约束并更新依赖。只按骨骼树遍历会漏掉跨链依赖。
- **S13** [EsotericSoftware/spine-runtimes · VertexAttachment.ts L86–148](https://github.com/EsotericSoftware/spine-runtimes/blob/4.2/spine-ts/spine-core/src/attachments/Attachment.ts#L86-L148)（4.2，blob `ffff260da349068298b0202dd01153ecf7b9da9a`）  
  无权重路径直接应用插槽骨变换，有权重路径逐影响项累加，变形数组语义随路径改变。
- **S14** [mrdoob/three.js · morphtarget_vertex.glsl.js L1–14](https://github.com/mrdoob/three.js/blob/dev/src/renderers/shaders/ShaderChunk/morphtarget_vertex.glsl.js#L1-L14)（dev，blob `91578d7f498c70b3df8d1ba5b3226c90c199fa20`）  
  相对目标保留基形，绝对目标按总权重折减基形，避免重复叠加。
- **S15** [cocos/cocos-engine · skeletal-animation.ts L350–378](https://github.com/cocos/cocos-engine/blob/v3.8.6/cocos/3d/skeletal-animation/skeletal-animation.ts#L350-L378)（v3.8.6，blob `96faee1f9bc7b6f271ca2d006c4d5d7740adeaba`）  
  烘焙开关同步到播放状态和模型使用者。切换要验证实例时钟和资源绑定。
- **S16** [opencv/opencv · lkpyramid.cpp L1290–1350](https://github.com/opencv/opencv/blob/4.x/modules/video/src/lkpyramid.cpp#L1290-L1350)（4.x，blob `35f1e6135d087f6c5435328253dc86c31da60758`）  
  使用前后图像金字塔逐层跟踪。记录跟踪状态并另做前后向检查。
- **S17** [KhronosGroup/glTF · Specification.adoc L3458–3493](https://github.com/KhronosGroup/glTF/blob/main/specification/2.0/Specification.adoc#L3458-L3493)（main，blob `ed3685c1b41fa3e02dfcfb109a9f801c6e63cf4a`）  
  三次样条按段时长缩放切线，旋转结果归一化。不可把线性旋转规则直接套到样条。
- **S18** [airbnb/lottie-android · ShapeData.java L52–92](https://github.com/airbnb/lottie-android/blob/master/lottie/src/main/java/com/airbnb/lottie/model/content/ShapeData.java#L52-L92)（master，blob `a49ce9b833a67cd0c52ee0e0ed7e4120f13f6cc9`）  
  路径插值涉及起点、控制点和顶点。计划对拓扑不符显式拒绝。
- **S19** [InteractiveComputerGraphics/PositionBasedDynamics · XPBD.cpp L15–58](https://github.com/InteractiveComputerGraphics/PositionBasedDynamics/blob/master/PositionBasedDynamics/XPBD.cpp#L15-L58)（master，blob `1efa560e6caf7e44d2140e9dd6c5717b78b1bf0f`）  
  距离约束将柔度按步长平方缩放，并累加乘子。记录零长度退化分支。
- **S20** [mrdoob/three.js · SkeletonUtils.js L226–316](https://github.com/mrdoob/three.js/blob/dev/examples/jsm/utils/SkeletonUtils.js#L226-L316)（dev，blob `836c2e2bf2be3c5c5fd6b65ed260f84b3d589258`）  
  重定向按时间采样源动作并重建目标轨道。骨名匹配后仍要验证基准姿态。
- **S21** [mrdoob/three.js · skinning_vertex.glsl.js L1–14](https://github.com/mrdoob/three.js/blob/dev/src/renderers/shaders/ShaderChunk/skinning_vertex.glsl.js#L1-L14)（dev，blob `a07418c4798f42882771ec720eac742c8f7e841f`）  
  四影响顶点分量加权与绑定空间转换。与 CPU 路径共享输入，分别计算结果。
- **S22** [guillaumeblanc/ozz-animation · animation_optimizer.cc L282–309](https://github.com/guillaumeblanc/ozz-animation/blob/master/src/animation/offline/animation_optimizer.cc#L282-L309)（master，blob `84e851029f89a8cc7e6a91142826ed9813138b9b`）  
  对 TRS 分通道删键，容差必须回到实际骨链末端复测。
- **S23** [rive-app/rive-runtime · state_machine_instance.cpp L7185–7220](https://github.com/rive-app/rive-runtime/blob/main/src/animation/state_machine_instance.cpp#L7185-L7220)（main，blob `ea1a5207b4b09e774c239f56f0fcb64de71d21db`）  
  advanceAndApply 是运行时推进与应用入口。用零步刷新检查输入是否被重复消费。
- **S24** [EsotericSoftware/spine-runtimes · LICENSE L1–16](https://github.com/EsotericSoftware/spine-runtimes/blob/4.2/LICENSE#L1-L16)（4.2，blob `517ff9fbf9225923c6f37b18a864255989dd7f3b`）  
  Spine 专用许可。研究记录与运行库分发分离，集成前核对对应版本许可和声明。
