# 动画打断与零步迁移：三种策略不可混成一个权重

**Spine，按属性算。** [固定源码的混出链与保持策略](https://github.com/EsotericSoftware/spine-runtimes/blob/0cc0803ea7003a51a1939b87262c8bedb4986494/spine-ts/spine-core/src/AnimationState.ts) 把连续属性的首次写、重复写、保持、交给后继释放分开，事件另受方向和阈值控制。我们读取 [Raptor 4.2.22](https://github.com/EsotericSoftware/spine-runtimes/blob/0cc0803ea7003a51a1939b87262c8bedb4986494/examples/raptor/export/raptor-pro.json) 的 walk/jump/roar 三段真实旋转轨写集合，不改变源件。六种排列共 620 次混出属性写入与独立集合划分相符；把所有属性都按最近一次混合进度淡出，会在其中 262 次给错权重。这验证属性关系，不是商业运行时对拍、不包含完整角度求值。我们的通用动画打断策略从当前已显示姿态及速度衔接，不假装是该厂商的相同规则。

**Rive，零时间也可能有活。** [官方状态机](https://github.com/rive-app/rive-runtime/blob/b54941983daf40b74ab4645605c107b55e20054d/src/animation/state_machine_instance.cpp) 有零时间依赖传播。[原始单测](https://github.com/rive-app/rive-runtime/blob/b54941983daf40b74ab4645605c107b55e20054d/tests/unit_tests/runtime/state_machine_test.cpp) 提供纯状态迁移及单触发器夹具。实际采用固定官方 WebAssembly 2.61.0、Chrome 159、无声音、禁用外部请求。在 3 个新实例分别直接调用、通过本库驱动、错误跳过所有零步。前两路在 13 个检查时刻的状态变更通知、事件数及 128×128 画布逐帧相同。触发器在零时间立即改变 1,824 个像素；接下来的重复零步无回调、像素不动。另一黑白星形到时切换 3,038 个像素，非透明像素的平均亮度由 0 至 255。相同动画名可以出现在不同状态，不能据名字删除合法通知。宿主主动调用 `markDirty()` 表示其他依赖改动；本工具不伪装成完整 .riv 解码器。通用原生图的 16 步保护上限也不是 Rive 内部循环的规则。

```sh
python -m unittest tests.test_property_chain
node adapters/web/check-rive-driver.mjs
python -m tools.property_chain_case /path/to/raptor.json --out out/mixed-properties.json
python -m tools.rive_transition_case /path/to/pinned-fixtures-and-npm --chrome /path/to/chrome --out out/rive-probe.json
```

Rive 案例目录需含 `transition.riv`、`triggers.riv`（原测试夹具名分别为 `state_machine_transition.riv`、`state_machine_triggers.riv`）、`node_modules/@rive-app/canvas-advanced@2.61.0`。工具校验源 Git blob；元数据和观测值可以复核，原资源与 WASM 不随包分发。[Spine 数据](../reports/v1.0.1/host/mixing-sources/spine.json) · [Rive 数据](../reports/v1.0.1/host/mixing-sources/rive.json)。
