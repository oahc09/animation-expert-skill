# 两个真实读回：骨架的控制目标、相机拍摄的光流

## T01：把“脚在哪里”和“脚 IK 是哪块变形骨的孩子”分开

此前空间提案在六个可输出角色上得到78/84个点，但错误导出了四条指向 IK 目标的变形边。此次新增一个**显式家族布局**的编辑器导出：读取开发用鹿的原始绑定，四个 `IK*Leg` 历来都是骨架容器的直属节点，而非腿的变形子骨。操作者决定启用这个约定，不从节点名在未知角色上推断。导出的 glTF 有一个声明的虚拟根，10个变形节点、4个可拖动的控制节点；控制目标列在 extras，不改任何已有角色文件。

用真正的 `THREE.GLTFLoader.parseAsync` 读回六份文件，逐个核验 14 个世界坐标、九条变形边和四个控制节点。实际分别拖动四个目标然后复原，24次编辑均未通过错误父子关系带动其他节点。**不是带皮肤的可播放角色，也没有导出 IK 求解器。** 按相同逐端点及拓扑标准，六只角色仍只有48条空间边正确；导出按类型真实消除了24条虚假变形边，空间 F1 从0.727升至 **0.889**（48/54），仍没到0.90。牛的两组拒识一个也没删。这里用了已看过的挑战集定位问题，不是第二批未知留出。对照[未标类型的原始结果](author-family-rig-calibration-2027-01-01.md)。

```sh
python -m tools.rig_control_layout ROOT/Horse/frozen-calibrated.json fixtures/rig/quaternius-family-control-layout.json --family 'Quaternius Ultimate Animals' --out out/editable-horse.gltf
node tools/check-gltf-control-layout.mjs PATH_TO_THREE ROOT/Horse/frozen-calibrated.json out/editable-horse.gltf
```

[马的可编辑骨架](../reports/v1.0.1/host/control-interchange/Horse.gltf)；[6份独立加载器读回](../reports/v1.0.1/host/control-interchange/six-readbacks.json)。节点的坐标是静止状态；原始绑定的高阶旋转、权重和完整角色不在该文件内。

## T08：未经调参的实拍场景，而非另一张软件渲染图

[Middlebury 官方基准](https://vision.middlebury.edu/flow/data/)将 RubberWhale 归为隐藏纹理摄影，有真实位移标注。两帧与 `.flo` 取自 [OpenCV 官方固定版本](https://github.com/opencv/opencv_extra/tree/b6db059e9b80072d80d009d2ab344f8606a8e964/testdata/cv/optflow)。先在第一帧选158个有纹理的点，只用两份RGB产生并冻结预测，之后读流场评分，不在该组调阈值。只有152个点有参考值；其余6个的预测不能算正确，也不能当误报。

|固定的152个点|平均端点误差|P95|误差>1px|
|---|---:|---:|---:|
|不移动的对照|1.224px|1.722px|117|
|原在线跟踪器|0.146px|0.660px|5|
|原双路确认|0.166px|0.655px|6|

两个方法均输出全部152个有真值点。这组上双路确认的平均误差稍大，并非处处更好。[冻结预测](../reports/v1.0.1/host/camera-pair/frozen.json)；[原参考的三种评分](../reports/v1.0.1/host/camera-pair/result.json)。未再分发原图片、流场或提交易站成绩。

```sh
python -m tools.camera_pair_score observe RubberWhale1.png RubberWhale2.png --out out/frozen-pair.json
python -m tools.camera_pair_score score out/frozen-pair.json RubberWhale.flo --out out/new-pair-result.json
```

这证明了真实相机序列的**一段相邻帧**和独立像素真值，不证明长遮挡、任意实拍人物的三维重建或其他场景通过。完整长段和拒绝仍见[双端点编辑边界](video-endpoint-tracking-2027-01-01.md)。
