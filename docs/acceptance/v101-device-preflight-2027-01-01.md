# v1.0.1：两台物理 Android 的先决检查
**当前未签，不等于真机已通过。** 同一候选 SHA，优先一台 Adreno、一台 Mali；测试者应持有设备授权，不能把开发主机或模拟器结果当作设备证据。

## 最小构建与设备预检
从候选分支固定提交新 checkout，装仓库规定的 Python 依赖、JDK 17、SDK 35、NDK 29.0.14206865 和 CMake 3.31.1。正常执行：

```sh
git rev-parse HEAD
python animctl doctor --check sources,assets
python animctl build --target android
python -m tools.notices --apk adapters/android/build/outputs/apk/debug/AnimationLab-debug.apk
```

保留 APK、SHA256 与资产清单，一次构建供两台设备使用。仅有 Java 编译或主机 C++ 测试不能替代该 APK；当前云端没有 Android 工具链完整配置或授权设备，未生成本轮物理 APK。**以下命令由授权设备测试者执行**，并非已运行的设备操作。每台设备独立保留结果，SERIAL 是持有人本地 adb 设备编号；报告中使用现有脚本摘要化标识，勿公开设备序列号。

```sh
adb -s SERIAL install -r adapters/android/build/outputs/apk/debug/AnimationLab-debug.apk
python -m tools.device_suite --serial SERIAL --identify
python animctl capture --serial SERIAL --runs 1 --warmup 1 --seconds 3 --budget-bytes REGISTERED_D_BYTES --out out/preflight/DEVICE.json
```

短跑不是正式 60Hz 性能验收。先看 capture JSON 及相邻原始 CSV：physical=true、实际 GL_RENDERER 为实体 Adreno / Mali（而非 SwiftShader/软件模拟/GLES 虚拟化）；APK 摘要相同；GL 层 egl=true，真实 frameId、渲染完成和实际 present 时间为有效且单调的数字，start ≤ complete ≤ present，displayed 与样本数一致。任意设备不支持，停止长时间性能宣称但仍开展功能和兼容验证。当前 MainActivity 为 GLSurfaceView；[Perfetto 官方文档](https://perfetto.dev/docs/data-sources/frametimeline) 明确 FrameTimeline 不支持 SurfaceView，不可拿 Activity 的 UI window timeline 充当此动画图层真实显示时间。优先现有 EGL_ANDROID_get_frame_timestamps；替代真实动画层呈现需要确证对应 Surface/图层并独立验证，或校准高速摄像及输入时钟同步，不能把 rAF/Choreographer、帧提交回调或渲染完成当 present。不要把预检一次 3 秒填进正式五轮。

确认校准功率仪可用、有可冻结的输入/功率/实际呈现时钟，才按[同工负载入口](../physical-evidence-entry-2027-01-01.md)进行30分钟各组功耗测试。否则在 T17 保留实际无功耗证据状态；其他设备功能、截图、恢复和 60Hz 性能独立运行。按[设备手册](README.md)预登记内存预算及电源、刷新率、亮度、温度，执行完整 device_suite 及 benchmark，5 轮交错各60秒、预热15秒，不更改指标。

Android14+ 另测 [predictive-back](../android-back-to-device-2027-01-01.md) 的真实系统开始/反向拖动/取消/提交，以及切后台后复位。API33仅完成回退不是API34进度证据。权限拒绝和触控备选独立检查。提取系统日志不允许收集无关应用或私人标识。设备持有人记录屏幕导航与实际录制；未经授权不操作外部主机。

## 签收
两机、GPU 型号、同 APK/输入/资产、真实功能回放、物理时间与能耗、比较条件和两台负责人签名按原 49 条账本复核。不得因缺仪器、硬件或原始呈现而降低阈值。独立技能与真人录音仍走[现有分权流程](v101-independent-review-2027-01-01.md)；本清单只是设备入口预检，不替代签收。
