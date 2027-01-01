# M05 二维骨架、插槽与网格

以 fixtures/rig/arm.json 为最小输入。version 为 1，bones 每项包含唯一 id、可选 parent 和局部 x、y、angle、sx、sy。角度用弧度，Y 向上。slots 按数组顺序绘制，必须给 id、bone、attachment，可用 visible 隐藏。constraints 以 after 列出依赖，解析时给出执行顺序，调用方负责绑定对应求解器。

按父节点优先计算 G = Gparent · T · R · S。父骨 (10,20) 旋转 π/2 后，局部 (3,0) 在 (10,23)，负 X 缩放后在 (10,17)。若点绕屏幕原点转动，先查平移与旋转相乘次序。更新后读取 world 缓存，外部播放时钟独立于 SlotResolver。换装只改附件名，不重建播放实例。

Mesh2D::vertex 无权重时用 replacement 替换原局部点；有权重时每个影响分别叠加局部 offset、变换再归一加权。把 replacement 当作 offset 会重复叠加原坐标。S12、S13 仅用来研究排序和语义，受 S24 许可限制，不分发其运行库。
