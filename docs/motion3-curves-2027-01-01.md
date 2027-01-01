# Motion3 参数曲线：区分曲线、模型范围与写入顺序

**已验证的是无声动作的标量采样，不是 Live2D 模型渲染。** 用 [Live2D 官方 Haru 示例](https://github.com/Live2D/CubismWebSamples/blob/b7d5a30d92e545d06fa85fc3732fd7b3ac06be84/Samples/Resources/Haru/motions/haru_g_idle.motion3.json) 的固定版本，只读公开的 idle 曲线。原文件 10 秒、63 曲线（42 参数、20 部件透明度、1 模型字段）、296 段、785 点。没有获取声音、贴图、MOC、SDK 或打包原曲线。

- `compile_clip` 识别线性、三次、阶梯、反向阶梯。使用目标+ID复合键、实际分段数和控制点数；显示帧率不参与时间查找。精确时间位于键边界时进入下一段。限制控制时间的曲线按归一化时长计算；非均匀曲线须反解横坐标再求 y，对不在已支持范围的非单调控制时间明确拒绝。
- 官方[曲线分支与键边界](https://github.com/Live2D/CubismNativeFramework/blob/34797240210b2ad77a17c7ab43aa6fb83be88a95/src/Motion/CubismMotion.cpp#L217-L253)是实现依据。以线性遍历原始数组、独立 de Casteljau 求值为数学对照，全片 60 Hz 采样加每个键两侧，共 38,711 次，最大标量差 5.33e−15。这个文件只覆盖受限贝塞尔；无约束非均匀曲线另用手工函数生成 101 个由参数到时间和值的精确对照点，不声称是官方全部格式符合性认证。
- `SetParameterValue` 的[直接写入](https://github.com/Live2D/CubismNativeFramework/blob/34797240210b2ad77a17c7ab43aa6fb83be88a95/src/Model/CubismModel.cpp#L275-L306)先处理范围再混合；[motion 更新](https://github.com/Live2D/CubismNativeFramework/blob/34797240210b2ad77a17c7ab43aa6fb83be88a95/src/Motion/CubismMotion.cpp#L465-L516)通常先求包络再写入（循环参数另有预处理）。这两种入口不能偷偷共用同一裁剪次序。例：旧值 0、请求 3、范围 [0,1]、权重 0.5，直接写出 0.5，motion 得 1。
- Haru 的 ParamAngleX 原动画约 −4 至 14，这**不是**模型允许范围。为诊断故意由测试宿主声明 [−4,4]，权重 0.5，601 个时刻中 179 个可区分两种顺序，最大差 2；原 Haru 模型数值范围**未核实**。公开模块要求调用方显式传参数上下界，未知绑定或 Model/PartOpacity 不当作已经应用。
- 不含播放队列自动淡入淡出、嘴形/眨眼模型组传播、渲染、音频或闭源 Core。原文件并未随仓库发布，只有统计、测量与独立算法。若产品需实机 SDK/商用发行，应另行取得相应许可；参见[样例许可](https://github.com/Live2D/CubismWebSamples/blob/b7d5a30d92e545d06fa85fc3732fd7b3ac06be84/LICENSE.md)。

```sh
python -m unittest tests.test_motion3_clip
python -m tools.motion3_case --motion "$SILENT_HARU_IDLE" --out out/source-curves
# 对已有授权的其他文件使用，bindings 是 {"ParamAngleX":{"value":0,"min":-20,"max":20}}
python -m tools.motion3_clip --motion "$MOTION" --bindings "$BINDINGS" --seconds 1.25 --weight 0.5
```
[逐曲线数据与摘要](../reports/v1.0.1/host/source-curves/report.json)。
