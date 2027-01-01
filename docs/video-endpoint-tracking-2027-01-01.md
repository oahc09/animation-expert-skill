# 遮挡后怎样恢复已知的像素锚点

这是**可选、有额外输入的离线编辑工具**，不是从一段视频自动推断完整骨架。开始、结束两帧的位置由编辑者明确指定；中间帧只用 RGB，向内逐帧检查纹理、反向光流和颜色。有两条互相矛盾的观测时保留空缺，不做直线插值。输出保留不可见标记、锁点来源和原始整数微秒时间戳；原有在线追踪器未修改。

```sh
# 同一画幅的 RGB 帧；file 相对 input.json。first/last 对应同一有序点集，null 意为没有标注。
python -m tools.endpoint_video_tracks input.json --out new-tracks.json
# 原角色见项目既有授权清单。独立评分使用三角片深度；编辑器不接收三角片或骨骼。
python -m tools.endpoint_tracks_case --asset path/to/RobotExpressive.glb --out out/new-video-check --clips Dance,Wave,Walking,Running,Jump
```

示例输入：`{"profile":"consensus","frames":[{"file":"a.png","timeUs":0},{"file":"b.png","timeUs":16702}],"first":[[20,30],null],"last":[[23,31],null]}`。输出必须是新路径。`flow` 保留两边的邻帧观测；`consensus` 再要求同帧有独立局部描述符或相似变换观测支持。

### 相同可见性真值下的数字

每个动画都有24个起始点。为让条件可重复，用评分器模拟一名准确标注者：仅在结尾实际可见处给取整坐标。因此该测试**没有实际人类编辑者**，不能声称自动化改进。启用/关闭算法时共用原始帧。下表只统计遮挡之后、末端锁帧之前；P95 只统计有输出且确实可见者，需同时看覆盖。先观察前四段再确定算法；Jump 是这次开发未参与选参的动作，但角色相同，非跨角色验证。

|源动作|额外末帧锁点|第一帧单向→两端共识，有效可见/总可见|向不可见处输出|端点共识 P95|
|---|---:|---|---|---:|
|Dance|14|0→193/255|0→0|0.60 px|
|Wave|17|124→214/267|0→0|0.78 px|
|Walking|24|56→138/218|0→5|1.84 px|
|Running|22|27→77/138|3→0|2.67 px|
|Jump|21|0→33/68|0→0|2.81 px|

每段完全不透明挡板持续5帧，3种方法在每段120次机会均无输出。**其余失败不能省略**：例如 Walking 全部内部帧误报6→11；Running 全内部帧13→7；Dance 11→11。完全不加结尾标注仍无法自动找回 Dance。完整三方法对照（含 `flow`、所有内部帧、遮挡后区间、手/头/躯干）及原帧索引：[原始统计](../reports/v1.0.1/host/endpoint-tracks/five-clips.json)。[6 个实际源帧](../reports/v1.0.1/host/endpoint-tracks/dance.webp)：橙圈为可见真值，青点是编辑器输出，首尾是输入不是成绩。此功能不能代替独立观众评审、跨角色/实拍视频或完整重建。
