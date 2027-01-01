# M19 数值、图像与性能验证

运行 `python animctl verify --case all --reference fixtures/golden --actual out/replay --out out/verify`。两侧目录按 A、B、C、D 存放 trace.json 及截图。参考 tests/test_verify.py 的最小正例。报告格式见 schemas/verification.json，故障列出首个出错时间、关节和热图。禁止用实测输出直接覆盖参考目录。

meta 包含 camera、alpha（straight 或 premultiplied）、colorSpace、path（cpu 或 gpu）、seedId、assetHash、build、device。GPU 需要真机记录 physical，独立签收还须对照设备报告。每帧包含 atUs 十进制字符串、frame、generation、uploadedGeneration、events、dispose、mask、joints 和 image。关节值为 p 米制位置和 q 四元数。keypoints 以像素表示，rois 将区域名映射到 [x,y,w,h]。

CPU 位置上限 1e−5 m，GPU 上限 1e−4 m，旋转 0.01°，关键点 1 px。透明像素按预乘值比较，无损最大通道误差 ≤1，GPU 各区域至少 99% 像素最大通道误差 ≤3。必须先对齐时钟、镜头和色彩。参考 S08、S21、S02。比较器能检出提供的错误记录，不保证发现未录制的瞬态问题。

## 四场景 CPU 对照

默认 verify 比较全画面和冻结轨迹。用 `python animctl verify --case all --scope motion` 单独检查动作、逻辑时钟、事件和根运动。动作检查没有设备或图像结论，不能用于发布签收。参考生成方法、误差分组和负例见[案例手册](../../cases/README.md)。

## Android 场景 D 的配对采集

先登记两台不同真机、刷新率、电源模式和进程 PSS 预算。保持屏幕解锁，固定 60 Hz，使用相同调试 APK。将 SERIAL、PSS_BYTES、DEVICE 替换为设备序列号、预登记预算字节数和不同的文件名。在每台专用测试机分别执行安装和 capture，最后统一运行 benchmark。采集期间会重启 org.animlab，每个新输出路径只用一次。

```sh
python animctl build --target android
adb -s SERIAL install -r adapters/android/build/outputs/apk/debug/AnimationLab-debug.apk
python animctl capture --serial SERIAL --budget-bytes PSS_BYTES --warmup 15 --runs 5 --seconds 60 --out out/captures/DEVICE.json
python animctl benchmark --target android --runs 5 --seconds 60 --captures out/captures
```

每轮独立预热，交错测试逐次重建 2D 批次和复用相同逻辑时刻的批次。两组均绘制 20 骨小羊、64 骨 1 万顶点水晶和 30 fps 星轨。原始 CSV 在 DEVICE-raw 目录，与同名 JSON 一起归档。中断时保留已经采集的 CSV 和进度。分析器会重新解析每份 CSV，核对输入与记录，旧格式可以分析但缺原始呈现证据时不签收。

|字段|测量范围|
|---|---|
|animationMs、constraintMs|GL 线程从逻辑步进到姿态计算的耗时加水晶矩阵准备耗时。耳链约束计时已包含在前者内。图元生成计入整帧|
|decodeMs、uploadMs、uploadBytes|图集在预热前解码，稳态解码量为零。上传记录图元缓冲和矩阵提交的 CPU 耗时与载荷字节数|
|frameMs、presentMs|GL 线程开始处理到 EGL 渲染完成的时间，以及相邻帧实际呈现间隔。前者不含 UI 线程排队，后者只使用系统呈现时间戳|
|gpuMs|当前未单独计时，记录为 null，报告显示 missing|
|bytes、temperatureC、thermalStatus|每 500 毫秒采样进程 PSS，温度取电池起止读数，热状态取 Android 系统观测最大值。PSS 不能替代分项资源与释放检查|

若进入后台、发生内存压力或采集超时，应保留原始记录并另选目录重跑。模拟器、热状态未知、缺实际呈现或渲染完成时间、缺两台真机的完整轮次均不能签收。无额外断言失败时返回 3。
