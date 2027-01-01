# M21 综合案例与签收

效果试验另见 [小羊表情与机器人步态](../knowledge/studio/README.md)。运行 `python animctl studio` 可将 B、C 的已有回放导出为独立试验视频，原始回放仍用于正式验收。

从项目根目录执行，Python 环境需安装 requirements.txt。视频导出另需 ffmpeg。Windows 下可用 out/venv/Scripts/python.exe 执行后两条命令。

```sh
python animctl build --target cpu,web
python animctl replay --case all --seed 42
python -m tools.case_checks
python -m tools.case_checks --video
```

每个案例写入 out/replay/案例名/trace.json 和按顺序编号的无损 PNG。时间单位为微秒，采样从 0 开始且包含终点。视频仅用于预览，A 缩小一半。复跑会覆盖相同输出目录，冻结数据前应另存。原始输入来自 cases/lamb.json、cases/replay.cpp 和 tools/scene_art.py。四个场景都用程序生成的原创图形。检查结果见 [CPU 摘要](../reports/M21-cpu.json)。

|场景|复核时刻与输出|范围|
|---|---|---|
|[A 星轨](../out/replay/A.mp4)|0.8 秒倒放，帧序 24 到 13，1.2 秒跳到 48，1.6 秒重建。核对 60 张 1264×2800 透明前景的整数合成与边缘区域|三帧缓存按实际访问顺序计数。全量与分层采用 RGBA 载荷估算。seekDecodeMs 是一次主机解码与裁切耗时，仍需采集真机内存和上传数据|
|[B 小羊](../out/replay/B.mp4)|第 2、3、4、5、6 秒依次看眨眼、风、换装、触摸和复位。核对耳尖、相位、插槽和跳跃高度|固定种子回放输入，无需传感器。仍需人工检查遮挡与动作表现|
|[C 双足](../out/replay/C.mp4)|1 秒切入烘焙，2 秒切到实时跑步。两种腿长分别核对跨圈脚步、足滑、根轨迹与挥手|用 --case C --disable ik、--disable compression 或 --disable root 分别复现。CPU 关节位置和 GPU 蒙皮顶点分开验收|
|[D 组合](../out/replay/D.mp4)|1.5 到 2 秒暂停，3.5 秒模拟内存压力，5 秒模拟重建。用 --case D --disable crystal 关掉水晶，核对背景与其他关节|本机代次由脚本模拟，Android 生命周期、设备截图与性能单独验收|

## A 的独立合成参考

fixtures/input-A 固定了种子 42 的原创底图、未合成透明图集与裁切位置。图形素材和播放器共用同一美术设计。tools/oracle_a.py 只读这些输入，独立用分数时间、帧序区间和双精度透明度计算画面。播放器采用 C++ 时钟、三帧缓存和 Pillow 蒙版合成。参考不读取回放结果，也不调用播放器。

运行 `python animctl verify --case A --reference fixtures/golden` 对照冻结的 60 张画面和 97 个时刻。核查显示与逻辑时间、帧号、事件、资源代次、彗星中心和整个画布。需要审查参考算法时，用 `python -m tools.oracle_a --out out/review-A` 写到全新目录，检查差异后单独评审。日常测试不更新真值。

[本机验证报告](../reports/M21-A-oracle.json) 使用当前构建单独回放到 out/acceptance-replay，再以 `--actual out/acceptance-replay` 验证。负例在临时副本将 833333 微秒的第 23 帧换为 22，并改动坐标 (300, 400) 的一个像素，两项均定位到该时刻。该参考覆盖 A 的 CPU 回放，尚需独立人员复跑和设备验收。

## B、C、D 的独立参考

在相同 CPU 构建上运行以下命令。全画面检查读取冻结的 PNG 与轨迹。动作检查单独推导预期值，检查关节、事件、根运动、换装和关键点，不读取截图。两类检查都需要种子 42，报告分别写入 out/verify 和 out/verify-motion。

```sh
python animctl doctor --check assets
python animctl replay --case all --seed 42
python animctl verify --case all --scope motion
python animctl verify --case all --reference fixtures/golden
python animctl replay --case C --seed 42 --disable compression
python animctl verify --case C --scope motion --actual out/without-compression --out out/raw-motion
```

