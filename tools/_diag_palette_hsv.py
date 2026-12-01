"""分析调色板 HSV 结构，为「色族量化」设计粗粒度分类。

用户观点：量化保留（保证风格统一），但**判定分类粒度太细**——同一色块被
拆到多个近似色上，导致色块被撕出噪声。
"""
import colorsys
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "artqa"))
from artqa.palette import load_palette  # noqa: E402
from artqa.config import repo_path  # noqa: E402

PAL = load_palette(repo_path("art/palette.gpl"), repo_path("art/palette.hex.txt"))
pal = [tuple(int(v) for v in c) for c in PAL.colors]

print("=== 28 色调色板 HSV ===")
print(f"{'idx':>3} {'RGB':<18} {'H':>6} {'S':>6} {'V':>6}  名称猜测")
rows = []
for i, c in enumerate(pal):
    r, g, b = [v / 255 for v in c]
    h, s, v = colorsys.rgb_to_hsv(r, g, b)
    rows.append((i, c, h * 360, s, v))
    print(f"{i:>3} {str(c):<18} {h*360:6.0f} {s:6.2f} {v:6.2f}")

print("\n=== 按色相分桶（每 30°）===")
buckets = defaultdict(list)
for i, c, h, s, v in rows:
    if s < 0.15:
        buckets["灰/无彩"].append((i, c, s, v))
    else:
        buckets[f"{int(h//30)*30:03.0f}-{int(h//30)*30+29:03.0f}°"].append((i, c, s, v))
for k in sorted(buckets, key=str):
    items = buckets[k]
    print(f"\n{k}: {len(items)} 色")
    for i, c, s, v in items:
        print(f"    {i:>2} {str(c):<18} S={s:.2f} V={v:.2f}")

print("\n=== 关键：角色发色 RGB(130,131,201) 落点 ===")
import colorsys as cs
r, g, b = 130 / 255, 131 / 255, 201 / 255
h, s, v = cs.rgb_to_hsv(r, g, b)
print(f"发色 HSV: H={h*360:.0f}° S={s:.2f} V={v:.2f}")
print("\n各板色到发色的 HSV 距离（色相按 180° 折叠，饱和度/明度各权重 1）：")


def hsv_dist(h1, s1, v1, h2, s2, v2):
    dh = abs(h1 - h2)
    dh = min(dh, 360 - dh) / 180.0      # 0~1
    ds = abs(s1 - s2)
    dv = abs(v1 - v2)
    return dh, ds, dv


cands = []
for i, c, ph, ps, pv in rows:
    dh, ds, dv = hsv_dist(h, s, v, ph, ps, pv)
    cands.append((dh, ds, dv, i, c))
cands.sort(key=lambda t: (t[0] * 2 + t[1] + t[2]))
print(f"{'idx':>3} {'RGB':<18} {'ΔH':>5} {'ΔS':>5} {'ΔV':>5}")
for dh, ds, dv, i, c in cands[:8]:
    print(f"{i:>3} {str(c):<18} {dh:5.2f} {ds:5.2f} {dv:5.2f}")
