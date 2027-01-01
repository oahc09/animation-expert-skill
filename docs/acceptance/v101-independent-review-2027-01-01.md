# v1.0.1 独立验收交接

**状态：未签。** 开发方可以准备冻结工具和真实刺激材料，不能替独立出题者、两位视觉评审或真机实验室填答案。运行一次工具不是签收。使用固定候选 Git SHA、版本 2 的 2026-12-31 任务书及同一批证据；[49 项当前宿主证据](../v1.0.1-live-gates-2027-01-01.md) 逐行给出数据、未验和复跑方式，[逐项复核范围](v101-clause-index-2027-01-01.md) 给出要对照的计划章节。未通过的宿主条款与只能由外部完成的条款分开报告。

## 技能：111 道新题，不是复跑旧 24 题

1. 在与实现者、答题者分离的目录和账户，由独立出题者为 37 单元各出算法、选型、定位题各一，使用未在知识卡、公开回归、演示或开发过程中出现的新素材。旧 24/10 保留作回归，不能拿来计入 111。事先冻结题意、可用资料、样本来源和书面评分细则；程序可发现重复文本和编号，不能判断改写后的同题或证明持有人身份，由出题负责人核对。
2. 输入 JSON 顶层为 `holdoutExaminedBy, questions`。每题字段为 `unit,kind,prompt,sampleId,author,expected,rubric`；类型为 `algorithm,selection,diagnosis`，rubric 有 `correctness,source,verification,limits` 四条文字条件。不要在题干写答案或带身份的路径。用匿名点名/参与者代号即可，不收集姓名、邮箱、序列号等隐私。以下均为**应由授权的独立人员执行**的命令，不是已跑的正式考试：

```sh
python -m tools.independent_review prepare-blind --source EXAM.json --revision SHA --implementer DEV --solver SOLVER --public solver/questions.json --private restricted/key.json
python -m tools.independent_review verify-responses --questions solver/questions.json --answers solver/responses.json --revision SHA
python -m tools.independent_review verify-grades --private restricted/key.json --questions solver/questions.json --answers solver/responses.json --marks jury/marks.json
```

3. 答题方只拿公开包（SHA + 乱序匿名题号和题干）和明确允许的资料。不能访问出题/答案目录或仓库内公开夹具的答案作为盲题真值。答卷含 revision、questionSetSHA256、responses（id、response）；原文冻结后给独立评分者，不能按评分倒改。禁止提交答案密钥到 GitHub 或同一共享盘。文件权限只为防误操作，不等同于独立身份/第三方时间戳；由实验组织方按权限定向分发并存证。
4. 评分者不得与实现者、出题者、答题者重合。冻结 marks 包含 revision、answerSHA256、judge、grades（每项 id、points、fabricated、evidence；evidence 指向授权范围内的原始评分记录）。权重 40/20/25/15；每题建议至少 80；编造来源、实测或许可结论一票退回。全过仍仅得到待核验状态，不代签。

## 两位视觉评审：同机位、同帧序、同输入，独立评分后再揭盲

用真实 B 源回放可先复刻一组材料：`python animctl replay --case B --seed 42`，再运行 `python -m tools.visual_review_source --trace out/replay/B/trace.json --out out/B-review`。同一摄像机、同一触摸、768×960、30fps、每组 51 帧；一版无预备/伸缩调制，另一版有。此素材只覆盖 B 的一个触摸动作，不能代表全版。其他要求的可见状态和艺术性暂停/运动弧线要用相应真实时序逐项补充，静态拼图不能替代时序。

独立保管人核对 `source.json` 中同一场景的两组原始 PNG、时间和视口，补填两个独立 reviewer 代号与实现者清单。运行为两位评审共用的匿名播放顺序：

```sh
python -m tools.independent_review prepare-visual --source SOURCE.json --revision SHA --public raters/visual.zip --private restricted/visual-key.json
python -m tools.independent_review compare-ratings --mapping restricted/visual-key.json --ratings first/scores.json second/scores.json
```

评审员只拿匿名包。用其中 fps 按顺序播放每个 A/B 组，不缩略、不跳帧；分别对预备、节奏、重心、跟随、衔接打 1–5 分，记录原始具体帧与停顿/弧线意图。包会删除 PNG 的身份元数据，保留 RGBA 像素；画面本身若带水印或字样，须更换同内容的无标识授权序列，不能靠裁图改构图。两份不可互看的评分独立保存后才允许揭盲。每报告含 rater、packSHA256、revision、ratings（pair、letter、scores）；scores 维度名见包中 score-sheet.json。不足 3 分退回；任一维度分差≥2 要回看原帧、保留两份原始评分与复查意见。拒绝用审美分盖过穿帮、错层、脚滑或错误事件。

## 物理设备与其他外部门槛

- 两台独立 Android 实机优先 Adreno / Mali，不能用同一台不同渲染器冒充两台。执行前冻结 APK、资产、60Hz、分辨率、亮度、网络、供电方式、温度和预算。预热≥15s，交错基线/实验各 5×60s；保存 CPU 与整帧 P95、超周期比例、PSS、可达刷新挡位及实际 GPU/呈现记录。真机脚本入口见[既有设备手册](README.md)。不要用软件 EGL 或 rAF 填真机数据。
- 固定质量/自适应各≥30min；同一仪器或校准计数器、同样输入。看厂家允许的温控转换与恢复、静置节能是否超出不确定度、互动延迟是否增加超过一个刷新周期。缺测量能力记 BLOCKED，不把预测节能量当数据。记录回退及漏事件。
- T19 的语音、吹气、风噪各至少 30 段；录制者同意，按录制者和设备隔离后再测。拒绝权限应正常走触摸替代；未经授权不收集或上传原始音频。
- 独立负责人只读复跑单一提交与单一清单，验输入许可、逐条查看失败与缺证据。完整原始记录在授权持久位置冻结；对外只传播非敏感摘要。未提供的项目分列 NOT_RUN / BLOCKED，不合并发布。

本仓库已实际验证的只是工具和材料：[51 帧/侧的匿名化前刺激清单](../../reports/v1.0.1/host/review-material/stimulus-inventory.json)和[Chrome 本地文件真实播放](../../reports/v1.0.1/host/review-material/viewer-check.json)。首版控件流式高度使图像自 y=125.875px 开始，多截一行；改成整数排版后，两侧第 10 帧的完整 768×960 RGBA 同原始 PNG 逐字节一致，零网路请求，实播到末帧。测试分配不是真实两人评分。
