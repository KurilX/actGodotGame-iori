"""诊断 2：直接在头发纯色区取小块，看原图是不是干净色块；
再走管线各步骤，看每一步引入多少种颜色/色差（定位噪点产生步骤）。

只读分析，不改帧。
"""
import sys
from collections import Counter
from pathlib import Path

import numpy as np
from PIL import Image

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "artqa"))
from artqa.palette import load_palette  # noqa: E402
from artqa.config import repo_path  # noqa: E402

PAL = load_palette(repo_path("art/palette.gpl"), repo_path("art/palette.hex.txt"))
pal = np.array([tuple(int(v) for v in c) for c in PAL.colors], dtype=np.uint8)

im = Image.open(ROOT / "docs/refs/ai/动画1.png").convert("RGB")
W, H = im.size
cw, ch = W // 6, H // 6
cell = im.crop((0 * cw, 2 * ch, 1 * cw, 3 * ch))
a = np.array(cell)

# 用亮度定位人物（跳过标签：标签在左上，取 x>200 区域）
bright = a.mean(axis=2) > 40
sub = bright[:, 200:410]
ys, xs = np.where(sub)
y0, y1 = ys.min(), ys.max()
x0, x1 = xs.min() + 200, xs.max() + 200
print(f"人物（x>200 区域）: y {y0}-{y1} x {x0}-{x1}  高={y1-y0+1} 宽={x1-x0+1}")

# 头发中心取 40x40 小块（人物顶部往下 15%~35%，横向居中）
hy0 = y0 + int((y1 - y0) * 0.12)
hy1 = hy0 + 40
hx0 = x0 + int((x1 - x0) * 0.35)
hx1 = hx0 + 40
patch = a[hy0:hy1, hx0:hx1]
print(f"\n=== 原图头发 40x40 小块 (y{hy0}-{hy1} x{hx0}-{hx1}) ===")
cols, cnts = np.unique(patch.reshape(-1, 3), axis=0, return_counts=True)
order = np.argsort(-cnts)
print(f"唯一颜色数: {len(cols)} / {patch.shape[0]*patch.shape[1]} 像素")
for i in order[:8]:
    c = tuple(int(v) for v in cols[i])
    print(f"   RGB{str(c):18s} {cnts[i]:5d} 次 ({100*cnts[i]/patch.size*100:.1f}%)")
lum = patch.reshape(-1, 3).mean(axis=1)
print(f"亮度: {lum.min():.0f}-{lum.max():.0f} 标准差={lum.std():.2f}")
d = np.abs(np.diff(patch.astype(int), axis=1)).mean(axis=2)
print(f"块内相邻色差: 均值={d.mean():.2f} 最大={d.max():.0f}")

# ---- 管线各步骤的颜色数变化 ----
print("\n=== 管线各步骤（目标 48px 高，scale=48/{}) ===".format(y1 - y0 + 1))
keep = bright[:, 200:410]  # 近似 mask
sub_img = cell.crop((200, y0, 411, y1 + 1))
bh, bw = sub_img.height, sub_img.width
scale = 48 / bh
print(f"人物 {bw}x{bh} -> 目标 {max(1,round(bw*scale))}x48  缩小倍数 ≈ {bh/48:.1f}x")


def uniq(x):
    return len(np.unique(x.reshape(-1, 3), axis=0))


def step_adjdiff(x):
    d = np.abs(np.diff(x.astype(int), axis=1)).mean(axis=2)
    return d.mean()


src = np.array(sub_img)
print(f"① 原图                    : 唯一色={uniq(src):6d} 相邻色差={step_adjdiff(src):.2f}")

box = np.array(sub_img.resize((max(1, round(bw * scale)), 48), Image.BOX))
print(f"② BOX 直缩到 48 高        : 唯一色={uniq(box):6d} 相邻色差={step_adjdiff(box):.2f}")

near = np.array(sub_img.resize((max(1, round(bw * scale)), 48), Image.NEAREST))
print(f"③ NEAREST 直缩到 48 高    : 唯一色={uniq(near):6d} 相邻色差={step_adjdiff(near):.2f}")


def quantize(x):
    flat = x[..., :3].reshape(-1, 3).astype(np.int32)
    dd = ((flat[:, None, :] - pal[None, :, :].astype(np.int32)) ** 2).sum(axis=2)
    return pal[dd.argmin(axis=1)].reshape(x.shape[:2] + (3,))


print(f"④ BOX 后再量化到 28 色板  : 唯一色={uniq(quantize(box)):6d} 相邻色差={step_adjdiff(quantize(box)):.2f}")
print(f"⑤ 原图先量化再 BOX 缩     : 唯一色={uniq(quantize(src)):6d} (源尺寸量化后)")
qb = np.array(Image.fromarray(quantize(src)).resize((max(1, round(bw * scale)), 48), Image.BOX))
print(f"   源量化+BOX 缩到 48 高   : 唯一色={uniq(qb):6d} 相邻色差={step_adjdiff(qb):.2f}")
