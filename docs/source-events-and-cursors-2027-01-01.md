# 具名帧事件与长曲线采样 · 2027-01-01

在已有 `import-check` 的 DragonBones 5.5 JSON 中，可读 non-loop/有限圈/持续播放剪辑的顶层 `frame[].event`。结果为数据，不会播放音频或执行外部脚本。骨骼数据仍由原导入器负责。旧二进制 DBDT 不悄悄扩展能力；复杂 action、sound、骨/槽专属事件和多事件对象均不宣称支持。

**原始观察。** 将原创 8 帧片段实际交给 [固定版 ActionTimelineState](https://github.com/DragonBones/DragonBonesJS/blob/07615912ecb360437bc2eb7506cce46f49347094/DragonBones/src/dragonBones/animation/TimelineState.ts) 和原 Armature；注册 frameEvent 接收端，不在测试里模拟派发。5 种时序共 43 次推进。逐步正放、倒播、暂停、到达末尾及换圈的 **42 次小步**，名称、键时间、顺序均与独立播放器一致。[实验原始回调](../reports/v1.0.1/host/source-events/oracle.json) · [逐步差异](../reports/v1.0.1/host/source-events/comparison.json)。

**不要合并两种语义。** 同一帧一步推进 25 帧时，官方此例只发 3 个回调；完整遍历经过的三个周期则有 9 个。`policy='source-small-step'` 对单步跨越整圈显式返回 `SUBSTEP_REQUIRED`，调用者须拆步，不能把完整枚举的 9 个标为官方结果。通用完整模式支持正向 (a,b]、反向 [b,a)、静默 seek、倒放禁用、有限圈末尾、首帧由调用者独立触发；超预算只返回指定条数和完整总数，不丢失这个区别。

**生产入口。** 在任一安装了项目 Python 包的工作目录：
```python
from tools.dragonbones_asset import decode
from tools.source_frame_events import EventTrack
clip = decode(open("character.json", "rb").read(), [])["clips"]["pulse"]
track = EventTrack(clip["frames"], clip["events"], clip["playTimes"])
print(track.events(0, 5))  # 精确整数，单位是源帧
```

Web 的既有 `ScalarTrack.sample` 现在走二分；新增 `cursor()` 分配独立快照，连续播放按键前进，后退/长跳转自动二分。原采样器仍可看到调用者对原数值数组的合法修改，游标快照不受干扰。`Timeline.events` 改按离散秩枚举所需事件，无须复制并倒转全体标记。额外测试 1,681 对正/负时间区间×四种返回上限、重复边缘标记、7,003 个顺序与散乱位置、互不干扰游标；Python 另用 4,096 种有限/无限区间暴力枚举核对。

**同机实测，非设备直出 FPS。** 原云端在一个 Node 进程加载上一候选和本次构建，每种条件 8,192 键、2,300 次查询，五遍中位数：[每遍毫秒数](../reports/v1.0.1/host/source-events/timing.json)。顺序：旧 43.62、二分 0.77、游标 0.32 ms；随机：旧 12.68、二分 0.40、游标 1.03 ms。两组查询序列不同，不应横向对比其绝对用时；同组各实现累加值精确一致。随机访问直接二分优于当前快照游标，不能声称游标总是更快。

复验（固定源的准备方法见 [原运行时锁](../docs/dragonbones-inheritance-2027-01-01.md)）：
```sh
node tools/dragonbones-event-oracle.mjs "$DBSRC" fixtures/rig/source-frame-callbacks.json out/events-source.json
python -m tools.compare_dragonbones_events fixtures/rig/source-frame-callbacks.json out/events-source.json out/events-compare.json
python -m unittest discover -s tests -p test_source_frame_events.py
npm --prefix adapters/web run build && node adapters/web/check-source-timeline.mjs
node tools/benchmark-track-cursor.mjs "$BASELINE_MODULE" adapters/web/dist/timeline.js out/timing.json
```