- B 和 D 用输入阶跃响应卷积计算风力与临界阻尼跟随，用复数平面上的 Verlet 位移和线段中点投影解耳链。骨骼位置沿父级旋转累加，触摸与换装按脚本独立计算。D 从冻结图集取彗星，水晶用正交射线和十二个平面求交。
- C 用复数等比数列累积跨圈转向，以足部支撑点和等长腿段垂直平分线求膝盖。动作参考保留原始曲线。压缩后的手臂按 M16 对照 1 mm 和 0.1°，根与其余骨骼仍使用 1e−5 m 和 0.01°。关闭压缩时全身按严格阈值检查。画面参考另外在标量角度域计算删键、量化与插值，再用盒面和正交射线求遮挡。
- 参考脚本不导入 C++ 播放器或 tools/scene_art.py。两侧共用原创美术规格、Pillow 和 OpenCV 光栅化规则。冻结的原始底图、图集和骨架见 fixtures/scene、fixtures/input-C、cases/lamb.json。所有参考都只覆盖本项目固定案例。它们不能证明底层绘图库正确，也不能替代独立人员复跑和真机检查。

复核参考算法时，分别执行 `python -m tools.oracle_sheep --case B --out out/review/B`、`python -m tools.oracle_sheep --case D --out out/review/D`、`python -m tools.oracle_biped --out out/review/C`，输出目录必须是新目录。对照冻结文件后单独评审差异，CI 不生成或改写参考。

本机报告使用 out/acceptance-replay 和 out/acceptance-raw 作为输入。完整命令、构建标识和输入摘要保存在各报告内。

|案例|采样点|全画面|独立动作|
|---|---:|---|---|
|A|97|[逐帧对照](../reports/M21-reference/A-full.json)|[时序](../reports/M21-reference/A-motion.json)|
|B|211|[逐帧对照](../reports/M21-reference/B-full.json)|[骨骼与风力](../reports/M21-reference/B-motion.json)|
|C|121|[逐帧对照](../reports/M21-reference/C-full.json)|[压缩](../reports/M21-reference/C-motion.json)、[原始](../reports/M21-reference/C-raw.json)|
|D|211|[逐帧对照](../reports/M21-reference/D-full.json)|[暂停与重建](../reports/M21-reference/D-motion.json)|

[四项负例](../reports/M21-reference/faults.json) 使用临时单帧副本。A 在 833333 微秒将帧号减一，B 在 4 秒保留原围巾，C 在 2 秒为长腿角色增加 1 毫米根位移，D 在 5 秒使用上一代上传资源。四项检查均返回 1，正式数据未改动。

## Android 四个场景

保留原有 MainActivity 蒙皮检查。SceneActivity 默认播放 D，传入 A、B、C 可切换场景。以下命令中的 SERIAL 替换为专用测试设备序列号。自动检查会多次重启测试应用并切回桌面，需保持设备解锁并以前述命令生成种子 42 的 CPU 轨迹。

```sh
python animctl build --target android
adb -s SERIAL install -r adapters/android/build/outputs/apk/debug/AnimationLab-debug.apk
adb -s SERIAL shell am start -S -W -n org.animlab/.SceneActivity --es scene A
adb -s SERIAL shell am start -S -W -n org.animlab/.SceneActivity --es scene A --ei tick 36 --ez rolling true
adb -s SERIAL shell am start -S -W -n org.animlab/.SceneActivity --es scene C --ei tick 30
adb -s SERIAL shell am start -S -W -n org.animlab/.SceneActivity --es scene D
adb -s SERIAL shell am start -S -W -n org.animlab/.SceneActivity --es scene B --ei tick 165
python -m tools.scene_smoke --serial SERIAL --cases all --out out/android-scenes
```

不指定 tick 时连续循环，点击画面暂停或继续。固定 tick 从 0 开始，A 最大 96、C 最大 120、B 和 D 最大 210。脚本的 --cases 支持 AC、BD、all，省略时沿用 BD。

