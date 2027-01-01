# M09 逐骨混合与加法层

有效权重为层权重乘逐骨遮罩，遮罩缺省为 1。绝对层权重总和低于阈值时用 rest 补足。旋转与当前累积值同半球后归一，否则 q 和 −q 等权相加会得到零。0 与 10 按 1 比 3 混合得 7.5。

Layer 的 reference 为空时为绝对层，提供参考姿态时为增量层。局部旋转右乘 slerp(I, inverse(qRef)·qLayer,w)，位移和尺度加权叠加差值。按输入顺序处理增量，局部旋转不可交换。面部眨眼等标量单独保存在 Behavior 中，不写入全身骨骼。labs/M14/weights.json 的行依次为根、手臂、腿，列依次为行走、挥手、rest。

参考 S04、S07。运行 `python animctl test --suite graph`。
