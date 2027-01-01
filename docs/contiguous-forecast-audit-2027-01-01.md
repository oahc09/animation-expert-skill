# 从录像还原运动：不要用挑选参数的帧给自己打分

同样一段轨迹，先分成**拟合、选模型、最终计分**三个互不重叠的连续时间段。前两段确定参数后写出 `frozen.json`；计分入口只读，不改写。既有局部匹配、ARAP、独立可编辑 Clip 保留不变。这个工具回答一个更窄的问题：已看到的位移是否足以支持短期恒速外推；不是补帧器，也不会把预测写回成实测。

| 实测内容 | 结果 |
|---|---|
| 原创 200 px 平移 | 初次选择的 30 帧训练窗口包含 7 帧真实遮挡，正确返回 UNKNOWN；改取遮挡后的 12 帧拟合、4 帧选模型、16 帧独立打分。速度 200.00 px/s，选模误差 0.289 px，最终 RMSE 0.264 px、最差 0.334 px。 |
| 参数稳定性 | 逐次删除 3 个相邻训练帧，四次重新拟合的速度范围 198.57–199.00 px/s。它是对漏掉局部时段的敏感性，**不是**统计置信区间，也不必包含原估计。原始轨迹只有像素取整精度。 |
| 能否发现预测错误 | 已冻结预测不变，把最后 16 帧的横坐标独立平移 60 px，RMSE 从 0.264 变为 60.001 px。整段无观测以及测试中间断一帧都不算通过。 |
| 真实源角色 Wave | 24 个采用首帧标记的 RGB 轨迹；遮挡后第 18–23 源帧拟合，24–27 选模型，28–33 实际计分。只在训练阶段和六帧未来有连续证据时给分，9/24 有完整可比结果；其余不填。 |

**轨迹自己吻合，不等于角色位置正确。** `head03` 的预测对跟踪点只有 0.557 px RMSE，对原作者刚性/蒙皮表面的连续深度投影却是 **4.711 px**；`hands21` 为 0.201 对 0.594 px。没有用测试帧改追踪器或重新选模型。使用第一帧种子、只看当前及过去图像的已有 local 跟踪，不使用尾帧锚点。因此这里**不能**用上一批两端约束 Dance 编辑的极小读回误差替代；也不应因为基准平移 ≤1 px，宣称所有复杂动作都 ≤1 px。源动画、相机和许可见[原角色证据](source-layer-budget-and-tracking-2027-01-01.md)。

[冻结参数](../reports/v1.0.1/host/parameter-audit/frozen.json) · [连续留出、原始表面误差、拒识与负对照](../reports/v1.0.1/host/parameter-audit/audit.json)

```sh
# 真实输入：每行的源时间 atUs、相机补偿后的 xy；未观测必须写 null。
python -m tools.track_parameter_audit freeze train.json validation.json --out frozen.json
python -m tools.track_parameter_audit score frozen.json future.json --out independent.json
# 从授权的同一原模型重跑全案例；原件不再发布。
python -m tools.visible_tracks_case --asset RobotExpressive.glb --clip Wave --truth ray --profile local --out tmp-wave
python -m tools.track_parameter_audit_case tmp-parameter-audit tmp-wave/tracks.json RobotExpressive.glb
```
