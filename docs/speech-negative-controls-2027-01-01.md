# T19：真实讲话是否误触吹气

[OpenSLR SLR1 官方来源](https://www.openslr.org/1/) 授权说明为“没有正式许可证，可用于任何目的”；资料由一名匿名贡献者提供。60段独立原录音均是同一个人讲希伯来语的“是/否”，单声道8 kHz，每段8个词。只提交派生统计、时钟和文件指纹，不复制原录音。录制设备未知，没有训练或调整阈值；**同一人的60段不是60位独立受试者**。

按各 WAV 原采样率送入候选中真实的 `AudioFeatures → SignalBus`（256样本窗、128样本步长），结果：60段中0段触发吹气，记录每段的持续时间和分析窗数。对这些原录音的片段级误报为0/60，不代表所有语音，也不代表16kHz手机麦克风；没有吹气阳性输入，漏报率不可测（JSON 为 null）。独立人群、真机录制、30段定向吹气、30段风噪、实体输入到呈现延迟和独立混淆矩阵仍缺。回归里的测试音和静音只测管线，绝不计入该语料。

```sh
# 获取指定官网 4.5 MiB 的纯语音数据（sha256 固定在准备工具中）
curl -fL https://www.openslr.org/resources/1/waves_yesno.tar.gz -o waves_yesno.tar.gz
python -m tools.prepare_slr1 waves_yesno.tar.gz --out out/slr1
(cd adapters/web && npm ci --ignore-scripts && npm run build)
python -m tools.signal_corpus out/slr1/manifest.json --out out/slr1-first-run.json
```

同一入口可以读取获得合规授权的实录：`{"clips":[{"id":"take-1","file":"relative.wav","label":"wind","group":"匿名录制者编号","device":"匿名设备编号"}]}`。支持 speech/blow/wind/silence/covered，检测事件是正类；只支持原始单声道 PCM16，不重采样、不判断语种或身份。已有结果不得覆盖，重复音频不可重复计数。要做盲测，题库保管人与录制者需事先冻结样本/标注，分割人员和设备；本工具不会因此自动签收。[60段明细](../reports/v1.0.1/host/signal-corpus/slr1.json)。
