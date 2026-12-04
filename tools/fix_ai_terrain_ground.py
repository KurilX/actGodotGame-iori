"""把 AI 地形带修成游戏可用的 terrain.png。

## 源图问题

`docs/refs/ai/ai_terrain_ground.png`（2048x512）：

  · 右下角 "AI生成 WORKBUDDY" 水印
  · 背景是纯黑（不是透明），需转成透明
  · 几十万种抗锯齿过渡色，必须量化到 28 色板
  · 像素颗粒约 8px，需要缩到 1/8 才是真像素画

## 输出

`art/scene/terrain.png`（2400x540），保持：
  · 地面顶 y=480，往上 60px 是可见立面
  · 与关卡 JSON 的 SOLIDS 对齐（地形贴图不参与碰撞，只做视觉）

## 与房屋形状的对齐

地形贴图是**整幅 2400x540**，但关卡地形是多个矩形。
AI 生成的是"一整条连续地面带"，只能铺在地面那一段。
台阶/高台仍由原程序化流程绘制，这里只**替换地面带的贴图**。

做法：把 AI 带缩放到 2400 宽，贴到 y=480 以下，
台阶区域让原生成结果覆盖回来。
"""

import os
import sys

from PIL import Image, ImageFilter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "docs", "refs", "ai", "ai_terrain_ground.png")
OUT = os.path.join(ROOT, "art", "scene", "terrain_ai_ground.png")

ROOM_W, ROOM_H = 2400, 540
GROUND_Y = 480

# 项目 28 色板（石/土/草）
PALETTE = {
    "ink":        "#12142A",
    "stone_hi":   "#7B8699",
    "stone":      "#5A6478",
    "stone_dk":   "#394051",
    "dirt_hi":    "#5E5470",
    "dirt":       "#453D58",
    "dirt_dk":    "#332C44",
    "moss_hi":    "#6E9A6B",
    "moss":       "#4A6B4F",
    "moss_dk":    "#2E4634",
    "grass":      "#5A8A5E",
    "grass_hi":   "#7FA86E",
    "grass_dk":   "#3E5F42",
    "rock_mid":   "#6A6E85",
    "rock_deep":  "#2A2C42",
}


def hex_rgb(h):
    h = h.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


def main():
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    im = Image.open(SRC).convert("RGB")
    W, H = im.size
    print(f"源图 {W}x{H}")

    # ── 1. 裁水印 ──
    im = im.crop((0, 0, W - 230, H))
    W, H = im.size
    print(f"裁水印后 {W}x{H}")

    # ── 2. 缩到目标像素网格 ──
    #
    # **关键：像素必须是正方形。**
    #
    # 游戏里可见的地面带是 2400x60（40:1），而 AI 图是 4:1 ——
    # 直接横向拉成 2400 宽会把每个像素拉长 10 倍，糊成一条（实测）。
    #
    # 正确做法：选一个整数像素尺寸 PX，使
    #   2400 / PX 为整数（横向格数）
    #   60  / PX 为整数（纵向格数）
    # PX=3 → 800 x 20 格。20 行足够表现 草层(3) + 土(4) + 岩(13)。
    PX = 3
    GW = ROOM_W // PX          # 800
    GH = 180 // PX             # 60
    # 先纵向裁掉 AI 图下半部（只保留草+土+上部岩），再缩到 GH 行
    keep_h = int(H * 1.0)
    strip = im.crop((0, 0, W, keep_h))
    small = strip.resize((GW, GH), Image.LANCZOS)
    print(f"像素网格 {small.size}（每格 {PX}px）")

    # ── 3. 量化到色板（最近邻加权）──
    pal = [(hex_rgb(v), k) for k, v in PALETTE.items()]

    def nearest(c):
        r, g, b = c
        best, bd = pal[0][0], 1e9
        for (pr, pg, pb), _ in pal:
            # 绿色加权：草皮是主要识别特征，不该被灰吃掉
            d = ((r - pr) ** 2 + (g - pg) ** 2 * 1.3 + (b - pb) ** 2 * 1.0)
            if d < bd:
                bd, best = d, (pr, pg, pb)
        return best

    q = Image.new("RGB", small.size, (0, 0, 0))
    sp = small.load()
    qp = q.load()
    for y in range(small.height):
        for x in range(small.width):
            qp[x, y] = nearest(sp[x, y])

    used = set()
    for y in range(small.height):
        for x in range(small.width):
            used.add(qp[x, y])
    print(f"量化后 {len(used)} 色")

    # ── 4. 放大到一屏宽，纵向拉伸对齐 ──
    #
    # 目标：铺满 2400 宽，从 y=480-可见高度 到 540。
    # AI 图高 512/8=64，缩放后约 64px，正好覆盖 "地面顶往上 30 +
    # 往下 34" 的范围。这里保留原比例横向缩放。
    band = q.resize((ROOM_W, 180), Image.NEAREST)
    print(f"地形带 {band.size}（正方形像素 {PX}px）")

    # ── 5. 贴到底部 + 下半部补暗色 ──
    # **不要纵向平铺 —— 会出黑横带。**
    #
    # 平铺时每段纹理的底部是暗色碎石堆（实测亮度从 91 掉到 33），
    # 重复 4 次就在画面上形成 4 条粗黑横带，像地形裂开。
    #
    # 正确做法：取纹理**中段最均匀的那 40px**（亮度 77~113 的岩体），
    # 纵向拉伸（不是平铺）覆盖整幅高度。拉伸会让石块略变高，
    # 但因为是均匀岩体，看不出失真。
    #
    # **纵向拉伸会出竖条纹**（同一列被拉成一条），
    # 平铺会出黑横带（段底是暗碎石）。
    #
    # 正解：取中段 40px 均匀岩体，**纵向循环**平铺（modulo，不是拉伸），
    # 并且**每一段做不同的横向偏移** —— 石头图案错开，
    # 就不会看出是同一段在重复，也不会出现贯穿的竖线。
    # **要取"纯岩体"那一段，不是顶部草皮。**
    #
    # band 是 180px 高（原 60 行 × 3）：
    #   y=0..59    草皮 + 草下浅土（实测绿占比最高 92%）
    #   y=60..119  纯岩体（主色 #4E4D5C，无绿色）
    #   y=120..179 底部暗碎石（主色 #261D28，很暗）
    # 第一版取 y=0..39，整幅地形变成绿草 + 黑带（实测）。
    core = band.crop((0, 60, ROOM_W, 120))
    ch = core.height
    core_px = core.load()

    out = Image.new("RGBA", (ROOM_W, ROOM_H), (0, 0, 0, 0))
    op = out.load()
    for y in range(ROOM_H):
        band_idx = y // ch                       # 第几段
        ly = y % ch                              # 段内行
        # 每段横向偏移不同，避免石头上下对齐
        xoff = (band_idx * 337) % ROOM_W
        for x in range(ROOM_W):
            sx = (x + xoff) % ROOM_W
            c = core_px[sx, ly]
            op[x, y] = c
    print(f"纵向循环 {ch}px 岩体 + 每段横向偏移，覆盖 {ROOM_W}x{ROOM_H}")

    out.save(OUT)
    print(f"输出 {OUT}")

    # 统计
    op = out.load()
    cols = set()
    for y in range(0, ROOM_H, 2):
        for x in range(0, ROOM_W, 2):
            p = op[x, y]
            if p[3] > 128:
                cols.add(p[:3])
    print(f"最终用色 {len(cols)} 种")
    return 0


if __name__ == "__main__":
    sys.exit(main())