- A 使用 1264×2800 画布。默认只上传透明裁片和一圈透明采样边界，rolling 使用三张全尺寸前景纹理按最近访问时间淘汰。两种模式另有同一张背景，均以全画布像素位置计算双线性采样。首次连续播放到第 48 个采样点时重建 Activity，首帧恢复后继续计时。payload 是本代累计提交的纹理字节，decodeSubmitNs 是解码到提交的主机耗时，均不能代替实际内存峰值或屏幕呈现延迟。
- C 横屏播放标准与长腿变体。CPU 与 JNI 共用 cases/biped.hpp。可传入 `--es disable ik`、`--es disable compression` 或 `--es disable root`。每个固定检查点通过 GLES Transform Feedback 回读两个角色共 1512 个三角形顶点，与 CPU 对同一浮点矩阵和局部顶点的双精度乘法对照。固定跳转首次的 solveNs 包含初始化和追赶此前采样点。连续播放日志另列。
- D 可加 `--ez hideCrystal true`。每次显示回调请求绘制，逻辑与背景均按 30 Hz 采样。D 第 45 到 60 个采样点逻辑时间保持 1.5 秒。实际内存压力和前后台切换由测试脚本在第 75 个采样点另外触发。重建时会重新计算姿态，已处理的事件不再重复输出。

[四场景模拟器报告](../reports/android-scenes/summary.json) 包含 17 个检查点。[A 的连续日志](../reports/android-scenes/A-live.log) 覆盖倒放、跳转和重建，[C 的连续日志](../reports/android-scenes/C-live.log) 覆盖步行、烘焙、奔跑和回环。缩略图均值只用于识别启动画面或错误方向。全分辨率 ROI、真机性能和资源释放仍须另验。

![四场景 Android 模拟器截图](../reports/android-scenes/preview.png)

使用 `python -m tools.scene_assets` 可从原创图形重建 fixtures/scene 中的底图和透明图集。Gradle 同步 cases/lamb.json，CPU 和 JNI 共用 cases/lamb.hpp。小羊按 20 根骨骼生成图元，水晶使用 100×100 顶点网格和 64 个旋转矩阵，每顶点插值两个相邻矩阵。GPU 水晶带轻微扭转，粒子和轮廓采用 GLES 图元，与 CPU 光栅化有差异。关闭水晶时仅比较其他层是否保持不变。

[模拟器报告](../reports/M21-emulator.json) 记录 7 个采样点和截图摘要。[连续回放日志](../reports/M21-continuous.log) 覆盖一整轮，[恢复日志](../reports/M21-resume.log) 记录三次资源创建。下图从左至右为 B 风吹、B 跳跃、D 眨眼、D 跳跃。截图仅裁掉系统栏和留白并缩小。模拟器仅验证行为，仍缺独立图像参考、两台真机性能与资源预算实测。

![Android 模拟器场景](../reports/M21-emulator.png)

## Android 原始分辨率像素对照

在项目虚拟环境中使用专用、解锁且已安装匹配 debug APK 的设备。每次使用新的输出目录。默认跑四场景共 640 个采样点，`--cases D` 可单独复测。快速模式各取一帧。

```sh
python -m tools.android_pixels --serial SERIAL --quick --out out/gpu-quick
python -m tools.android_pixels --serial SERIAL --out out/gpu-full
```

应用固定 Surface 缓冲区尺寸，在窗口缩放前通过 glReadPixels 读取 RGBA。设备应用缓存按场景和帧号复用，主机核对本次完成标识后取回 PNG、翻转行序并校验尺寸与不透明合成结果。每张参考图和轨迹均核对 sources/assets.json 摘要。A 检查冻结布局中的前景裁片，B、D 检查轮廓和遮挡区，C 分开检查两种身材。D 额外检查参考水晶中心周围 180×180 像素与画布的交集。每个区域每帧至少 99% 像素的最大通道差须 ≤3，超限生成 8 倍差异热图。

report.json 的 scope 为 pixels，只判定画面。FAIL 优先于模拟器的 BLOCKED。原始画面和设备逐帧记录 device.jsonl 保存在场景子目录，实际与参考图摘要均写入报告。

## Android 轨迹与画面联合验证

使用上一步四场景完整采集、同一份 APK 和新的参考输出目录。模拟器会返回 3，仍继续以下两条命令，查看各场景 report.json 的完整 issues 和 metrics。

