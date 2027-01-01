# v1.0.0 独立复核手册

新候选 v1.0.1 使用[独立复核入口](README-v101.md)，不可复用 v1.0.0 的公开盲题作新题。

先核对 [开发计划第 7 节](../animation-expert-skill_v1.0.0_Development_Plan_2026-12-28.md) 和 [签收表](../../release-manifest.json)。本目录的 JSON 是空白表，复制到复核记录目录后再填写，保留各人的原始意见和旧报告。没有实际结果的项不得填 PASS。

## 在新目录复跑

在冻结提交的全新工作目录中执行。记录提交号、实现者、复核者、系统、编译器、SDK、NDK、Python 与 Node 版本。不要复制已有的 out/cpu、Gradle 构建产物、node_modules 或回放输出。安装 requirements.txt 锁定的 Python 依赖并确保 CMake、JDK 17、Node、npm、Android SDK 和 adb 可用。网络受限时可将 cmake 中带摘要的五份依赖原文件放入 out。保留每个文件的原始名称，CMake 会验证下载摘要。

```sh
python -m tools.rehearsal
```

此命令顺序复跑来源和资产核查、故障测试、路由与拟合、TypeScript、CPU、四场景及 Android 构建。查看 out/rehearsal/summary.json 和各步骤日志。自测里的故障会按预期打印 FAIL 或 BLOCKED，以测试断言及退出码判断是否正确检出。命令不采集设备、不签署报告。保留 out/verify、out/verify-motion、out/replay、out/apk-notices.json 及同一次构建的 APK。复跑失败先保留日志并定位首个错误，修正后另开干净目录。禁止从实际输出更新冻结真值。

## 设备与画面

按 [四场景操作说明](../../cases/README.md) 在两台独立真机分别执行。使用已安装项目依赖的 Python 环境。先登记设备、60 Hz 刷新设置、供电状态、温度与各场景 PSS 预算。在两台设备上安装同一份 APK，解锁并保持前台可操作。每轮使用新的输出目录，两台设备共用该目录。

```sh
adb -s SERIAL install -r adapters/android/build/outputs/apk/debug/AnimationLab-debug.apk
python -m tools.device_suite --serial SERIAL --identify
python -m tools.device_suite --serial SERIAL --budgets BUDGETS_JSON --out out/same-build
```

SERIAL 为 adb 设备号。BUDGETS_JSON 指向预登记文件，其中 device 复制自 identify 的输出，pssBytes 是以 A、A-rolling、B、C、D 为键的对象。每项填正整数字节数，D 同时供性能采集使用。采集前保存登记记录，不得依据实测值反推预算。

首台设备锁定 apk.json，后续设备必须匹配同一 APK 摘要和资产清单。每个设备子目录由设备标识末尾的 12 位摘要命名，已有目录不会覆盖。summary.json 记录命令、退出码及文件摘要。COLLECTED 仅表示采集完成。模拟器或无预算时跳过长时间性能采集，保留其余诊断并返回 3。失败后保留原目录，另开新轮次。两台真机采集完成后执行

```sh
python animctl benchmark --target android --runs 5 --seconds 60 --captures out/same-build/captures --out out/same-build/benchmark
```

独立的 [设备 CI 作业](../../.github/workflows/devices.yml) 仅供默认分支手动触发。专用 animation-lab 自托管执行器需预装前述依赖，设置 ANIMLAB_EVIDENCE 为工作目录外的绝对归档路径，ANIMLAB_DEVICES 指向含两个对象的 JSON 数组文件。每个对象的 serial 为设备号，budgets 为该机预算文件绝对路径。作业按提交和运行编号在本地保留 APK 与证据，未配置外部上传。

### 单步排障

以下各步与整套采集对应。NAME 是设备唯一短名，BYTES 为已登记的 D 预算字节数。单步结果另存，勿覆盖整套记录。

