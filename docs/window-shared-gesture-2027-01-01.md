# G：共享元素开窗、手势接管和返回取消

直接运行 `npm --prefix adapters/web run build`（或根目录 CI 中相同的 Web 构建），然后从仓库根目录启用本地静态服务，打开 [共享元素手势页](../adapters/web/shared-gesture.html)。点击打开，再在途中按住并往回拖，停一下后释放；图标应返回起点，只出现一次取消终态。查看报告用 `python -m tools.shared_gesture_case --chrome /path/to/chrome-headless-shell --out out/shared-gesture`。该入口使用 Playwright、Pillow、NumPy 和本机已有浏览器，仅在 loopback 建立连接。

- 页面复用真实手势驱动。共享卡片从代理层换到内容层，保持同一 DOM 对象，不用两个相似元素掩盖交接误差。同一时刻交接前后矩形不变，完整舞台逐像素差异为 0。背景透明度独立，不随内容层重复衰减。
- 15%、48%、80% 三处各测继续、取消。重定向时检查位置、速度、圆角及其速度、进度，旧请求的内容就绪回调不能生效；当前回调与终态不可重复。
- 实际鼠标按住超过 120ms 的短子段时曾过早报 complete。修复后八次移动、松开、一次 return 和一次 cancel；实录 61 个连续 rAF 时间戳。rAF 不是物理屏幕的呈现时间，Chrome 软件合成也不是 Android WindowManager、触屏预测返回或端侧功耗。
- 对照：[浏览器实录数据](../reports/v1.0.1/host/shared-gesture/report.json)、[原始界面四状态](../reports/v1.0.1/host/shared-gesture/handoff.webp)。原来 G 错挂的四足变形材料属于 T01–03，不用它证明窗口功能。独立人评及真机 G 仍待完成。