```sh
python -m tools.android_trace --actual out/gpu-full --reference out/gpu-reference
python animctl verify --case all --reference out/gpu-reference --actual out/gpu-full --out out/gpu-verify
```

准备工具核对 APK、资产、帧号、采集标识和图像摘要，向实际目录写入 trace.json。独立参考目录沿用冻结的 CPU 真值、事件和 PNG，仅增加 GPU 比较策略、来源摘要与关键区域。设备记录来自 JNI 当帧求解结果与绘制参数。关节和根变换按模型空间比较，屏幕关键点使用实际绘制坐标，彗星中心按设备使用的 APK 裁片白色核心计算，遮挡时仍可定位。C 没有独立屏幕关键点，按双骨架、根变换和画面检查。metrics 的位置、角度、像素误差均为最大值。

离线采样按脚本驱动时钟，A 在第 48 帧、D 在第 150 帧通过 Activity.recreate 重建。D 在第 105 帧直接调用低内存回调，实际释放并重新创建 GL 资源。该测试不测量系统内存压力或屏幕实际呈现时间。真机性能另跑 benchmark，系统注入低内存另跑 resource_probe。

## 解码、版本与求解失败复测

使用项目虚拟环境、匹配的 debug APK 和新的输出目录。在专用测试机运行下列命令会重启实验应用。测试只在内存中替换一次输入，不改写 APK、源资产和冻结参考。

```sh
python -m tools.android_recovery --serial SERIAL --out out/recovery-assets
python animctl test --suite rig,graph
```

- A 在第 36 个采样点跳转时分别破坏分层与三帧滚动模式的输入。核对上一个有效帧、纹理代次和画面摘要。
- A 在第 48 个采样点重建后破坏首帧，检查新代次显示橙色感叹号，禁止使用上代纹理。B 将首次载入的骨架版本替换为 99，检查错误中含字段、实际版本与支持版本。
- 每组均单独跑正常对照。故障帧以外的画面和记录必须与对应正常运行一致。下一帧重新提供有效输入，验证恢复。永久损坏的静态资源须修复后重载。模拟器诊断结果保留 BLOCKED，检查失败为 FAIL。
- CPU 图测试向即时过渡环发送触发事件，确认异常携带路径、状态与轨迹回滚，调用方保留最后一次成功返回的姿态。耳链使用极大有限加速度制造中间溢出，检查错误链节、当前及插值姿态和下一步结果。

本次记录见 [故障复测报告](../reports/recovery-assets/report.json) 与 [求解测试日志](../reports/recovery-assets/graph.log)。这些检查不包含 GPU 容量降级或持续帧预算超限。

## GPU 容量与帧预算恢复

使用匹配本地构建的 debug APK，在专用解锁设备执行。脚本会重启应用并切回桌面。输出目录须为新目录。

```sh
python -m tools.android_budget --serial SERIAL --out out/android-budget
```

MainActivity 按设备上限选择 uniform 或矩阵纹理。若两者均不能容纳四根骨骼，按可用矩阵数分批，在变换反馈缓冲之间累加同一顶点的各组影响，只在最后一批绘制。读下一批之前等待同步对象。一个矩阵都放不下或运行时同步超时则由 CPU 计算位置，Surface 重建时重新探测。初始化校验中的同步错误仍会使测试失败。

调试参数 paletteSlots 限制本次可上传的矩阵数，同时禁用纹理后备，不改变设备硬件上限。日志中 route 0、1、2、3 分别代表 uniform、纹理、CPU、分批。每次冷启动核对 100 个采样时刻各 130 个顶点，覆盖 4 槽、3 槽加纹理、3 槽分批、1 槽分批、0 槽和恢复到 4 槽。另用 3、0、4 槽分别实际绘制并检查释放。模拟器首次分批回读出现误差，见 [原始日志](../reports/android-budget/initial.log)。在生产批次和消费批次间增加 GLES 同步后复测，见 [容量与预算报告](../reports/android-budget/report.json)。

D 连续播放以 GL 线程收到的 Choreographer 帧时间间隔为负载信号。每 6 个间隔均值超过 16.67 ms 降一级，先将远景彗星从 30 fps 降至 15 fps，再将可见粒子从 12 个减至 6 个。连续两个窗口达标恢复一级。暂停清除计时窗口。时钟、骨骼和事件仍逐逻辑步推进。正常固定帧对照和 benchmark 始终使用完整画质。

