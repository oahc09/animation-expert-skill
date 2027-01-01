# T20 / L：两个真正有碰撞体的角色

原有样例是一根可驱动的躯干加四条解析肢链，不能拿来证明全身摔倒。本例新增两个原创比例：小、大两种身高，腿和前臂的相对长度也不同。每个模型 **13 个刚体、17 个铰链、自由根节点**，没有第三方角色。用 [MuJoCo 3.3.7](https://github.com/google-deepmind/mujoco/tree/3.3.7) 处理惯性、铰链限位、接触与重放；编辑层的多目标 IK 使用关节站点雅可比做有界最小二乘。不再把一根阻尼弹簧叫作全身布娃娃。

有意把右手伸到不可达处，同时维持左脚、移动右脚并约束胸部。固定 IK 根方向，允许根平移和各肢关节共同求解。61 个动作帧之后，按最近两姿态导出速度，在原世界位置交给物理，再明确施加侧向扰动。每人真实积分 480 次（240 Hz）。恢复阶段保留最终世界根位置、以采到的末速度进入 1 秒姿态过渡。**这是受控动画恢复，不是仅靠肌肉马达独立站起来。**

| 指标 | 小体型 | 大体型 |
|---|---:|---:|
| 可达足底任务最大位置误差 | 0.003 mm | 0.004 mm |
| 不可达手目标最大残差（如实记录） | 5.49 cm | 6.85 cm |
| 发生真实碰撞的物理步数 / 480 | 456 | 465 |
| 最差接触几何穿入（不是零） | 8.61 mm | 7.20 mm |
| 保存后重新积分 40 步，最大广义坐标差 | 0 | 0 |

**抓到的错误：看守单个脚心点不足以防脚尖或脚跟穿地。** 在旧的脚心约束和 20 ms 接触响应下，大体型第一步脚部穿入 89.98 mm。只改变接触响应，还残留 76.07 mm；只加足跟/脚尖，最差降为 20.26 mm，且转发生在骨盆落地；两个修正一起得到 7.20 mm。每组都重走同一套 IK、扰动、完整动力学和恢复，用[四组原始结果](../reports/v1.0.1/host/articulated-contact/ablation.json)区分两因素。

[16 幅真实几何表面](../reports/v1.0.1/host/articulated-contact/surfaces.webp)取自原云端 EGL / Mesa llvmpipe 软件 OpenGL，不是给线条人工上色。逐幅取引擎的分割缓冲验证画面四边留白。每帧[求解记录](../reports/v1.0.1/host/articulated-contact/solver.csv)与[主机结果](../reports/v1.0.1/host/articulated-contact/report.json)均可定位。四元数符号对照、静止根、单自由体无铰链、进出过渡位置/初速度均单独回归。未测 Android、生产角色动作库、反向运动扭曲与软组织。

```sh
python -m pip install -r requirements-articulated-host.txt
MUJOCO_GL=egl OPENBLAS_NUM_THREADS=1 python animctl character-contact --out out/rigid-body --render
python -m unittest discover -s tests -p test_articulated_body.py
# 复现旧版控制因素；另两种组合独立切换参数
python -m tools.articulated_body_case --foot-policy point --contact-time .02 --out out/point-20ms
```
