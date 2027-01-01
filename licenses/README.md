# v1.0.0 第三方来源与分发清单

## 研究引用

[sources/lock.json](../sources/lock.json) 保留 24 个固定版本的仓库、文件、符号、行号、blob、许可路径与 SHA-256。用仓库名、commit 和 licensePath 定位上游文本。运行 `python animctl doctor --check sources` 联网复核。S16 另记文件头的 BSD 条款，项目级许可与单文件声明分列。S17 记录规范的 CC-BY-4.0 声明。S12、S13、S24 只保留 Spine 研究链接与笔记。上游文件和研究缓存不进入发布包。

## 原生代码与 APK

[原生声明](native/THIRD_PARTY_NOTICES.txt) 记录实际 CMake 提交。研究索引的 S02 和构建使用的 libwebp 来自不同提交。以下清单以 cmake/images.cmake、cmake/rig.cmake 的下载摘要为准。

|依赖|证据与处理|
|---|---|
|libwebp|BSD-3-Clause，保留 COPYING 与 PATENTS|
|stb_image、GLM|各取 MIT 许可选项，保留作者声明|
|cgltf|MIT，另附内嵌 jsmn 的 MIT 文本|
|nlohmann/json|3.12.0，MIT，附锁定提交的 [LICENSE.MIT](json-MIT.txt) 与单头文件作者列表|
|Android NDK|29.0.14206865，构建时从已安装的 NDK 复制 NOTICE 与 NOTICE.toolchain|

CPU 构建后运行 `python -m tools.notices` 对照五项原生库。手动升级依赖时先复核新版本，按需更新独立的 JSON 许可文本，再运行 `python -m tools.notices --write` 并检查差异。APK 的 assets/licenses 包含原生声明及 NDK 两份声明。在装有 Pillow 的环境运行 `python -m tools.notices --apk adapters/android/build/outputs/apk/debug/AnimationLab-debug.apk`，对照 [四场景 APK 核查记录](../reports/android-scenes/apk-notices.json)。A 的 60 张构建裁片按原图集逐像素核对，其余资产按文件字节核对。如单独分发 CPU 二进制，附带原生声明并复核目标平台运行库。

## 工具和素材

- Gradle Wrapper 8.11.1 随源码保留 [LICENSE](gradle-LICENSE.txt) 与 [NOTICE](gradle-NOTICE.txt)，来自对应发行包。Android Gradle Plugin 8.9.0 为构建依赖。TypeScript 5.9.3 的 Apache-2.0 声明见 adapters/web/package-lock.json。工具安装目录不分发。
- 本机 Python 环境依赖版本及各包许可文件见 [元数据快照](python-packages.json)。OpenCV wheel 另含第三方许可，NumPy wheel 有多个组件许可。仅提供安装清单，不打包 wheel、虚拟环境、Node 依赖目录、FFmpeg 或 SDK。
- fixtures/images 与 fixtures/rig 的演示素材分别由同目录 generate.py 创建。场景图形、角色和动作由 tools/scene_art.py、tools/scene_assets.py、cases/lamb.json、cases/lamb.hpp 和 cases/replay.cpp 定义。A 的冻结输入仅含原创背景和透明图集。测试动画不使用商业角色或第三方动画素材。

本记录覆盖依赖声明与资源比对。发布前还需按冻结的实际交付包、目标运行库和同一提交独立复核，完成签收表的 licenses 行。
