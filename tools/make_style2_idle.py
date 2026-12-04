"""CaChiu 风格玩家 idle 帧演示：直接在原生分辨率手绘，验证风格语言。

## 参考图反推的风格规则（用户 2026-11-27 定稿）

  · 色块内零杂色；每个逻辑区域只用 2~4 色阶
  · 全帧总色数 ~8~12
  · 描边只在明暗交界处选择性出现（发顶深色带），不是全轮廓均匀线
  · 形状由大方块拼成，1px 阶梯是有意的风格元素
  · 超大头 Q 版（游戏内 48px 精灵：头 ~24px 高）

## 画法

用矩形/行段拼，不生成噪点；色板从游戏 28 色板取（绿发/蓝斗篷系），
总色数控制在 9。
"""

import os
import sys
from pathlib import Path

from PIL import Image

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = Path(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT_DIR = ROOT / "art" / "characters" / "ori" / "frames_style2"
OUT_DIR.mkdir(exist_ok=True)

# ── 9 色迷你色板（全部来自游戏 28 色板）──
INK = (18, 20, 42)        # 01 描边/最深
HAIR = (110, 154, 107)    # 12 苔亮 → 绿发本体
HAIR_DK = (74, 107, 79)   # 10 苔中 → 绿发暗部
HAIR_HI = (168, 232, 198)  # 21 发色亮 → 高光点
SKIN = (251, 227, 210)    # 23 肤亮 → 脸
SKIN_DK = (226, 180, 155)  # 24 肤暗 → 脸下缘
CAPE = (79, 61, 116)      # 14 紫藤暗 → 斗篷本体
CAPE_DK = (42, 58, 99)    # 03 夜中 → 斗篷暗部
EYE = (18, 20, 42)        # 眼睛用 ink

W, H = 80, 80
FEET_Y = 78


def R(px, x0, y0, x1, y1, c):
    """实心矩形（含端点）"""
    for y in range(y0, y1 + 1):
        for x in range(x0, x1 + 1):
            px[x, y] = (*c, 255)


def HLINE(px, x0, x1, y, c):
    for x in range(x0, x1 + 1):
        px[x, y] = (*c, 255)


def draw_idle() -> Image.Image:
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    px = im.load()

    cx = 40          # 中心线

    # ── 头部（超大头）：宽 26 高 24 ──
    # 发顶深色带（选择性描边：只在最顶两行，参考图的深色发根）
    HLINE(px, cx - 9, cx + 9, 20, INK)
    HLINE(px, cx - 11, cx + 11, 21, INK)

    # 发髻（顶部大块，参考图的"圆团呆毛"，2 色阶）
    R(px, cx - 4, 14, cx + 4, 19, HAIR)
    R(px, cx - 3, 13, cx + 3, 13, HAIR)
    R(px, cx - 2, 12, cx + 2, 12, HAIR)
    # 发髻暗部（左下）
    R(px, cx - 4, 17, cx - 1, 19, HAIR_DK)

    # 发主体：超大圆块（顶部窄、中部最宽、底部微收），硬边阶梯圆角
    R(px, cx - 9, 22, cx + 9, 22, HAIR)
    R(px, cx - 11, 23, cx + 11, 23, HAIR)
    R(px, cx - 12, 24, cx + 12, 38, HAIR)
    R(px, cx - 11, 39, cx + 11, 39, HAIR)

    # 发暗部：底部两行 + 左侧竖条（月光右上 → 左下暗）
    HLINE(px, cx - 12, cx + 12, 38, HAIR_DK)
    HLINE(px, cx - 12, cx + 12, 39, HAIR_DK)
    R(px, cx - 12, 28, cx - 10, 37, HAIR_DK)

    # 高光：左上 2x2 大点 + 2 个 1px（参考图的白点语言，块状不是散点）
    R(px, cx - 8, 25, cx - 7, 26, HAIR_HI)
    px[cx - 9, 27] = (*HAIR_HI, 255)
    px[cx - 5, 24] = (*HAIR_HI, 255)

    # ── 脸：嵌入发内的大肤色块（下半部）──
    R(px, cx - 9, 31, cx + 9, 40, SKIN)
    # 脸下缘暗 1 行
    HLINE(px, cx - 9, cx + 9, 40, SKIN_DK)
    # 刘海下缘：参差的 1px 阶梯（发/脸交界，各列不同高度）
    for x, y in ((cx - 9, 30), (cx - 6, 29), (cx - 3, 30), (cx, 29),
                 (cx + 3, 30), (cx + 6, 29), (cx + 9, 30)):
        px[x, y] = (*HAIR, 255)
    # 两侧发须：垂到脸侧的 2px 宽发条
    R(px, cx - 11, 34, cx - 10, 42, HAIR)
    R(px, cx + 10, 34, cx + 11, 42, HAIR)
    HLINE(px, cx - 11, cx - 10, 43, HAIR_DK)
    HLINE(px, cx + 10, cx + 11, 43, HAIR_DK)

    # 眼睛：两个 4x3 ink 方块（参考图的黑方眼，间距大），
    # 眼顶各嵌 2x1 发色过渡（黑方眼不是纯黑块，顶部有发影）
    R(px, cx - 7, 33, cx - 4, 35, EYE)
    R(px, cx + 4, 33, cx + 7, 35, EYE)
    HLINE(px, cx - 6, cx - 5, 33, HAIR_DK)
    HLINE(px, cx + 5, cx + 6, 33, HAIR_DK)
    # 嘴：1 个 2x1 小块
    HLINE(px, cx - 1, cx + 1, 38, EYE)

    # ── 身体（小）：斗篷方块，宽 = 头的一半，高比头短 ──
    R(px, cx - 6, 44, cx + 6, 56, CAPE)
    # 斗篷暗部：左半侧（月光右上）
    R(px, cx - 6, 44, cx - 1, 56, CAPE_DK)
    # 领口：脸下方 1px ink 线（头身交界的暗带）
    HLINE(px, cx - 6, cx + 6, 44, INK)
    # 斗篷下摆参差（阶梯）
    for x, y in ((cx - 6, 57), (cx - 2, 57), (cx + 3, 57), (cx + 6, 57)):
        px[x, y] = (*CAPE_DK, 255)

    # ── 腿：两条 4x8 深色块 ──
    R(px, cx - 4, 58, cx - 1, 68, CAPE_DK)
    R(px, cx + 1, 58, cx + 4, 68, CAPE_DK)
    # 脚：两个 6x3 ink 块（参考图的深色小脚）
    R(px, cx - 6, 69, cx - 1, 71, INK)
    R(px, cx + 1, 69, cx + 6, 71, INK)

    return im


def draw_idle_blink() -> Image.Image:
    """眨眼帧：眼睛换成 1px 细线（第 3 帧用）"""
    im = draw_idle()
    px = im.load()
    cx = 40
    # 抹掉方眼
    for y in range(31, 34):
        for x in list(range(cx - 6, cx - 3)) + list(range(cx + 4, cx + 7)):
            px[x, y] = (*SKIN, 255)
    # 闭眼细线
    HLINE(px, cx - 6, cx - 4, 33, EYE)
    HLINE(px, cx + 4, cx + 6, 33, EYE)
    return im


def main():
    f0 = draw_idle()
    f0.save(OUT_DIR / "cachiu_idle_0.png")
    f1 = draw_idle_blink()
    f1.save(OUT_DIR / "cachiu_idle_1.png")
    f1.save(OUT_DIR / "cachiu_idle_2.png")
    f0.save(OUT_DIR / "cachiu_idle_3.png")

    # 色数审计
    colors = set()
    px = f0.load()
    for y in range(H):
        for x in range(W):
            c = px[x, y]
            if c[3] > 0:
                colors.add(c[:3])
    print(f"色数 {len(colors)} / 目标 ≤12")
    for c in sorted(colors):
        print("   ", c)

    # 对比图：现行帧 vs CaChiu 风（4x）
    old = Image.open(ROOT / "art/characters/ori/frames/ori_idle_0.png")
    S = 4
    img = Image.new("RGBA", ((80 * 2 + 30) * S, 84 * S), (26, 28, 42, 255))
    img.alpha_composite(old.resize((80 * S, 80 * S), Image.NEAREST), (10, 10))
    img.alpha_composite(f0.resize((80 * S, 80 * S), Image.NEAREST),
                        ((80 + 30) * S, 10))
    out = ROOT / "docs" / "refs" / "ai" / "ori_style2_compare.png"
    img.save(out)
    print(f"对比图 {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