调试采集从第 63 帧至第 103 帧，对比正常运行和注入的 12 个 25 ms、29 个 15 ms 间隔。检查第 68、74、86、98 帧的等级切换，逐帧比对逻辑轨迹、事件及恢复后的画面摘要。注入结果仅说明策略行为，不能推断真机耗时或帧率收益。模拟器保留 BLOCKED。

## Android 固定帧资源与恢复

专用测试机保持解锁并安装本地匹配的 debug APK。脚本会重启实验应用、注入 RUNNING_LOW、回到桌面再恢复，输出目录须为新目录。

```sh
python -m tools.resource_probe --serial SERIAL --out out/resource-diagnostic
python -m tools.resource_probe --serial SERIAL --budgets budgets.json --out out/resource-device
```

在项目虚拟环境运行。正式测量前冻结预算文件，JSON 中 device 取设备标识，pssBytes 对象为 A、A-rolling、B、C、D 各配置的正整数进程 PSS 字节预算。脚本保存预算文件摘要。模拟器或缺少预算返回 3，恢复异常或采样超预算返回 1。每组检查初始、低内存重建和恢复三次绘制及对应释放，A 在跳转前先绘制 34、35 帧填充缓存。逐次比较同尺寸帧缓冲 CRC32，B、D 检查重放时没有重复投递事件。

字段按字节计，graphicsKiB 为系统图形统计的 KiB。javaHeap、nativeHeap、sharedClean、sharedDirty 和 PSS 口径有重叠。textures 为位图有效载荷，buffers 为 GL 查询的缓冲大小，decodePeak 包含同时存活的裁片与画布，uploadPeak 为单次最大提交数据，submitted 累加纹理、缓冲与骨骼矩阵。驱动内部缓存及异步在途占用无法由这些值推算。remaining 用 glIsTexture、glIsBuffer、glIsProgram 检查删除后的名称。固定帧采样不能替代连续峰值、原生分辨率 ROI 或真机性能签收。

## 独立复跑与签收

参阅 [独立复核手册](../docs/acceptance/README.md) 和 [本机新目录演练](../reports/rehearsal/README.md)。已绑定路径和摘要的草稿也会核对文件完整性，历史报告应保留原字节。人工表格请另存，完成复核后再更新签收表的路径和摘要。

按开发计划第 7.2 节在全新目录复跑，记录环境、原始命令、输入、构建标识和异常恢复。先冻结独立参考、设备与预算，禁止从当前回放复制真值。设备实测使用开发计划 7.3 的固定负载。未提交工作目录不能用于签收。

```sh
python animctl verify --case all --reference fixtures/golden
python animctl benchmark --target android --runs 5 --seconds 60
python animctl release-check --manifest release-manifest.json
```

[签收表](../release-manifest.json) 顶层填写冻结提交 commit 和实现者 authors。每行填写同一提交、测试命令列表 tests、预期 expected、实际 actual、复核者 reviewer、相对清单的证据路径 path、文件 sha256 及状态。状态为 NOT_RUN、BLOCKED、FAIL 或 PASS。证据不全返回 3，断言或摘要不符返回 1，输入错误返回 2。发布检查只核验清单和指定报告，证据来源、报告内容和人员身份需由复核者确认。

- M00 至 M21 逐项附测试记录。licenses、cards、resources、recovery 分别附许可证与 NOTICE 清单、C 类卡片评审、预算与释放计数、异常及复测记录。
- A 至 D 绑定 verify 输出的真机 GPU 完整 report.json，分别为 97、211、121、211 个样本。benchmark 绑定两台真机各五对交错跑测的 report.json。五份报告统一以 APK SHA-256 作为 build，并保留原始采集。
- ratings 使用 JSON，status 为 PASS，reviews 含两个不同 name 的独立评分。anticipation、timing、balance、followThrough、transition 各为 1 到 5 的整数。分差至少 2 时在 rechecked 同名字段写入回看帧与结论。
- clean-room 使用 JSON，status 为 PASS，operator 与复核者一致且独立于实现者。填写 fresh 为 true、environment 环境清单、log 复跑日志和 cases 数组 A 至 D。
