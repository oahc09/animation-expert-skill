# SK01｜版本化混合更新图（2027-01-01）

`world-translation` 保持向后兼容。新算子 `quadratic-at-t` 读取三条明确的世界坐标输入，以指定参数采样二次曲线（不是按弧长匀速）；`world-aim` 用有符号最短角旋转已有仿射列，不丢弃镜像、缩放与剪切；退化的方向保留当前轴。两者在编译时记录每一个输入的来源版本。后续约束修改祖先时，以新版本重算后代；同骨前后阶段是两个结点，不是依赖环。

原生试验用共享不可变方案的 100 个实例。一个实例把每步 XPBD 链末端作为输入控制点；路径目标→非均匀缩放的第一节骨瞄准→子骨→末端道具。实际改变的 121 次评价逐一与无缓存强制全量重算和独立几何公式比对；120 个物理模型步，最大世界误差 9.16e−16，末端 y 变化 0.2465。重复同一输入 121 次不重算；另外 99 个实例不受影响。令控制点反向读自身，导入时报告 `path -> follow -> path` 并停止。此处“物理”指模拟器，不是设备测试。

```sh
cmake --build out/cpu
out/cpu/mixed_schedule_test fixtures/rig/mixed-schedule.json out/mixed-order.csv
out/cpu/rig_inspect --order fixtures/rig/mixed-schedule.json
ctest --test-dir out/cpu --output-on-failure
```

[运算数据依赖与重算原因](../reports/v1.0.1/host/mixed-order/operations.json) · [逐步真值/误差](../reports/v1.0.1/host/mixed-order/trace.csv)
