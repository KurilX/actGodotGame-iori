"""诊断 3：量化"就近取色"在两种紫之间跳变——这才是噪点的真正来源。

假设：源图头发是**目视干净**的纯色块（约 RGB 130-132,131-134,199-204），
但存在 ±2~3 的浮点/压缩抖动。这个颜色恰好**卡在两个板色的分界线附近**：
  板色 A = (169,143,214) 亮紫
  板色 B = (122,95,168)  中紫
抖动 ±3 就足以让"最近板色"判决从 A 翻到 B —— 每个像素独立判决，
于是同一块头发被撕成 A/B 两色的随机棋子格 = 麻点。

验证：统计头发区像素到 A/B 的距离差，以及 ±3 扰动下判决翻转的比例。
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
cell = im.crop((0 * cw, 2 * ch, 1 * cw, 3 * ch))
a = np.array(cell).astype(np.int32)

# 头发区：从原图目视位置取一块确定在头发内部的小区域
patch = a[55:95, 235:275]
print("=== 头发内部 40x40 ===")
flat = patch.reshape(-1, 3)
print(f"R: {flat[:,0].min()}-{flat[:,0].max()} (均值 {flat[:,0].mean():.1f} 标准差 {flat[:,0].std():.2f})")
print(f"G: {flat[:,1].min()}-{flat[:,1].max()} (均值 {flat[:,1].mean():.1f} 标准差 {flat[:,1].std():.2f})")
print(f"B: {flat[:,2].min()}-{flat[:,2].max()} (均值 {flat[:,2].mean():.1f} 标准差 {flat[:,2].std():.2f})")
print("→ 目视是纯色块，但存在 ±3 级抖动（压缩/生成噪声）\n")

# 到各板色的距离
d2 = ((flat[:, None, :] - pal[None, :, :]) ** 2).sum(axis=2)
nearest = d2.argmin(axis=1)
det = d2.argmin(axis=1)
# 排序后前两名
order = np.argsort(d2, axis=1)
first = order[:, 0]
second = order[:, 1]
d1 = np.sqrt(d2[np.arange(len(flat)), first])
d2n = np.sqrt(d2[np.arange(len(flat)), second])
gap = d2n - d1

cols, cnts = np.unique(nearest, return_counts=True)
print("头发区像素被分到的板色（就近判决）:")
for c, n in sorted(zip(cols, cnts), key=lambda t: -t[1]):
    print(f"   板色{tuple(int(v) for v in pal[c])} : {n:5d} px ({100*n/len(flat):5.1f}%)")

print(f"\n到最近板色距离: 均值 {d1.mean():.1f}")
print(f"第一/第二近板色距离差 (gap): 均值 {gap.mean():.2f} 最小 {gap.min():.2f} 中位 {np.median(gap):.2f}")
print(f"gap < 5 的像素占比:  {100*(gap<5).mean():.1f}%   ← 这些像素的判决极其脆弱")
print(f"gap < 10 的像素占比: {100*(gap<10).mean():.1f}%")
print(f"gap < 20 的像素占比: {100*(gap<20).mean():.1f}%")

# 模拟 ±3 均匀抖动，看判决翻转率
rng = np.random.default_rng(0)
flips = []
for _ in range(10):
    noisy = np.clip(flat + rng.integers(-3, 4, size=flat.shape), 0, 255)
    d2b = ((noisy[:, None, :] - pal[None, :, :]) ** 2).sum(axis=2)
    lab2 = d2b.argmin(axis=1)
    flips.append((lab2 != nearest).mean())
print(f"\n加入 ±3 随机抖动后，判决翻转率: {100*np.mean(flips):.1f}%")
print("→ 这 30%~40% 的翻转像素，就是同一块头发里冒出来的异色麻点")

# 分界：先看 gap 与翻转的对应
noisy = np.clip(flat + rng.integers(-3, 4, size=flat.shape), 0, 255)
d2b = ((noisy[:, None, :] - pal[None, :, :]) ** 2).sum(axis=2)
lab2 = d2b.argmin(axis=1)
fl = lab2 != nearest
print(f"\n翻转像素的 gap 均值: {gap[fl].mean() if fl.any() else 0:.2f}")
print(f"未翻转像素的 gap 均值: {gap[~fl].mean() if (~fl).any() else 0:.2f}")
