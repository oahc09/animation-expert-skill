# Animation Expert Skill

面向实时动画的中文技能与参考工程。可以从现象定位帧动画、骨骼和交互问题，比较不同实现的资源开销，也可以用本地回放检查姿态、事件和画面。

**当前状态**　开发与验证中。已完成本机和模拟器回归，双真机性能采集与独立签收仍待完成。详见[回归记录](reports/device-suite/README.md)和[验收清单](release-manifest.json)。

**v1.0.1 候选**　[37 项实作/验收状态](docs/v1.0.1-implementation-status-2027-01-01.md)。测试双格式 setup JSON、剪影/分层骨架和二维蒙皮时，从该表的可复跑命令进入；不把主机结果当作移动设备签收。

**动画制作工作台**　[如何打开十个工作区](docs/rig-workbench-2027-01-01.md)：用同一个二维角色修骨、改权重和曲线、逐帧对照、导出、重导。

## 快速开始

从仓库根目录运行。路由、诊断和选型只需 Python 3.10 或更高版本。

```sh
python animctl route "排查骨骼动画脚滑"
python animctl diagnose 3d "支撑脚滑动"
python animctl select fixtures/selection.json
```

给智能体使用时，从 [SKILL.md](SKILL.md) 进入。只需要知识卡和分析工具时，运行 `python -m tools.package_skill` 生成 `out/skill-package/animation-expert-skill.zip`。解压后进入同名目录，使用 `python -m tools.advisor --help` 查看命令。再次打包用 `--out` 指定新目录。

## 动作案例

|小羊表情与环境反馈|不同腿长的机器人走跑|
|---|---|
|[![小羊关键帧](reports/studio/B-sheet.png)](reports/studio/B.mp4)|[![机器人关键帧](reports/studio/C-sheet.png)](reports/studio/C.mp4)|
|[观看同屏对照](reports/studio/B-compare.mp4)|[观看同屏对照](reports/studio/C-compare.mp4)|

这些视频来自[离线效果试验](knowledge/studio/README.md)。四个正式回放案例及 Android 采集步骤见[案例手册](cases/README.md)。

## 构建与验证

建议使用 Python 3.14 虚拟环境、CMake、C++17 编译器和 Node.js 24。首次构建需获取依赖。视频导出另需带 libx264 的 FFmpeg。

```sh
python -m pip install -r requirements.txt
python animctl build --target cpu,web
python animctl test --suite math,time,frame,rig,pose,graph,optimize
python animctl replay --case all --seed 42
python animctl verify --case all --reference fixtures/golden
python -m unittest discover -s tests
python animctl studio --out out/studio
```

Android 构建另需 JDK 17、Android SDK 35 和 NDK 29.0.14206865。使用 `python animctl build --target android` 构建调试 APK。验收前按[独立复核手册](docs/acceptance/README.md)登记设备与预算。

## 许可

项目采用 [MIT 许可](LICENSE)。第三方库和研究资料保留各自许可，详见[依赖与来源清单](licenses/README.md)。
