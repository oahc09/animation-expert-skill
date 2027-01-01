# 两类容易把数字算好的样本：分趾与麦克风风噪

## T01：可选的分趾识别，不改旧几何算法

旧算法在牛的相对身高 9.5% 截到八个闭环，不应靠“留下最大的四个”就发骨架。新选项 `fit-four-foot-rig --method compound-sections` 要求常规四层中的三层已明确有四个独立脚印；在异常层上下最多 3% 身高内必须各能独立确认四个，副环必须在对应脚的邻域而且总面积很小。否则仍返回 REVIEW，不补猜。单测覆盖持续的第五/多余触地点、短时却远离脚的碎片、缺腿和旧输出不变。

在原先已看过的八只 [CC0 角色](https://github.com/trebeljahr/quaternius-showcase/tree/e47a86cdc6a7c57ea8c8e515602953da2e24c50e/public/glb/animals_pack) 上重新测量：**输出 6/8 → 8/8**。牛、雄牛各得到 10/14 正确枢轴、5/9 正确变形边；两者均有四个后腿枢轴待修。另六只默认方法输出完全不变。八只删掉一条前腿后均被拒绝。8 份 glTF 经真实 Three.js 读回并各拖动、复原 4 个独立控制节点；只证明这套坐标和拓扑，不证明蒙皮或 IK 动画。

**扩大覆盖有代价。** 原选择性输出 78/84 关节、48/54 边；计入两个较难样本后为 **98/112（87.5%）、58/72（80.6%）**，不是全类达到 90%。[逐模型结果](../reports/v1.0.1/host/compound-hooves/eight.json)保留所有未命中项。开发者已看过这八个角色，只用于回归，不是新的盲测。预测先全部落盘，再读取作者骨骼评分。原输入准备见前次家族校准。

```sh
python -m tools.compound_hoof_case INPUT_ROOT NEW_OUTPUT PATH_TO_THREE
```

## T19：十个风噪文件只有六条不同录音

来自 [RWTH Aachen 主办方及许可](https://www.iks.rwth-aachen.de/forschung/tools-downloads/databases/wind-noise-database/)的 wind noise database v1.0（2014，MIT）。整包 SHA-256：`d32bfa809ce4ab759613ce1abab3027a4e5e428b2e972d65dce1f389114cc222`。初次直接回放被原语料重复检查拒绝。按实际采样率与 PCM 字节计算后，四个标为 varying 的文件均与对应 constant 的 WAV 音频完全相同。[别名与指纹](../reports/v1.0.1/host/signal-corpus/rwth-intake.json)。没有拆小段增加样本数，也没有改检测阈值。只用现有 SignalBus 回放六条不同录音：[四条室内各 30 秒、两条室外约 107.5/113.2 秒，误报 0/6](../reports/v1.0.1/host/signal-corpus/rwth-result.json)。室外强风文件实际 WAV 头是 48 kHz；其余 16 kHz，按各自的实际速率直接输入。

没有真实主动吹气阳性，漏报率**不可计算**；同一项实验不是六个人或六台手机，还没达到任务书所需每类至少 30 段，也没完成设备的延迟与功耗测量。这里只提供指纹/汇总，不重新分发原始音频。

```sh
python -m tools.prepare_wind wind_noise_database.zip --out out/rwth-originals
python -m tools.signal_corpus out/rwth-originals/manifest.json --out out/rwth-results.json
```
