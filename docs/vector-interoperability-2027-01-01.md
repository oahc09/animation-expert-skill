# T14｜可编辑矢量图形与播放器差异（2027-01-01）

`animctl vector-ops` 与独立技能包入口接收显式闭合折线；返回可编辑轮廓、对应关系或有序副本，而非栅格截图。先按根/孔/岛所在父级配对，再按位置、面积求指派，检测同分解并要求手动映射。最后按弧长重采样、对齐方向及循环起点。不同拓扑与自交输入不静默变形。曲线请先按误差阈值扁平化。

真正的几何布尔结果经独立 Inkscape 光栅器检查：交、并、对称差与两个减法方向各 19,863 个非边界像素全部符合由两原操作数栅格求出的真值。反转顺序的结果面积为 5745.20 / 691.70。抗锯齿边界不在此断言中。

## 原生播放器不是同一个规范实现

测试把同一份自制无声动画 JSON 送进三个真正的播放器。全部使用原云端同一 Chrome 159 的软件渲染口、160×130、DPR 1、帧 0 / 10（后者横移 10px）；独立矩形半开区间计算目标覆盖。无第三方作品或播放器库再分发。

|语义|lottie-web SVG|dotLottie Web WASM|Skottie WASM|
|---|---|---|---|
|单色、孔洞、线性渐变（几何范围）|两帧差 0|两帧差 0|两帧差 0|
|非整数重复 3.5，目标取整 3 个|多 484 像素|几何差 0；alpha 与指定曲线不同|多 484 像素|
|非嵌入减法 A−B / B−A|差 1915 / 5525|差 1915 / 5525|差 0 / 0|
|展开后的三个例子，仍为矢量|全部几何差 0|全部几何差 0|全部几何差 0|

对明确的论文/参考重复器约定采用逆序副本，透明度以 `i/copies` 插值，不冒充三个播放器的默认行为。兼容输出把复制数和 alpha 展开为稳定图层，把两个减法方向提前转为实际轮廓；三种回退、两帧、三播放器各像素掩模差均为 0，重复项采样 alpha 与计算值相差不超过 1/255。渐变颜色也有量化差异；几何相同并不代表字节级一致。无移动设备或全面 Lottie/AE 特性承诺。

## 复现

```sh
python animctl vector-ops fixtures/vector-ops/difference.json --out out/diff.json
python -m tools.vector_boolean_case --out out/vector-boolean
npm --prefix out/vector-players install --no-audit --no-fund --ignore-scripts --save-exact lottie-web@5.13.0 @lottiefiles/dotlottie-web@0.44.0 canvaskit-wasm@0.40.0
python -m tools.vector_players --chrome /path/to/chrome-headless-shell --vendor out/vector-players/node_modules --out out/vector-players-result
```

[逐播放器数值、JSON 与并排实拍](../reports/v1.0.1/host/vector-players/) · [几何运算与编辑数据](../reports/v1.0.1/host/vector-boolean/) · [来源与软件哈希](../sources/vector-players-v101.json)

## 多轮廓、可编辑曲线与分层遮罩

- 二次分解的弧长/曲线裁剪使用自适应 Simpson 积分与有界 Newton/二分反求参数；de Casteljau 输出仍为可编辑三次段。圆周 200 的规范案例给出 60+40，两个无关轮廓不会引入“连线”。真实浏览器测得复杂三次曲线 422.129211、跨零半段 211.064545，相对误差 0.00002892%，满足 ≤1% 的测试阈值。零速起始点、零长段、方向反转、不同点数、双孔及同分歧义单测另覆。
- 时间属性只接受结构化 time/add/mul/sin/cos/clamp 数值树；最多 64 节点、深度 8，拒绝字符串、未知操作及非有限输出。不是 AE 的脚本引擎。
- 浏览器实读 15 张独立透明帧（原图、黑色 alpha、灰度 luminance、正反叠放；3 个移动时刻）。逐像素按预乘公式核对，另测五帧线性/径向渐变并在形状不变时改颜色，合计 81,920 像素，在事先声明的 1.6/255 容差无超差；各通道最大误差均低于 1/255。渐变缓存 3 次创建、2 次命中、1 次淘汰，不复用已经改色的旧画笔。
- 重跑：先执行 `npm --prefix adapters/web run build`，再运行 `python -m tools.vector_mask_case --chrome /path/to/chrome-headless-shell --out out/vector-nested`。检查[原始像素计数与曲线](../reports/v1.0.1/host/vector-nested/)。这些是宿主工程证据，不是移动设备或第三方全格式或视觉盲签。
