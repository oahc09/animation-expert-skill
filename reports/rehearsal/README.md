# v1.0.0 本机新目录演练

仓库中的报告与 [后续复跑压缩包](../rehearsal-final.zip) 使用 `$HOME` 和 `$PROJECT` 代替本机用户目录和工程路径。步骤摘要与签收表按脱敏后的文件字节计算，测试结果及当时的输入快照保持不变。

本机 12 步均通过。复跑使用 706 个文件的[输入快照摘要](inputs.json)、既有 Python 虚拟环境、系统工具链、Gradle 下载缓存和 5 份经 CMake 校验的依赖原文件。没有复制已有二进制、回放、node_modules 或构建目录。[步骤与日志摘要](summary.json) 记录命令、环境、返回码和 APK 标识。本次没有独立操作人员或冻结提交，不能作为正式签收。

|检查|结果与记录|
|---|---|
|来源、资产与运行环境|[24 份来源匹配，552 项资产匹配](doctor.log)|
|单元与负例|[6 项 Python 测试通过](unit.log)，故障注入预期产生的 FAIL 与 BLOCKED 均由断言核对|
|专家评估|[路由 30/30，拒绝 10/10，四套诊断与反推回归](evaluate.log)|
|CPU 与 TypeScript|[CTest 8/8](tests.log)，[详细输出](ctest.log)，[TS 时钟和轨道](web.log)|
|综合场景|[A–D 共 640 个采样点](replay-summary.json)，[运动轨迹](motion.log)与[独立图像对照](images.log)均通过|
|Android|[Gradle 40 个任务执行成功](android.log)，[72 个 APK 资产及原生声明](notices.log)核验通过|

Android 构建日志有 SDK XML 版本及重复 platform-tools 目录警告。原始 CTest 中文时区日志保存在 [ctest-original.log](ctest-original.log)，ctest.log 转为 UTF-8。演练后更新了发布校验代码、对应测试、签收表、文档与换行规则。新的发布校验单测单独复测通过。

## 不同构建的证据

以下为 SHA-256 前 12 位，完整值见各报告。每份历史记录仅用于对应构建的诊断。

|构建|用途|
|---|---|
|b67ebe687fbd|[本次复跑 APK](apk-notices.json)，仅构建与包内容核验|
|ba9646de0895|[历史模拟器画面和轨迹](../android-trace/A.json)|
|a068021ede95|[资源释放与恢复](../android-resources/report.json)|
|2a95545096dc|[资源故障注入](../recovery-assets/report.json)|
|e553bcabe3db|[分批、CPU 回退和预算降级](../android-budget/report.json)|

后续按 [复核手册](../../docs/acceptance/README.md) 从冻结提交重跑。两台真机的场景、资源、恢复和性能测试均须记录同一 APK，保留原始采集。C 类知识卡、双人评分和独立复跑仍未执行。
