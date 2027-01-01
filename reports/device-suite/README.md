# Android 同版采集与重建记录

## 修复版完整回归

APK SHA-256 为 `1e7887ba77854b5196c7b4cac58f72e1f7e171d2aa21641fb22ba3114a42668d`。在 emulator-5580 上运行 `python -m tools.device_suite --serial emulator-5580 --out out/device-final`。退出码 3。四个场景的联合验证均只缺真机证据。未预登记内存预算，未采集双真机性能，不给出性能结论。

[同版记录压缩包](emulator.zip) 包含 APK 资产清单、采集摘要、61 份经摘要校验的记录和 4 份单独补采的拖动证据。逐帧原图保留在本机 out/device-final/5e6f2505624f/frames。拖动补采使用同一设备和 APK，文件位于 supplement/drag。后续运行已将该步骤并入整套采集。

|预审视频|帧数|变换|关键点|事件|最低关键区域像素达标率|
|---|---:|---:|---:|---:|---:|
|[A](review/A.mp4)|97|0|97|3|100%|
|[B](review/B.mp4)|211|4220|1055|7|99.47%|
|[C](review/C.mp4)|121|3872|0|14|99.58%|
|[D](review/D.mp4)|211|4431|1477|16|99.20%|

[视频索引](review/index.json) 记录每段视频和轨迹摘要。原始截图每秒 30 帧，视频按相同节奏编码供预审，未经人工打分。最大关键点误差 0.7072 px 以内。像素比较使用原始 PNG。

切换及前后台各 100 次，Activity 重建 20 次，GL 创建和释放各 121 次，销毁 21 次。无传感器授权时拖动最小反向位移占屏宽 18.83%，未弹出授权请求。5 种资源配置共 15 次释放，自有对象残留为零。4 组故障的 29 项检查通过。D 的 41 对预算采样中两级降级分别影响 9 和 11 帧，恢复后画面一致，3 个逻辑事件均保留。

## 新目录复跑

[本机复跑记录](../rehearsal-final.zip) 包含 716 个输入文件的摘要、环境、12 个步骤及日志、CPU 与四场景验证报告。12 步均返回 0。使用本机既有工具链、Python 环境和经校验的五份依赖源文件，尚缺独立人员复跑。

新目录构建的 APK 摘要为 `d7f63a23a19d1184646e12d5af71c50eea115b61b1a81e928a463fa8b79adea5`。两份 APK 的文件清单相同，解压后有差异的是 arm64-v8a 和 x86_64 下的 libanimlab.so，均包含各自构建目录的绝对路径，未证明两份二进制等价。设备实测 APK 单独保存在 out/device-final/AnimationLab-debug.apk。两次构建的证据不合并签收。

## 修复过程

设备为 API 37 x86_64 模拟器，SwiftShader。所有数据均为诊断，未签收。复跑见 [独立复核手册](../../docs/acceptance/README.md)。

[重建日志与原始计数](recreation.zip) 按实验分目录保存。before/summary.json 是早期采集索引，对应 out/same-build，原始文件留在本机。APK e553bcabe3db 的四场景共 640 帧，仅缺真机证据，60 个文件摘要核对一致。旧版压力测试的标准输出覆盖了 stress.log 首段，后续已拆分日志。该轮没有执行 Activity 重建。

|目录|观察|
|---|---|
|activity-check|原版首次重建后，单矩阵窗口误差 0.190 m|
|activity-storage|尝试每次重新分配存储，旧实例销毁日志晚于新实例首帧，测试等待超时|
|activity-order|允许异步销毁日志前后浮动，三矩阵窗口仍出现 0.821 m 误差|
|activity-finish|对分批写入执行 glFinish 后连续重建 20 次通过|
|activity-swift|仅 SwiftShader 分批路径使用 glFinish，连续重建 50 次通过，GL 创建和释放各 52 次，销毁 51 次|

最后一次使用 APK 1e7887ba77854b5196c7b4cac58f72e1f7e171d2aa21641fb22ba3114a42668d，执行 `python -m tools.android_stress --serial emulator-5580 --cycles 1 --recreates 50 --out out/activity-swift/stress.json`。同一进程通过 NEW_TASK 和 CLEAR_TASK 替换 Activity，每次确认旧实例在途与待绘制数据归零、新实例执行反馈验证并绘制。51 次初始化各测 6 条路径，每条 100 个采样、130 个顶点。306 组最大误差 1.249e-7 m，阈值 1e-4 m。尚不能据此确定驱动内部原因。真机仍使用原有同步栅栏，需独立验证。
