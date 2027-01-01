# SK13 · 围巾挂件是谁的时钟？

根角色 → 围巾（继承动作/时间）→ 星星或月亮挂件（独立时间）。原生 `ChildArmatureHost` 生成逻辑时间、完整事件路径和展平绘制列表；Python 仅用这些数据在围巾之后、脸部之前绘挂件，不自己推进时间。这不是把两个独立视频叠在一起。

130 帧内把根时间固定于 66,668 µs，父动作和围巾保持；每帧先派发父时钟，再用同一 tick 手动派发。各级各自总推进 130 次，不会重复。100 次交替替换，100 次旧挂件调用都被拒绝，拆除后时钟注册 0 项。试图把祖先挂回子树时报告 `star/scarf/lamb/star`。0.5×0.4×0.8 的继承透明度使末端为 0.16，属于有意偏淡的验证值，不提高透明度美化证据。

[可见的八个时刻](../reports/v1.0.1/host/child-clocks/pendants.webp) · [无挂件对照与逐帧统计](../reports/v1.0.1/host/child-clocks/report.json)。父角色图片作为固定对照，八帧反事实去掉挂件像素完全一致；保留挂件时每帧不同。另有原生用例覆盖仅继承父时间、不继承动作及预算失败回滚。CPU 重放可复核，不是人类艺术评审。

复跑：`cmake --build out/cpu --target child_replay child_armature_test`；`ctest --test-dir out/cpu -R child_armature`；`python -m tools.child_case --out out/child-clock-check`。
