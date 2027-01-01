# Animation Lab：一条可重走的制作流程

在仓库根目录执行 `npm --prefix adapters/web ci && npm --prefix adapters/web run build`，再运行 `python -m http.server 8010 --bind 127.0.0.1`，用浏览器打开 [http://127.0.0.1:8010/lab/](http://127.0.0.1:8010/lab/)。不上传资产，不需要服务端。原创小羊使用现有 `animctl solve-weights` 生成的 **148 顶点、216 三角形**；编辑后的项目下载为另一个文件，不覆盖输入。

|工作区|来源 → 实际产出|
|---|---|
|Asset inspector|读取原件身份、网格、未识别字段；不剥掉元数据|
|Curve editor|改关键帧角度、设置非线性贝塞尔；复用 TimelineSampler 在绝对微秒采样|
|Bone editor|改变左耳旋转枢轴；骨影响区域随之重算|
|Weight correction|逐顶点改双骨影响且始终归一；Worker 按邻点距离估计平滑目标，过期 revision 的估计拒绝提交|
|Trajectory|固定顶点在整段动作中采 25 点，给出轨迹与源像素长度|
|Frame compare|同一时间运行原件和编辑件，显示位移线、受影响顶点数、最大位移和 RMS|
|Performance|真实测量主机 CPU 求姿开销，不等价于 GPU、屏幕帧时或功耗|
|Optimize|只剔除斜率相同的冗余线性关键帧；1,001 个时刻重算网格保持一致|
|Timeline preview|按微秒播放/停止和任意定位；Web Audio 真实时钟与 30000/1001 帧率比较，漂移超阈值才定位，拖动不抢用户输入。使用无音源时钟，本例没有音乐|
|Convert|展示会失去的制作者元数据、蒙皮和曲线，再导出 25 帧采样网格；可编辑原件与烘焙流是两种不同文件|

实测操作：拖调枢轴 7→7.6；顶点 2 左耳权重 1→0.76；关键帧 15°→24°并更换第一段缓动。0.5 秒时有 141 个顶点移动，最大 0.561 源像素。撤销四笔、重做、下载后重导：相同状态截图 **0 个像素不同**，导出字节相同，原文件及 `studioExtras` 未改变。

[操作总览图](../reports/v1.0.1/host/rig-workbench/workspaces.webp) 与[原始测量](../reports/v1.0.1/host/rig-workbench/report.json)来自 Linux 云端 Chrome for Testing；未做真机触摸、盲测或跨格式编辑器认证。此工作台是双影响二维角色的实作，不是全骨人形通用 DCC。

**复验命令**：`node adapters/web/check-rig-workbench.mjs`，浏览器回放为 `python -m tools.rig_workbench_browser --chrome /path/to/chrome-headless-shell --out out/rig-workbench`。再造源样例：`python -m tools.rig_workbench_fixture --out out/rig-workbench/lamb-rig.json --cache out/rig-workbench/binding.json`。后者复用现有技能的原始授权输入和离线蒙皮算法。
