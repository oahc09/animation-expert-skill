# M06 glTF 动作与姿态

GltfAdapter::read 使用 cgltf 解析内嵌数据的 glTF 2.0 或 GLB 字节。当前范围为 TRS 节点、三角形蒙皮网格、连续编号的 JOINTS_n 与 WEIGHTS_n 和节点 TRS 通道。外部缓冲区、稀疏数据、矩阵节点、必需扩展及 Morph 动画通道需先转换。材质和非蒙皮网格未导入。骨索引引用 skin.joints 的位置，缺少逆绑定按单位矩阵处理。

源时间秒乘 10⁶ 并四舍五入到 int64 微秒，碰撞报告键索引。STEP 取左键，LINEAR 对旋转先统一半球再球面插值。CUBICSPLINE 对 xyzw 分量分别求 Hermite，切线乘段长秒数，最后归一，不能逐键随意翻转。两秒样例 u=0.5 应得 0.75，若为 0.625 则检查切线缩放。

每个播放实例独占 PoseSampler，编辑 Clip 后递增 version。先排除轨道采样误差，再用 Rig::fk 累乘世界变换。乱序跳转与 cached=false 对照。参考 S03、S06、S17。
