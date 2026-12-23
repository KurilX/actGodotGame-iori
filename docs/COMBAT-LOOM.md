# 针火与王印 / Combat Loom

这是 Iori 战役使用的原创战斗特效。设计目标不是把屏幕变亮，而是让挥空、命中、弹反、被打和 Boss 的出招方向一眼可分。

| 时刻 | 形状与作用 |
| --- | --- |
| 玩家挥空 / 轻击 | 针锋只走当前碰撞矩形内的招式路径；碰到目标才在实际相交位置锁一针。 |
| 重击 / 破势 | 梭锤压出铜金碎屑；破势改为向两边抽开的断绳，不叠加普通重击。 |
| 弹反 / 受伤 | 弹反的双向梭盾落在反射弹的位置；受伤是在人物身上的三条下坠线，替代旧通用爆点。 |
| Boss 常规招式 | 突进双箭、跳击拱顶、重击锤面、地脉裂纹、编织菱目、横斩弧。前摇聚拢，释放时张开。 |
| Boss 秘技 | 十二章分别使用碎瓷钟、菌冠、开炉、霜铃、退潮、日轮、红绳、风列、焚页、镜棱、时针和织机图案。 |
| 换相 / 可访问性 | 换相用局部断环，不再叠加旧通用爆闪；关闭震动后用固定的原色标志、不加亮点。原有招式文字、时钟、危险区、路径和落点提示仍在。 |

## 接入与预算

- `src/world/combat_loom.gd` 绘制分离的原色图与加色图，两张纹理共用。纹理 384×1440，30 个效果 × 8 帧，每格 48×48、整数定位、近邻采样。
- 亮点只出现在有原色的笔画上。暗色描边和空心轮廓保证关掉亮点仍可区分形状；没有加全屏材质、额外视口或灯光。
- 玩家复用一个反馈节点及一个加色绘制层，最多 8 个命中 + 2 个弹反/受伤印记；Boss 单独复用一个加色层，同时最多一个招式和一个换相印记。小怪不创建该层。每个印记每层一个贴图矩形，不为每一粒碎屑建节点。
- 只读现有姿态、`hit_landed`、`parried`、`damaged`、招式时间和换相时机。没有修改任何判定矩形、伤害值、无敌帧、连段树、音效映射或玩家存档格式。
- 参考 [PixelFX](https://github.com/patch-gg/pixelfx) 的小画幅、色/光分层、分帧观察与实景复核工作法。没有拷贝该库的特效、引擎代码、字体或角色，也不需要安装它。

## 复现与检查

从仓库根目录运行（Python 只用标准库；Godot 版本 4.7.2）：

```sh
python tools/bake_combat_loom.py --check
godot --headless --editor --import --path .
godot --headless --path . --fixed-fps 120 --script res://tools/verify_combat_loom.gd
godot --headless --path . --fixed-fps 120 --script res://tools/verify_needle_feedback.gd
godot --headless --path . --fixed-fps 120 --script res://tools/verify_foe_score.gd
godot --headless --path . --fixed-fps 120 --script res://tools/verify_thread_fight.gd
```

不带 `--check` 运行烘图脚本可重建两个 PNG。截图需要图形渲染器，不能传 `--headless`。请针对旧、新两份检出各执行一次，使用同一个版本的截图脚本（旧版没有这个脚本，可复制到测试用的旧检出）。不要用日常存档，使用独立的用户数据目录。

```sh
# IORI_FX_CAPTURES 指向本次截图目录（Windows: $env:IORI_FX_CAPTURES=...）。
godot --path . --resolution 960x540 --fixed-fps 120 --script res://tools/capture_combat_loom.gd
godot --path . --resolution 960x540 --fixed-fps 120 --script res://tools/verify_needle_feedback.gd -- --feedback-capture
# 将 .godot/needle-feedback-captures 中生成的 01–05 五张 PNG 加入对应截图目录。
python tools/build_combat_loom_review.py /path/to/old-captures /path/to/new-captures /path/to/review.html
```

对照页包含 7 个玩家场景、12 × 3 个 Boss 场景和 30 个可播放/逐帧的特效。Boss 截图是实景定镜以便公平比较，不是战斗通关录像；通关由 `verify_thread_fight.gd` 单独验证。性能预算不等同于手机实测帧率。
