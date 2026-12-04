"""把 Ark 生成的立绘修进游戏帧：
  1. 裁主体 → 缩到 48px 高（玩家帧内 sprite 尺寸）
  2. 量化回 28 色板
  3. 贴入 80x80 帧底（脚底 y=78），生成 idle 基础帧
  4. 输出对比图（旧帧 vs Ark 新帧）

不做完整动画替换——本次目标是给用户看「Ark 直出 → 游戏帧」的效果。
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = Path(r"D:\Program Files\Projects\personal\actGame")
sys.path.insert(0, str(ROOT / "artqa"))
from artqa.palette import load_palette  # noqa: E402
from artqa.config import repo_path  # noqa: E402

SRC = ROOT / "docs" / "refs" / "ai" / "ori_ark_raw.jpeg"
OUT_DIR = ROOT / "art" / "characters" / "ori" / "frames_ark"
OUT_DIR.mkdir(exist_ok=True)

PAL = load_palette(repo_path("art/palette.gpl"),
                   repo_path("art/palette.hex.txt"))
pal_colors = [tuple(int(v) for v in c) for c in PAL.colors]

INK = (18, 20, 42)


def nearest(c):
    best = min(pal_colors, key=lambda q: sum((q[i] - c[i]) ** 2 for i in range(3)))
    return best


# ── 1. 主体裁切（非黑背景包围盒）──
im = Image.open(SRC).convert("RGBA")
a = np.array(im)
# 黑背景判定：三通道都 < 30
bg = (a[..., 0] < 30) & (a[..., 1] < 30) & (a[..., 2] < 30)
vis = ~bg
ys, xs = np.where(vis)
x0, x1, y0, y1 = xs.min(), xs.max(), ys.min(), ys.max()
crop = im.crop((x0, y0, x1 + 1, y1 + 1))
print(f"主体裁切 {crop.size}")

# ── 2. 缩到 48px 高（游戏内玩家精灵高度）──
tw = max(1, round(crop.width * 48 / crop.height))
small = crop.resize((tw, 48), Image.LANCZOS)
sa = np.array(small)

# ── 3. 量化到 28 色板 + 半透明二值 ──
for y in range(sa.shape[0]):
    for x in range(sa.shape[1]):
        r, g, b, al = sa[y, x]
        if al < 128:
            sa[y, x] = (0, 0, 0, 0)
            continue
        if r < 40 and g < 40 and b < 40:
            sa[y, x] = (*INK, 255)     # 深色像素归描边
            continue
        best = nearest((int(r), int(g), int(b)))
        sa[y, x] = (*best, 255)
quant = Image.fromarray(sa)
print(f"量化后 {quant.size}")

# ── 4. 贴入 80x80 帧（脚底 y=78，水平居中）──
frame = Image.new("RGBA", (80, 80), (0, 0, 0, 0))
ox = (80 - quant.width) // 2
oy = 78 - 48
frame.alpha_composite(quant, (ox, oy))
frame.save(OUT_DIR / "ori_ark_idle_0.png")
print(f"帧输出 {OUT_DIR / 'ori_ark_idle_0.png'}")

# ── 5. 对比图：旧帧 vs Ark 帧（4x 放大）──
old = Image.open(ROOT / "art/characters/ori/frames/ori_idle_0.png")
S = 4
w = (80 * 2 + 30) * S
h = 84 * S
cmp_img = Image.new("RGBA", (w, h), (26, 28, 42, 255))
cmp_img.alpha_composite(old.resize((80 * S, 80 * S), Image.NEAREST), (10, 10))
cmp_img.alpha_composite(frame.resize((80 * S, 80 * S), Image.NEAREST),
                        ((80 + 30) * S, 10))
cmp_img.save(ROOT / "docs" / "refs" / "ai" / "ori_ark_compare.png")
print("对比图 docs/refs/ai/ori_ark_compare.png")
