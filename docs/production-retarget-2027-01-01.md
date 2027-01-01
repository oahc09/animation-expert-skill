# 真实动作库 → 不同体型角色：什么能播、什么应该拒绝

[同帧五列：原件 / 直接抄局部旋转的失败 / 换骨架 / 锁足 / 受限位移](../reports/v1.0.1/host/production-retarget/retarget.webp) · [留出输入 / 检索结果 / VRM 候选 / 实际播放（含拒绝）](../reports/v1.0.1/host/production-retarget/selected.webp)

**结果**：能将作者的走路、蹲行、落地动作转到另一套非等比例人形。能找到最近的库帧，不表示它是可用的动作：60 次查询都能找到，只有 20 次通过本例的播放容差；40 次应保留原状态。没有声称做出了任意角色的实时运动控制器。

## 从动作输入到屏幕

- 输入为 30 Hz 采样的 Quaternius 正常移动/姿态动作。10 个完整片段入库、4 个不同片段整段留出，无交叉片段。415 个库帧各有 66 维特征：相对骨盆的身体位置、速度，及 0.1/0.2/0.3 秒的根平移意图。按库本身的分布归一化。只有已知轨迹用于离线比较；若部署在线需由输入提供未来意图，不得偷看未来帧。
- 先匹配显式运动类别与支撑条件，游泳不使用地面支撑语义；各桶建立独立 KD-tree，和按相同可用条件的独立穷举检索比对，保留稳定的并列顺序。无条件最近帧在 35/60 次破坏原姿态支撑。只用支撑不看运动类别，部分落地/游泳会匹配到陆上站立。类别也不是质量保证：明确比较候选和请求的骨盆相对关节距离，平均不超过腿长 0.18、峰值不超过 0.45 方允许播放。这是本例公布的工程策略，不是假设存在统一感知阈值。
- 22 个同名解剖部位先用各自的静止世界旋转换基，再从目标自身父节点恢复局部旋转；根位移按两段腿长合计缩放。两角色的大腿、小腿、上/下臂、前足长度比分别约 0.882、0.967、0.801、0.787、0.735，为非等比角色。直接抄局部四元数在七段动画最坏偏差 177.47–180°；正确方法的代数恒等检查**不是第三方艺术真值**。用 Three.js 原始 GLTFLoader 回放未改动源动画，用 VRM 原始骨、作者的附加节点约束与材料绘制目标角色；浏览器另算世界位置，未读项目的即席 FK 实现。
- 以源脚趾较低、较慢估计站稳区间。13 段能支持校准的区间内，原目标脚趾最大漂移约 1.98–5.91 cm；考虑当前脚趾到踝偏移，保留足端朝向，解析求解股骨和胫骨，台架结果在 1e-7 m 内。慢跑和快跑在当前阈值下没有可靠持续区间，坐起动作未定义地面锚，不得算通过。原片没有足压真值。
- 根运动只在指定窗口消耗：五次平滑位移曲线，0.15 m 请求最多执行 0.10 m，0.05 m 留待上层。实际写入骨盆局部平移、重新计算完整骨架，再按**变形前**的接触锚限幅。Formal Walk、Jump Land 各有约 2.25 / 1.97 mm 的真实不可达残差，不拉长骨骼掩盖。
- Chromium 159.0.8154.112 / SwiftShader 三个片段、六个时刻。脚锁独立改变 1,328–4,073 个像素；在三个窗口起始帧，未消耗位移，锁足与加扭曲画面逐像素一致。四个留出样本中，正式步行、起身候选实际在 VRM 上播放；落地和游泳因姿态误差过大，实际画面逐像素保持原来的步行或起身。被拒的最近邻预览与实际输出分别存图，不将其算作成功转换。参考页只比较姿态而非两套角色的造型像素；未验证真实设备、长程无缝过渡、主动站立及软组织。

## 来源、授权、复验

[Quaternius 原作者：Universal Animation Library](https://quaternius.com/packs/universalanimationlibrary.html) 的免费 Standard 包与额外付费内容不同，这里只读标准包中的非战斗动作。[公开镜像固定 release / UAL1_Standard_RM.glb](https://github.com/WaviestSun/atelier-packs/releases/tag/characters-1)（镜像不是作者），7,620,504 字节，SHA-256 `be684571ed655a1b892c2c07e6e2aeca053b606c442d34004adaf1d944090d01`。目标 [pixiv 官方 VRM](https://github.com/pixiv/three-vrm/blob/d381848d37a6342b9e4b0c1dc94a91e0d0b95648/packages/three-vrm/examples/models/VRM1_Constraint_Twist_Sample.vrm)，© 2022 pixiv Inc.，[许可与散列](real-vrm-face-2027-01-01.md)。仓库不重发 GLB/VRM 或贴图，只保存实测派生图、重算所需工具及小型证据。来源模型、依赖和浏览器不进入常规 CI；无外部输入时不能以本仓库旧图替代当前复演。

```sh
python -m unittest tests.test_production_retarget
python -m tools.retarget_library --source "$UAL" --target "$VRM" --out out/production-gait
python -m tools.retarget_pose_view --source "$UAL" --target "$VRM" --poses out/production-gait --deps "$VRM_DEPS/node_modules" --chrome "$CHROME" --out out/production-gait-view
```

原始数据：[检索和拒播](../reports/v1.0.1/host/production-retarget/retrieval.json)、[接触根运动及不可达](../reports/v1.0.1/host/production-retarget/retarget.json)、[浏览器画面和关节](../reports/v1.0.1/host/production-retarget/browser.json)。
