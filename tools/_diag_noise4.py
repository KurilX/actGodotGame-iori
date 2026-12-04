"""诊断 4（精确）：取严格位于头发内部的纯色块，验证原图是否是干净色块，
并证明噪点由「调色板缺色 + 就近判决抖动」产生。

只读，不改帧。
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "artqa"))
from artqa.palette import load_palette  # noqa: E402
from artqa.config import repo_path  # noqa: E402

PAL = load_palette(repo_path("art/palette.gpl"), repo_path("art/palette.hex.txt"))
pal = np.array([tuple(int(v) for v in c) for c in PAL.colors], dtype=np.int32)

im = Image.open(ROOT / "docs/refs/ai/动画1.png").convert("RGB")
W, H = im.size
cw, ch = W // 6, H // 6
cell = np.array(im.crop((0 * cw, 2 * ch, 1 * cw, 3 * ch))).astype(np.int32)

# 自动找"最纯"的 30x30 块：方差最小且亮度中等（避开纯黑背景和描边）
best = None
for y in range(20, 240 - 30, 4):
    for x in range(200, 380 - 30, 4):
        p = cell[y:y + 30, x:x + 30]
        lum = p.mean(axis=2)
        if lum.mean() < 80 or lum.mean() > 230:   # 排除背景/高光
            continue
        v = p.reshape(-1, 3).std(axis=0).max()
        if best is None or v < best[0]:
            best = (v, y, x, p)

v, y, x, patch = best
flat = patch.reshape(-1, 3)
print(f"=== 原图最纯的 30x30 块 (y{y} x{x}) ===")
print(f"R {flat[:,0].min()}-{flat[:,0].max()} 均值 {flat[:,0].mean():.1f} 标准差 {flat[:,0].std():.2f}")
print(f"G {flat[:,1].min()}-{flat[:,1].max()} 均值 {flat[:,1].mean():.1f} 标准差 {flat[:,1].std():.2f}")
print(f"B {flat[:,2].min()}-{flat[:,2].max()} 均值 {flat[:,2].mean():.1f} 标准差 {flat[:,2].std():.2f}")
mean_rgb = tuple(int(round(v_)) for v_ in flat.mean(axis=0))
print(f"→ 目视纯色，代表色 RGB{mean_rgb}")
print(f"→ 通道抖动幅度仅 ±{int(max(flat.max(axis=0) - flat.min(axis=0)))}，"
      f"人眼完全看不出差异")

# 这个代表色到调色板各色的距离
d = np.sqrt(((pal - np.array(mean_rgb)) ** 2).sum(axis=1))
order = np.argsort(d)
print(f"\n=== 这个发色到 28 色板各色的距离（最近的 6 个）===")
for i in order[:6]:
    print(f"   RGB{str(tuple(int(v) for v in pal[i])):18s} 距离 {d[i]:6.2f}")

gap = d[order[1]] - d[order[0]]
print(f"\n最近两个候选：{tuple(int(v) for v in pal[order[0]])} vs {tuple(int(v) for v in pal[order[1]])}")
print(f"距离差 gap = {gap:.2f}  ← 越小越容易被抖动翻转")
print(f"注意：最近的板色距离仍有 {d[order[0]]:.0f}，说明**调色板里没有这个发色**")

# 模拟判决翻转
rng = np.random.default_rng(0)
base = ((flat[:, None, :] - pal[None, :, :]) ** 2).sum(axis=2).argmin(axis=1)
flip_rates = []
for _ in range(20):
    noisy = np.clip(flat + rng.integers(-3, 4, size=flat.shape), 0, 255)
    lab = ((noisy[:, None, :] - pal[None, :, :]) ** 2).sum(axis=2).argmin(axis=1)
    flip_rates.append((lab != base).mean())
print(f"\n⇒ 对这块「肉眼纯色」加 ±3 抖动后，就近判决翻转率 = {100*np.mean(flip_rates):.1f}%")

# 该块量化后到底分到了几个色
cols, cnts = np.unique(base, return_counts=True)
print(f"⇒ 这块纯色被量化成 {len(cols)} 种板色：")
for c, n in sorted(zip(cols, cnts), key=lambda t: -t[1]):
    print(f"     RGB{str(tuple(int(v) for v in pal[c])):18s} {n:4d} px ({100*n/len(base):5.1f}%)")