```sh
adb -s SERIAL install -r adapters/android/build/outputs/apk/debug/AnimationLab-debug.apk
python -m tools.android_stress --serial SERIAL --cycles 100 --recreates 20 --out out/NAME/stress.json
python -m tools.android_drag --serial SERIAL --out out/NAME/drag
python -m tools.android_budget --serial SERIAL --out out/NAME/budget
python -m tools.android_recovery --serial SERIAL --out out/NAME/recovery
python -m tools.resource_probe --serial SERIAL --budgets BUDGETS_JSON --out out/NAME/resources
python -m tools.android_pixels --serial SERIAL --out out/NAME/frames
python -m tools.android_trace --actual out/NAME/frames --reference out/NAME/reference
python animctl verify --case all --reference out/NAME/reference --actual out/NAME/frames --out out/NAME/verify
python animctl capture --serial SERIAL --budget-bytes BYTES --out out/captures/NAME.json
```

两台采集完成后执行 `python animctl benchmark --target android --runs 5 --seconds 60`。保留原始 CSV 和温控记录。缺少 EGL 时间戳、预算或真机时不得签收。固定采样 PSS 最大值只能证明采样点的占用。核对独立连续测量和重建次数，确认拒绝传感器权限后拖动仍工作。检查历史降级或故障是否在本次构建复测，原始与恢复证据一起保留。

## 人工复核与签收

M17、resources 和 recovery 的 PASS 证据均指向整套采集的设备子目录下的 summary.json。按原相对路径一并保留 stress.json、drag/report.json、budgets.json、resources/report.json、recovery/report.json 和 budget/report.json。签收工具核对摘要、预算、设备、构建、重建次数、拖动、资源释放和故障恢复。仍须人工检查连续峰值记录、降级原因与恢复画面，不能仅凭 COLLECTED 签字。

拖动检查使用竖屏专用设备。当前应用不申请传感器权限，工具只读检查包信息，不变更系统授权。上滑、下滑、再次上滑后，各观察超过一个自然摆动周期。以彩带右侧区域的上下极值中点衡量位置，两次反向位移均须达到屏宽的 10%。该值用于排除自然摆动干扰。此检查覆盖未授权状态，未触发系统拒绝弹窗。

如需为评审者导出同一份视频，安装带 libx264 的 FFmpeg 和 ffprobe，执行 `python -m tools.review_clips --device-dir out/same-build/DEVICE_ID --out out/review`，将 DEVICE_ID 换成实际设备子目录名。工具核对截图、时间戳、轨迹与报告，再按每秒 30 帧编码并回读核对帧数和分辨率。两位评审者各自观看同一 index.json 对应的视频，单独记录分数与帧号。视频仅供动作评审，像素验收仍使用原始 PNG。模拟器导出仅供预审。

1. 使用 [cards.json](cards.json) 逐张核对原理、适用及排除条件、成本模型和验证设计。在 notes 写明依据和未解决问题。检查研究方向是否被错误描述为已支持功能。
2. 两位评审者各自独立观看同一构建、同一输入的画面。用 [ratings.json](ratings.json) 汇总各自的预备、节奏、重心、跟随和衔接评分，每项 1–5 分。任一项分差 ≥2 时在 rechecked 的同名字段填写回看帧及结论。任一项均值低于 3 不通过。
3. 由未参与实现的复跑者填写 [clean-room.json](clean-room.json)，记录实际环境、日志路径、完成的场景与结果。复跑者须与该项 reviewer 一致。仅在全新目录完成复跑后才能将 fresh 改为 true。
4. 在签收表中绑定同一提交、实际执行命令、结果、复核人和证据。path 相对签收表所在目录，sha256 按文件原始字节计算。保留未通过或缺失项。执行 `python animctl release-check --manifest release-manifest.json`。退出码 3 表示证据不全，1 表示验收失败，2 表示输入或依赖问题。只有 0 可进入签收。
