# 《缀》actGodotGame-iori

战役地图：[离线全图与出口预览](docs/campaign-atlas.html) · [地形、章节机关与维护说明](docs/CAMPAIGN-ATLAS.md)


可爱二次元风格的 **Q 版像素横版类银河恶魔城**动作游戏，Godot 4.7 实现。

主角「织」是一名少女缝补匠，用线与针战斗。每一次变强都是学会一种新的「缝法」，而每一种缝法都在改写地图本身——**能力既是战斗词汇，也是地图词汇**。

## 手柄操作（桌面 / Web）

手柄无需切换开关。主菜单、设置和地图都支持十字键或左摇杆；摇杆回中再推才移动到下一项。用键盘、鼠标或触屏操作时，提示随输入方式切换。游戏按标准手柄位置识别，未识别到具体型号时显示「南、东、西、北」，分别是右手四个面键的下、右、左、上。

| 操作 | Xbox | PlayStation |
| --- | --- | --- |
| 水平移动 / 菜单导航 | 左摇杆或十字键 | 左摇杆或十字键 |
| 跳跃（长按跳得更高） / 确认 | A | × |
| 薄台下落 | 摇杆或十字键下 + A | 摇杆或十字键下 + × |
| 闪避 / 面板返回 / 跳过演出 | B | ○ |
| 轻击 / 重击 | X / Y | □ / △ |
| 村牌 / 村内交谈 | RB，村内也可 A | R1，村内也可 × |
| 暂停 / 本室地图 / 招式手册 | Menu / View / LB | Options / Share（Create） / L1 |

PlayStation 的文字提示用 X、O、[]、Tri 表示 ×、○、□、△。从暂停可进入章节地图和全境图。章节地图：上下选操作、左右换章节；本室地图标出出口和位置。主线门沿出口方向走，支路门在门前停步。蓝色弹丸在近身时挥刀即可弹反；主动招式沿用轻重连段，不另占按键。返回、确认按**松开**生效，避免跳过过场后误闪避。存档码文本可用键盘输入或粘贴，不依赖手柄输入文字。

网页版请先点击游戏画面使其获得焦点，再在已连接的手柄上按一下键。若系统或浏览器不向游戏提供标准布局，按屏幕提示按位置操作。拔掉手柄可继续用键鼠，重新连接后按键即可接管。

## 村庄支线：渡口的瓷扣

从主菜单开始战役。在第一章「月瓷庭」的夜渡口、第二章「荧菌深林」的菌伞径，出生点向右不远处各有一块村牌。站在牌边按 `E` 或手柄十字键上，触屏可点「访村」。也可按 `M` 打开针路，选择已解锁的前两章，再选「访村」。

在瓷灯村和菌桥村沿街步行，靠近村民按 `E` / `Enter`、手柄 A 或点「交谈」。每村各有三位居民和一场集体演出；提前收起未读完的谈话不会替你完成见闻。离村会回到原战斗位置，村庄不影响主线通关和结局。已读故事和跨村信物跟随战役存档；退出游戏后继续从原章节房间开始。

## 当前进度

已完成一个可跑通的垂直切片骨架：

- **移动手感**：跑、跳（大跳 / 小跳）、Coyote Time、跳跃输入缓冲、急转向加成
- **轻攻击四连连段树**：砍 → 回斩 → 下劈 → 终结，每段有独立的时长、判定框、伤害与刀光
- **闪避**：冲刺位移 + 无敌帧 + 完美闪避判定（可触发子弹时间）
- **动画**：待机 / 跑 / 跳 / 落地 / 四段攻击 / 闪避，共 45 帧，全部程序化生成
- **战斗反馈**：命中判定、受击闪白、击退、落地阴影

验证：19 项自动化测试全部通过（10 项移动 + 9 项战斗）。

## 运行

