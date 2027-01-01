# 动作打磨 · 从点击到落地

先看剪影。固定镜头和播放速度，用同一份输入标记触发、离地、最高点、触地与恢复。若接触点在地面上滑动，先修根运动和脚底锚点。动作读不清再改节奏，最后调耳朵和衣物。

|现象|先区分|可单独验证的改动|
|---|---|---|
|按下去没有反馈|等待动作开始，还是已经在蓄力|交互触发后立即进入下蹲，不提前预演点击。检查第一次可见变化，单独记录离地延迟|
|跳跃像漂浮|看腾空时重心相邻帧的高度差|只在空中用抛物线，最高点速度接近零，触地前速度增大。避免两端都慢入慢出|
|落地像硬切|先看脚底，再看躯干|脚底触地后锁定，躯干继续下沉，回弹后收敛。压扁时宽度取高度比例的倒数，只近似保持二维面积|
|配饰像焊在身上|停掉风场，观察主动作停止后的末端轨迹|耳尖相对头部有延迟。围巾从结到尾分段采样历史风力，固定段长，检查反向和停风时的回收|

## 小羊试验

先构建 CPU 目标并安装项目 Python 依赖，使用带 libx264 的 FFmpeg。运行

```sh
python animctl replay --case B --seed 42
python animctl polish --strength 1 --out out/polish-01
```

输出目录需为新目录。compare.mp4 左边是原始 CPU 回放，右边为新绘制版本。sheep.mp4 单独展示右侧。motion.json 逐帧记录驱动值、事件和时间戳。用另一个输出目录运行 --strength 0，隔离身体挤压、回弹与惯性跟随。取值范围 0–1.5，腾空和风场保持不变。要看完整原版，请看左侧。

本例从第 0 帧开始计数，每秒 30 帧。150 帧收到点击，154 帧下蹲最深，157 帧蹬地，165 帧达到最高点，173 帧触地，176 帧压缩最深。离地等待约 233 ms，适合展示动作，快速操作需缩短预备。飞行高度为 4H·u·(1−u)，H 取 0.39 个场景单位，u 是飞行时间比例。该参数用于造型，未按地球重力校准。

头耳跟随使用角频率 21 rad/s 的临界阻尼，风力平滑取 12 rad/s。每个采样区间以常量目标推进，保留速度。围巾末端最多延后 6 帧，改变采样率时按秒换算延迟。这里未实现布料碰撞或自交处理。演示只改离线表现，未改输入事件、正式骨架、独立真值或 Android 实现。

## 延伸阅读

- [Animation Mentor · Anticipation](https://www.animationmentor.com/blog/anticipation-the-12-basic-principles-of-animation/) 讨论预备幅度与后续动作的关系。
- [Animation Mentor · Overlap and Follow-Through](https://www.animationmentor.com/blog/tutorial-animate-overlap-and-follow-through/) 提供主体和末端分时运动的观察方法。
- [The Orange Duck · Spring-Roll-Call](https://theorangeduck.com/page/spring-roll-call) 介绍临界阻尼与其他阻尼分支。可与[既有动力学卡](../dynamics/README.md)一起核对。

以上为补充阅读。示例参数由本项目选择，不计入既有 24 项冻结来源。
