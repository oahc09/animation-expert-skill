# M17 Android 生命周期与并发

参考 S02、S15。Choreographer 提交帧时间，暂停恢复时重建时间锚点。Java 侧合并竖直拖动，JNI 取该批最后一个位置。工作线程串行执行参考解码与矩阵采样，单个在途任务，完成后发布只读快照。示例 WebP 固定为 128×128、12 帧的四象限样本，逐次重放解码，不用于性能结论。

场景切换、内存压力、Surface 重建和暂停时提高代次并丢弃旧快照。工作线程发布前和 GL 绘制前都要检查代次。暂停在 GL 线程释放纹理、缓冲和程序。通过 glIsTexture、glIsBuffer 和 glIsProgram 检查自有句柄，不能据此断言驱动内存已释放。Perfetto 标记包括 anim.prepare、anim.sample、anim.decode、anim.draw。

用 tools/android_stress.py 在指定专用测试设备上驱动切换、前后台和销毁，核对代次、首次绘制及对象计数。样例只依赖触摸，不索取传感器权限。TS 端以 BigInt 读取十进制微秒，使用同一组时钟样本对照。
