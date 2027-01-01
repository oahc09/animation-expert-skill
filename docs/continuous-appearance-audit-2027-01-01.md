# T08：连续观测的可选滚动外观候选
**仍是开发候选，不替换默认，不签收。** 原始长期外观不变限制在真实视频上失跟。现用逐帧局部滚动纹理及颜色约束，在可见连续区同时用 9 个邻域前后向 LK、至少 5 个一致观测、至少4个近邻支持的稳健相似变换；中心前后检查及与空间变换的差距都需满足原 1.15px 约束。保持原首帧锚、13px patch、局部纹理/chroma阈值和全局同纹理身份拒识。滚动外观只在有局部连续证据时更新；中断时回到原始锚，不把持续假设或者滚动纹理赋予重现身份。输入缺纹理仍拒绝。该类不是全局身份识别器，邻域处在不同表面时可能保守失跟或渐进漂移。

## 可执行验证
```sh
python -m tools.track_continuity manifest.json --out fresh-continuity.json
python -m unittest tests.test_track_continuity tests.test_track_identity tests.test_visible_tracks tests.test_confirmed_tracks tests.test_trackfit
# 保管人隔离标签后，按 external holdout 原说明：
python -m tools.external_asset_holdout video video.mp4 query-only.json --continuous --out frozen-tracks.json
python -m tools.external_asset_holdout score-video frozen-tracks.json point_tracks.npz --out score.json
```
合成同一独立解析中心真值，40帧图像连续转动52°/平移40px：旧 SceneIdentityTracks 5/40、新40/40，最大原生像素位置误差0.5053；真实重复贴片消失/重现时仍不恢复身份，唯一贴片能恢复，等亮异色遮挡仍拒识，独立 query 不受另一个 query 影响。原12项相邻测试保留，新增五项控制（含实际本地PNG入口）。此合成算例不是实拍评分。

## 已揭盲的 DROID：开发诊断（不能再算独立）
源视频/标签/原预测见[首轮独立记录](acceptance/v101-external-family-holdout-2027-01-01.md)。两段开发视频各用同一输入、原始 SceneIdentityTracks 基线和新候选；旧两套算法所有原预测与分数不变。

| DROID | 可见总数 | identity→continuous 返回可见 | 遮挡总数/错误 | identity→continuous AJ | P95原生px |
|---|---:|---:|---:|---:|---:|
| 1 |1194|2→1|424 /0→0|0.000837→0.000503|23.386→14.565（仅1新点）|
| 2 |1002|88→301|392 /0→0|0.086529→0.272998|2.954→6.065|
共14次可见重现仍0，不用某个低误差点掩盖失跟。

## 新录制来源：MolmoAct2 BimanualYAM 留出
来自同一人工标注基准 RoboTrack-Bench，但不同录像来源、不同机器人和场景；在选择时没有读取未来标签，固定公开元数据的前两个不同任务，未改选或调阈值。源 [tablebuss](https://huggingface.co/datasets/allenai/02012026-tablebuss-02-2) 修订 cdd5dd79fe1ea6c43854e12f799d5cf495c2927f、[plate-cleaning](https://huggingface.co/datasets/allenai/05012026-plate-cleaning-12) 修订 7d23b09d30f48d6d4eba556595a28d15543e8cd7 声明 Apache-2.0，Ai2 数据卡 ODC-BY 标签。RoboTrack-Bench revision bc0dc38cafc0737505c42592401efa342c3f4fa5。录像仅 RGB stream 无音频，640×360 30Hz，300/299帧。模型/策略代码未下载或运行，只测本地普通RGB视觉坐标。原录像、未来标签及实际画面不随此仓库发布。

源码冻结 `track_continuity.py` SHA256 `1fdf957530562fd0f3132295d577b6c0435ce655ec1d5389fc7aa4484196fc12`，`track_identity.py` `cd0b849ec5d1b76d6b4d837059e4fd55ef57e1eeea4a40adea74607280573b53`，`visible_tracks.py` `e7262adcca4b0bab5bea43dc8d429b2c6bedd54e658cf8e3e6c50d4e5c4c4cc8`。预测进程只使用查询点和 RGB；两个预测全冻结后另起进程评分。

| clip | 视频 SHA | 标签 SHA | 冻结预测 SHA |
|---|---|---|---|
| bimanual_yam_allenai_02012026-tablebuss-02-2 | e3d2b88e1e370e6f8fef85ec4e8315988650fd50f9967302c0186e32dc25825b | 0ac8d25a8f114358afcf5c66e569678606b7b164294fd6b930b80a1933216fce | 27c39d68e3a200af8d214ae3e546bfba266411cf885c4c4c684a23e0e3ac7ccd |
| bimanual_yam_allenai_05012026-plate-cleaning-12 | f4373d4fc019a199d7292b03a1a49da7b317577666e43834e915d8b69d6a4897 | 7e92f7fcbeb866cb7a486e3d521c64ff7721a2af3280836a657439e11ab76752 | 847477f79d05719c734c15e47414478fc39ed06697331f7c73a285f54737bd6e |

| 源/方法（原基线 → 候选） | 可见返回/总数 | 遮挡误报/总数 | AJ | P95原生px |
|---|---:|---:|---:|---:|
| tablebuss identity→continuity |885→884/1749|32→34/880|.461112→.460650|6.586→6.230|
| plate-cleaning identity→continuity |756→1023/2318|2→1/1541|.313877→.349669|2.568→10.551|

真实首次可见与遮挡间重新出现共15次，新旧都只恢复2次；仍有一个无纹理 query 拒绝。tablebuss 有轻微退步，plate-cleaning 覆盖增加但条件误差恶化。逐帧预测固定3个画面对照已看。新模式只适用于具有连续局部支持的可见片段，不能用于声称全局恢复、任意姿势或3D像素完全重建。可审计的覆盖-可靠性折中，不满足整版发布合同。旧成果、旧金图不改。后续要批准且验证具有明确许可的更强跨源匹配/长时显著特征方法，再对新来源冻结，不在这些已见视频反复调参。
