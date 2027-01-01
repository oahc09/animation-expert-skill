# Android 预测返回：宿主已经能验证什么，真机还要看什么

原应用的系统回调只有 `OnBackInvokedCallback(this::finish)`。即便网页里的手势效果全对，启动这个 Activity 也拿不到系统的「开始、进度、取消」，不能把问题简单写成“只差一台手机”。

保留默认启动行为，API 34+ 可显式启动 `previewBack`。新的适配器向 Activity 的实际 `OnBackInvokedDispatcher` 注册 `OnBackAnimationCallback`；随 `BackEvent.getProgress()` 和起始边推动应用内容，取消时回到原位，完成时才 finish。按钮直接完成不要求先有拖动。仅在 resume 时注册，pause 时撤销并复位；同一返回不会再次 finish。API 33 和关闭新选项仍是仅完成回调，API 26–32 保留系统旧返回。此入口是应用内容预览，不是桌面 Launcher 或 WindowManager 自身的切换实现。

**本机实证**：原始 Android 35 SDK 编译了包括真实 Activity 在内的全部 Java 源码，读回字节码并与平台接口逐项比对四个签名。JVM 另跑两侧边缘、向后拖动、取消后中断复位、提交一次、无拖动按钮提交以及 pause 后回调无效。编译不是触摸或呈现。可复跑：

```sh
python -m tools.native_back_check --android-jar "$ANDROID_HOME/platforms/android-35/android.jar" --out out/native-back
```

**交给有授权真机的验证者**：Android 14+ 打开手势导航，遵循[Android 官方预测返回配置](https://developer.android.com/guide/navigation/custom-back/predictive-back-gesture)。在已安装同一候选测试 APK 后显式打开入口：

```sh
adb -s SERIAL shell am start -n org.animlab/.MainActivity --ez previewBack true
adb -s SERIAL logcat -s AnimBack
```

左右边缘各做一次：滑入一半后取消、边滑边退、再滑过阈值提交；在恢复动画中重启另一次返回，并在交互中切后台再回来。保存实际画面或帧追踪，确认应用内容随方向移动、取消回原位、提交退出一次、恢复时没有旧变换。比较默认模式和 API 33 降级。若该系统版本需要开启预测返回开发者选项，由设备持有人设置并记录，工具不改系统设置。日志仅是应用回调；不能替代 SurfaceFlinger 实际呈现，也不证明 Launcher/系统共享元素接管。当前没有提交任何物理设备数据。参见[平台响应接口](https://developer.android.com/reference/android/window/OnBackAnimationCallback)和[原始编译/JVM 摘要](../reports/v1.0.1/host/native-back/compile.json)。
