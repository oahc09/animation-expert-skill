# T04 压缩工程验收｜2027-01-01

**候选可独立复核，未发布。** 旧固定 16 位旋转编码保持默认；新选项 `ClipOptimizer{position,rotation,true,true}` 在常量剔除、删键后，以 16 键为一段尝试 6/8/10/12/14/16 位。每次用整个骨架的局部角度、世界位置重放检查；时间量化产生碰撞或不能满足预算就保留前一种表示，零容差反例退回原轨。每段存 2 位最大分量索引与其余三分量的实际紧凑字节，不把逻辑位数当成文件大小。

| 原始输入 | 可复核结果 |
|---|---|
| 96 键、1m 标准链 | 六段位宽 6/6/12/12/12/12；调整后的实际段载荷 684 B，固定 16 位载荷 880 B。独立非键采样：末端最大 0.653 mm、角误差 0.0391°；500 次解码主机 P50/P95/最大见[记录](../reports/v1.0.1/host/compression/clip-budget.json)。 |
| CC0 Walking，74 节点、19 条 TRS 轨 | 固定/自适应载荷 3547/3265 B；23,754 次离网格世界变换对比，位置最大 0.000962 场景单位，局部旋转 0.0629°。[原始数据](../reports/v1.0.1/host/compression/Walking-budget.json) |
| 同一原始绑定 WalkJump，74 节点、17 条 TRS 轨 | 2787/2503 B；20,646 个节点样本，位置最大 0.000972、角度 0.0738°。[原始数据](../reports/v1.0.1/host/compression/WalkJump-budget.json) |
| 60 个不等时长的透明源帧 | 两种检查点预算；320 次正向、反向、随机、负时间或循环操作逐像素等于原始帧，1,798 次事件含同刻双事件逐项按顺序相等。静默 seek 不补发事件；一次解码失败后的重试仍补齐应发的 9 次。200 次随机跳转耗时[逐项记录](../reports/v1.0.1/host/compression/frame-seek.json)。另有 [1264×2800 原始差分 PNG 与软件 EGL 实例](../reports/v1.0.1/host/fullscreen/report.json)。 |

复跑：`cmake --build out/cpu --target segment_budget_test frame_event_seek_test character_budget`；先执行前两个测试二进制，可分别追加一个输出 JSON 路径。完整角色执行 `python -m tools.character_budget --asset path/to/RobotExpressive.glb --executable out/cpu/character_budget --out out/character-budget`。固定素材和许可见[模型卡](conditional-motion-model-2027-01-01.md)。真实角色试验只导出明确支持的 TRS，原件的表情 morph 权重不计入这些数字。有限离网格采样不是连续数学上界，载荷不是完整 GLB 文件体积，宿主时间亦非物理手机性能。