需要 [Godot 4.7+](https://godotengine.org/download)。

```bash
# 用编辑器打开
godot --path .

# 直接运行（进入灰盒测试房）
godot --path .
```

仓库里不含 Godot 的导入缓存（`.godot/`），首次打开会自动重新导入资源，稍等片刻即可。

## 在线试玩（浏览器）

推送到 `main` 后，GitHub Actions 会自动导出 Web 版并发布到 GitHub Pages：

**https://kurilx.github.io/actGodotGame-iori/** ← 点击即玩

- 工作流在 [.github/workflows/deploy-web.yml](.github/workflows/deploy-web.yml)，每次推送自动构建，也可在 Actions 页手动触发
- 首次启用需在仓库 **Settings → Pages → Source** 选择 **GitHub Actions**
- 导出用官方 Web 模板，**单线程模式**（`variant/thread_support=false`），因此不需要服务器配置 `SharedArrayBuffer` 交叉源隔离头，GitHub Pages 直接可跑
- 渲染器必须是 `gl_compatibility`（WebGL 2.0）；本项目一开始就用的兼容渲染器，无需改动

构建产物不进仓库，由 CI 每次现构建，仓库体积保持在 ~10MB。

## 操作

| 动作 | 键盘 | 手柄 | 触屏 |
|---|---|---|---|
| 左右移动 | `A` / `D` | 十字键 / 左摇杆 | 左下 ◀ ▶ |
| 跳跃 | `空格` | A | 右下 ↑ |
| **轻攻击**（按住连打 4 连） | `J` | X | 右下细斜线键 |
| **重攻击**（按住连打 3 连） | `L` | Y | 右上粗斜线键 |
| 闪避 | `K` | B | 右侧双横线键 |

### 轻重攻击的区别

不只是数值放大，是两套不同的战斗节奏：

| | 轻攻击 | 重攻击 |
|---|---|---|
| 段数 | 4 连 | 3 连 |
| 单段时长 | 0.22–0.36s | **0.55–0.85s**（有明确蓄力前摇） |
| 总伤害 | 7 | **24** |
| 判定框 | 22×18 ～ 30×30 | **34×30 ～ 40×36** |
| 收招 | 打完回到第 1 段，可无限连 | **打完就收，需重新起手** |
| 取消窗口 | 55% 后可取消 | **92%**（几乎不能取消，必须打完） |
| 命中反馈 | 顿帧 0.04s / 震屏 1.2 | **顿帧 0.08–0.14s / 震屏 2.5–5.0** |
| 刀光 | 冷蓝细弧 | **橙金粗弧 + 双层残影**，终结段红色 |

出生点附近有一个训练木桩（不会还手，用来试连段），再往右有三个实际敌人。

### 三个敌人

| 敌人 | 类型 | 血量 | 特点 | 教玩家什么 |
|---|---|---|---|---|
| **苔团** | 近战 | 12 | 弹跳移动，前摇 0.42s 很长 | 学会「看前摇 → 闪避或打断」 |
| **灯笼虫** | 飞行 | 9 | 悬浮游走，攻击后后撤 | 学会主动追击，不能站着等 |
| **石守** | 重甲 | 26 | 前摇 0.6s 但伤害 2、抗击退 | 学会用**重攻击破霸体**，轻攻击打不断它 |

**触屏按键默认隐藏**（电脑上不会有多余的按钮）。三种方式打开：

| 方式 | 用法 | 适用 |
|---|---|---|
| URL 参数 | 网址后加 `?touch=1` | 手机上玩 |
| 命令行 | `godot --path . -- --touch` | 本地调试 |
| 运行时 | 按 `F2` 随时开关 | 任意平台 |

打开后是半透明按键（不挡角色），五个键支持多点触控，
可以同时「按住左移 + 连点攻击」。手机上建议直接收藏带 `?touch=1` 的链接。

> 为什么不做「自动识别触摸设备」：实测 web 端 `DisplayServer.is_touchscreen_available()`
> 在桌面浏览器里也会返回 true，导致电脑上一直显示按键。

按键布局的坐标不是随手摆的——在 480×270 这种小视口里，半径 26px 的按钮
直径就占屏宽 1/9，排布不对就会互相重叠（第一版 jump 与 attack 中心距 48px、
命中半径之和 88px，直接冲突）。当前布局经过两两间距计算，
`tools/verify_touch.gd` 里有对应断言守着。

## 技术规格

| 项目 | 值 |
|---|---|
| 内部分辨率 | 480 × 270 |
| 窗口 | 1440 × 810（整数 3× 缩放） |
| 主角身高 | 48 px（Q 版 2.5 头身） |
| 瓦片 | 12 × 12 |
| 色板 | 28 色硬上限 |
| 物理帧率 | 120 Hz |

**像素游戏的三个必开设置**（已在 `project.godot` 配好）：

```
display/window/stretch/scale_mode = integer
rendering/2d/snap/snap_2d_transforms_to_pixel = true
rendering/2d/snap/snap_2d_vertices_to_pixel = true
```

不开会怎样：非整数缩放导致像素大小不均、角色落在半像素位置抖动、观感直接崩。

## 动画与美术是程序化生成的

本项目的所有美术资源**不是手绘也不是 AI 直接产出**，而是由脚本从一张 48px 概念图派生：

```bash
python tools/make_placeholder_art.py   # 概念图 → 48px 占位精灵（去背景、量化到 28 色）
python tools/make_animation.py         # 单帧 → 四套基础动画 + 四段攻击 + 闪避
python tools/split_frames.py           # 横排图集 → 单帧 PNG（Godot 读的是这个）
python tools/add_contact_shadow.py     # 给脚底压暗，强化"踩在地上"的观感
python tools/make_slash_fx.py          # 生成四段刀光贴图
godot --headless --path . --import     # 让 Godot 重新导入
```

**顺序不能乱**：游戏引用的是 `art/characters/ori/frames/` 下的单帧，横排图集只是中间产物。只跑 `make_animation.py` 不生效。

## 本地工作台

四个工作台加一个导航页，本地服务默认只绑 `127.0.0.1`。详见[通用序列工作流、批次格式及启动诊断](tools/WORKBENCH_FLOW.md)。PNG 序列 ZIP 可跨工位或离线调整，不会自动写入游戏工程。

| 工作台 | 端口 | 启动 | 用途 |
|---|---|---|---|
| **导航中心** | 8760 | `python tools/hub_server.py --port 8760` | 一览所有工作台、健康检查、一键启停 |
| 视频 K 帧 | 8779 | `python tools/video_kframe_server.py --port 8779` | 逐帧挑衔接帧、抠白底、暂存区导出素材序列 |
| Ark 生图 | 8791 | `python tools/ark_gen_server.py --port 8791` | 参考图 + 提示词经 AgentPlan 生图，自动记账 plan 消耗 |
| 帧表切帧 | 8778 | `python tools/sheet_studio_server.py --port 8778` | 一张多格规格表 → 自动抠图分帧 → 对位/帧时长/播放 → 导出帧 |
| 动画帧对齐 | 8777 | `python tools/layout_server.py --port 8777` | 打开本次批次或本地 ZIP，调整位置、缩放与 hold，下载 PNG 序列 |

**从导航中心开始**（推荐）：<http://127.0.0.1:8760/>

一页看全部工作台的在线状态（真发 HTTP 请求探活，不只是看端口）、点卡片直接跳转、
「一键启动全部」把没在跑的都拉起来。只有导航中心自己启动的进程能在页面上停止，
别处启动的会标成「外部进程」，避免误杀别的会话。

**命令行一键启动**（已在跑的端口自动跳过）：

```powershell
powershell -NoProfile -File tools\start_workbenches.ps1           # 启动全部
powershell -NoProfile -File tools\start_workbenches.ps1 -Stop     # 停掉全部
powershell -NoProfile -File tools\start_workbenches.ps1 -Restart  # 全部重启
```

> 这些是普通 python 进程，不是常驻服务：电脑重启 / 休眠太久 / 会话间隔过长时会被系统回收。
> 打不开就先跑上面的启动脚本。


生图工作台默认调用真实的 plan 接口（会消耗额度，提交前有确认框）；
加 `--fake` 走本地合成图，不联网也不花钱，用于联调。参考图按原图直传，
不缩放不重编码。说明见 [docs/ARK-GEN-WORKBENCH.md](docs/ARK-GEN-WORKBENCH.md)。

帧表切帧工作台说明见 [docs/SHEET-STUDIO.md](docs/SHEET-STUDIO.md)：
自动识别「深色表头条 + 白纸卡片」结构的格子，抠图时连脚下投影一起抠、
丢掉水印；每帧可拖动/缩放，并可单独设 **hold**（停留几帧，例如 3 帧 / 1 帧）。
默认导出**原始分辨率**（动画帧测试用），需要接游戏时才切到 80×80。

帧间衔接（补帧）见 [docs/INTERP-FRAMES.md](docs/INTERP-FRAMES.md)：
四种插值手段（叠化/位移补间/光流/拖影）的实测对比，以及为什么
IoU < 0.25 的姿势跳跃靠插值补不动、应该改节奏或重画关键帧。

视频 K 帧工作台说明见 [docs/VIDEO-KFRAME-WORKBENCH.md](docs/VIDEO-KFRAME-WORKBENCH.md)：
三个抠图引擎（RMBG-1.4 / anime-seg / 边缘泛洪）的取舍与实测数据、
PS 风格的手动修补画笔、逐帧精修的磁盘缓存与台账、预览区滚轮缩放。

> 抠图模型（`tools/vendor/models/` 下两个 ONNX，共 336MB）和 K 帧产物、
> 缓存都不入库，首次使用需自行下载，见该文档末尾。

## 自动化测试

```bash
godot --headless --path . --script tools/verify_headless.gd   # 移动手感 10 项
godot --headless --path . --script tools/verify_combat.gd     # 战斗系统 9 项
python -m pytest tools/tests/test_sheet_cutter.py -q          # 帧表切帧 14 项
python tools/verify_sheet_studio_ui.py --port 8778            # 帧表工作台 UI 验收（Playwright）
```

三个脚本都不需要窗口，退出码 0 表示全通过，适合接 CI。

## 目录结构

```
.
├── project.godot              # 480x270 / 整数缩放 / 像素吸附 / 120Hz
├── scenes/
│   ├── bootstrap.tscn         # 启动场景
│   ├── player/player.tscn     # CharacterBody2D + 45 帧 SpriteFrames + 判定框 + 阴影
│   └── rooms/room_greybox.tscn
├── src/
│   ├── bootstrap.gd
│   ├── player/
│   │   ├── player.gd          # 状态机 + 连段树 + 闪避（核心）
│   │   ├── attack_hitbox.gd   # 攻击判定框
│   │   └── shadow.gd          # 落地阴影
│   └── world/
│       ├── room_greybox.gd    # 数据驱动地形 + 相机
│       ├── training_dummy.gd  # 训练木桩
│       └── slash_sprite.gd    # 刀光播放器
├── art/
│   ├── palette.gpl/.gd/.hex.txt    # 28 色板（Aseprite 可直接导入）
│   ├── characters/ori/frames/      # 45 张单帧（游戏实际读取）
│   ├── fx/slash/                   # 12 张刀光贴图
│   └── concept/                    # 概念稿（生成占位素材的输入）
├── tools/                     # 素材生成 + 测试脚本
└── docs/
    ├── 01-游戏规划.md          # 玩法、BOSS、里程碑
    ├── 02-像素美术规范.md      # 尺度、色板、Q 版比例、动画帧预算
    └── 03-工程骨架说明.md      # 实现细节 + 13 条踩坑记录
```

## 设计文档

三份文档在 `docs/` 下：

- **[01-游戏规划.md](docs/01-游戏规划.md)** — 核心循环、主角设定、动作数值、BOSS 三阶段设计、4 周里程碑
- **[02-像素美术规范.md](docs/02-像素美术规范.md)** — 为什么是 480×270、28 色板、Q 版比例与动作辨识度补偿
- **[03-工程骨架说明.md](docs/03-工程骨架说明.md)** — 动画管线、测试说明、**13 条实打实的实现坑**

第 13 条坑值得单独提：`SpriteFrames` 里写 `region` 字段**不会裁剪贴图**，整条图集会被当成一整张画出来（表现为画面里并排出现多个角色，间隔正好等于帧宽）。我一开始误判成窗口残影，花了很多时间查交换链，全查错了。

## 下一步

- 敌人 AI 与首个 BOSS「瓷面的守夜人」（三阶段，P2 考弹反、P3 考缝缀）
- 「缝缀」能力：缝合出的平台是真实物理体，能站、能挡弹道、能被 BOSS 撞碎
- 房间切换与存档点
- 音乐与音效

## 授权

代码与美术资源均为本项目原创。Godot Engine 遵循其自身的 MIT 协议。
