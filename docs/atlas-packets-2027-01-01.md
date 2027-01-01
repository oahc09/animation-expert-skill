# SK15/SK16 · 裁边纹理、混合顺序与资源回收

[打开实际工作台](../lab/atlas.html)（先运行 `python animctl build --target cpu,web`，用 HTTP 服务打开仓库根）。[独立像素对照](../reports/v1.0.1/host/atlas-packets/comparison.webp) · [逐组结果及资源取证](../reports/v1.0.1/host/atlas-packets/report.json)。

**主机结果：**同一组经 C++ 凹多边形裁剪的 UV/双色顶点，在 Mesa GLES3 和 Chrome 159 WebGL2 中实际提交。80 种组合、每个后端 81,920 个 RGBA 像素，用不读三角形或图集的原始精灵坐标单独求期望。Chrome 最大通道误差 0/255，Mesa 2/255，覆盖一致。这不是手机 GPU/独立观感签收。

### 容易做错的三个环节

- **图集方向不是模型方向。** 原始画布 9×7、裁后 6×4、图集 16×16，保留裁边与支点。存储旋转 90° 后，四边形仍需沿**原逻辑对角线**切分。真实反例：按打包顺序剖三角，叠加父子透明的加法图层出现像素差；对齐逻辑索引后，全部组合旋转与原向逐像素相同。镜像则必须严格反转 X，不能再应用一次世界变换。
- **透明纹理不能乘两次 alpha。** 对原始颜色采用 `premul=t.rgb*t.a`，对已预乘纹理直接用 `t.rgb`。双色结果为 `(premul*light + (alpha-premul)*dark)*opacity`。透明度只乘一次；示例父子 0.75×0.60。附件 alpha 与颜色不同；用方程和 RGBA 一起校验，不以肉眼猜测。
- **批次只能相邻合并。** 实际序列为 base(A)、veil(B)、rim(A)、badge(B)。隐藏结束槽不绘制，但仍结束遮罩，徽章不能被截。把两个 A 移到一起，真实浏览器有 53 个像素出错。参考矩阵覆盖 over/add/multiply/screen 和同帧按槽切换；multiply/screen 是有文档的预乘定功能混合，不声称与任意美术软件在任意色彩空间等价。

`AtlasPackets` 消费已裁剪、已世界变换的包，不自行改序也不反复变换。保持原仓库的 C++ 凹剪、槽顺序与隐藏结束槽检查，另提供 WebGL2 适配和对照用 GLES 消费者。四种颜色混合与整体/嵌套透明分别检验；3D 角色的深度、投影、速度属于[另外的实测](full-character-passes-2027-01-01.md)。

### 已在浏览器跑过的资源生命周期

每轮实际创建程序、VAO、缓冲、A/B 两页纹理；浏览器解码 PNG，替换 A，故意让旧解码晚于新版本结束，绘制四包，随后在第三方解码仍在途时销毁。旧结果不能恢复已删除的页面。故意保留未完成 Promise，直到它真的结束才从 `activeDecoders` 清除。重复 dispose 不重复释放。

**100 轮**共提交 400 次绘制，实际解码并关闭 500 个 ImageBitmap，100 项在途请求收到取消，600 个已使用或替换的原生 WebGL 句柄经 `gl.finish()` 和 `gl.is*` 查验失效。最终每轮页/在途解码均为 0。这里测的是应用持有对象与 GL 可见句柄，不是驱动/系统的显存回收量。来源文件包含更多区域属性、拆分页与消费者自己的载入策略时，仍需单独验证。

### 复现

```sh
python animctl build --target cpu,web
python -m unittest tests.test_atlas_packet_contract
EGL_PLATFORM=surfaceless PYOPENGL_PLATFORM=egl python -m tools.atlas_packet_case --chrome /path/to/chrome-headless-shell --exe out/cpu/atlas_packet_scene --output out/atlas-packets-rerun
```

GLES、Playwright、NumPy 和 Pillow 属于已安装的可选主机环境。类型检查和预制包一致性走普通构建/测试，默认 CI 不额外下载浏览器。
