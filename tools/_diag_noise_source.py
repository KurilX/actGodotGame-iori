"""诊断：原图头顶区域到底是不是干净色块？噪点从管线哪一步产生？

只读分析，不改任何帧。
"""
import sys
from collections import Counter
from pathlib import Path

import numpy as np
from PIL import Image

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = Path(__file__).resolve().parent.parent

im = Image.open(ROOT / "docs/refs/ai/动画1.png").convert("RGB")
W, H = im.size
cw, ch = W // 6, H // 6
cell = im.crop((0 * cw, 2 * ch, 1 * cw, 3 * ch))   # 跳跃01
a = np.array(cell)
print(f"格子尺寸: {cell.size}")

# 用描边泛洪找人物（与 v7 一致），拿到人物 bbox
BG_T = 22
is_bg = (a[..., 0] < BG_T) & (a[..., 1] < BG_T) & (a[..., 2] < BG_T)
from collections import deque
h, w = a.shape[:2]
bg = np.zeros((h, w), bool)
q = deque()
for x in range(6, w - 6):
    for y in (6, h - 7):
        if is_bg[y, x] and not bg[y, x]:
            bg[y, x] = True; q.append((y, x))
for y in range(6, h - 6):
    for x in (6, w - 7):
        if is_bg[y, x] and not bg[y, x]:
            bg[y, x] = True; q.append((y, x))
while q:
    cy, cx = q.popleft()
    for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        ny, nx = cy + dy, cx + dx
        if 0 <= ny < h and 0 <= nx < w and not bg[ny, nx] and is_bg[ny, nx]:
            bg[ny, nx] = True; q.append((ny, nx))
fg = ~bg
ys, xs = np.where(fg)
y0, y1, x0, x1 = ys.min(), ys.max(), xs.min(), xs.max()
print(f"人物 bbox: y {y0}-{y1} x {x0}-{x1} ({x1-x0+1}x{y1-y0+1})")

# 头顶 = 人物顶部 1/3，取中间 60% 宽度（避开左右边缘）
head_y0 = y0
head_y1 = y0 + (y1 - y0) // 3
mx = int((x1 - x0) * 0.2)
head = a[head_y0:head_y1, x0 + mx:x1 - mx]
head_fg = fg[head_y0:head_y1, x0 + mx:x1 - mx]
px = head[head_fg]
print(f"\n=== 原图头顶内部区域 ({head.shape[1]}x{head.shape[0]}, {len(px)} 像素) ===")
if len(px):
    cols, cnts = np.unique(px.reshape(-1, 3), axis=0, return_counts=True)
    order = np.argsort(-cnts)
    print(f"唯一颜色数: {len(cols)}")
    print("前 10 种颜色:")
    for i in order[:10]:
        c = tuple(int(v) for v in cols[i])
        print(f"   RGB{str(c):18s} 占 {100*cnts[i]/len(px):5.1f}%  亮度={sum(c)//3}")
    # 颜色差异程度
    lum = px.mean(axis=1)
    print(f"亮度范围: {lum.min():.0f}-{lum.max():.0f}  (跨度 {lum.max()-lum.min():.0f})")
    print(f"亮度标准差: {lum.std():.2f}")
    # 相邻像素色差
    d = np.abs(np.diff(head.astype(int), axis=1)).mean(axis=2)
    m = head_fg[:, 1:] & head_fg[:, :-1]
    print(f"区域内相邻像素色差: 均值={d[m].mean():.2f} 中位={np.median(d[m]):.2f} 最大={d[m].max():.0f}")
    print(f"色差>15 的相邻对占比: {100*(d[m]>15).mean():.1f}%")
