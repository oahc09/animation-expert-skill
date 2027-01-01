# 从参考视频的点轨迹到可编辑动画：不要把补画当成观察

场景 E 用 [RobotExpressive](https://github.com/mrdoob/three.js/tree/dev/examples/models/gltf/RobotExpressive) 的 Dance 做了一次串联。输入是既已冻结的 24 个屏幕点、具名三层和由背景纹理实际测得的相机偏移，不是角色原骨骼；帧时间取源片段 30fps 的取样时刻。首、尾来自源片可见位置的取整标记，是**理想操作者**输入，不是自动跟踪成功。去掉摄像机运动后，先求每层二维相似变换，再做可见点的稳健 ARAP 局部拟合。少于三点则不猜该层；手工修正接受显式点 ID 和时间，更改不了首尾锁。

**同一套输入，两份真实 glTF**：

* [观察版](../reports/v1.0.1/host/guide-edit/observed.gltf)：五个完全遮挡帧共 120 个点槽全部未知。glTF 把这些点的比例缩为零，不插出暗中的动作。
* [作者版本](../reports/v1.0.1/host/guide-edit/authored.gltf)：仅为一个点在两端之间显式设计五个中间位置。其他 763 组点和时间、首尾锁均原样。五个位置在 glTF extras 标为创作结果，不算检测命中；用三次 smoothstep，不宣称 AI 推理。
* [同帧对照](../reports/v1.0.1/host/guide-edit/compare.webp)：上排测得，下排创作；绿色是可见点，橙色是人为设计的点。场景的 3D 角色只是输入参考，导出的 24 个具名节点是**二维可编辑引导点**，不是完整蒙皮角色。

用独立 Three.js `GLTFLoader` 和 `AnimationMixer` 分别实际加载重放。两种版本都包含 48 条可编辑位置/显隐轨道；逐一核对 32 个原采样和 31 个帧间时刻，每版 1512 次显隐/坐标比较。其中观察版 836 次应当隐藏；最大可见点误差 <0.00001px。[实际读回](../reports/v1.0.1/host/guide-edit/result.json)。这是**序列化和真实播放器的误差**，不是与原画面的跟踪误差。留出段的像素误差及误报另看[遮挡跟踪评分](video-endpoint-tracking-2027-01-01.md)。

功能已打包进可安装技能。下载[小份观测输入](../reports/v1.0.1/host/guide-edit/input.json)和[编辑指令](../reports/v1.0.1/host/guide-edit/design-span.json)，在新目录执行：

```sh
python -m tools.observation_guide input.json --out observed
python -m tools.observation_guide input.json --design-fill design-span.json --out authored
node tools/check-observation-guide.mjs PATH_TO_THREE observed
node tools/check-observation-guide.mjs PATH_TO_THREE authored
```

只有二维引导点；真实相机多段长遮挡、任意拓扑重定向、独立盲测和双人视觉判断仍未签收。
