"""动画3.png（1664x2496，3 段布局：idle 7格 / dash 4格 / gain 6格）切帧接入。

布局（按标签区分段，黑底，每段内格子等宽）：
  idle 待机：7 格（呼吸循环）
  dash 闪避：4 格（低身滑步）
  gain 拾取：6 格（弯腰拿起→举起）

输出：art/characters/ori/frames_user_ai3/
映射（游戏侧帧号需求）：
  idle 0-5   ← idle 01-06（07 帧取前 6；游戏 idle 6 帧）
  dash 0-2   ← dash 01-03（游戏 dash 3 帧）
  gain 0-5   ← gain 01-06（游戏 gain 6 帧）
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "art/characters/ori/frames_user_ai3"
OUT.mkdir(exist_ok=True)

sys.path.insert(0, str(ROOT / "artqa"))
from artqa.palette import load_palette  # noqa: E402
from artqa.config import repo_path  # noqa: E402

PAL = load_palette(repo_path("art/palette.gpl"), repo_path("art/palette.hex.txt"))
pal_colors = [tuple(int(v) for v in c) for c in PAL.colors]
INK = (18, 20, 42)


def nearest(c):
    return min(pal_colors, key=lambda q: sum((q[i] - c[i]) ** 2 for i in range(3)))


def cell_to_frame(cell):
    """黑底 → 透明，主体裁切，缩 48px，量化，贴 80x80 帧。"""
    a = np.array(cell.convert("RGB"))
    bg = (a[..., 0] < 40) & (a[..., 1] < 40) & (a[..., 2] < 50)
    rgba = np.dstack([a, np.where(bg, 0, 255).astype(np.uint8)])
    cim = Image.fromarray(rgba)
    vis = rgba[..., 3] > 127
    if not vis.any():
        return None
    # 最大连通块保留（角色），清碎片
    from collections import deque
    h, w = vis.shape
    seen = np.zeros_like(vis)
    best = []
    for y in range(h):
        for x in range(w):
            if vis[y, x] and not seen[y, x]:
                q = deque([(y, x)])
                seen[y, x] = True
                pts = []
                while q:
                    cy, cx = q.popleft()
                    pts.append((cy, cx))
                    for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1),
                                   (1, 1), (-1, -1), (1, -1), (-1, 1)):
                        ny, nx = cy + dy, cx + dx
                        if 0 <= ny < h and 0 <= nx < w and vis[ny, nx] \
                                and not seen[ny, nx]:
                            seen[ny, nx] = True
                            q.append((ny, nx))
                if len(pts) > len(best):
                    best = pts
    aa = np.array(cim)
    keep = np.zeros_like(vis)
    for y, x in best:
        keep[y, x] = True
    aa[~keep] = (0, 0, 0, 0)
    cim = Image.fromarray(aa)
    vis = aa[..., 3] > 127
    ys, xs = np.where(vis)
    crop = cim.crop((xs.min(), ys.min(), xs.max() + 1, ys.max() + 1))
    h48 = 48
    w48 = max(1, round(crop.width * h48 / crop.height))
    small = crop.resize((w48, h48), Image.NEAREST)
    sa = np.array(small).copy()
    for yy in range(sa.shape[0]):
        for xx in range(sa.shape[1]):
            r, g, b, al = sa[yy, xx]
            if al < 128:
                sa[yy, xx] = (0, 0, 0, 0)
                continue
            if r < 40 and g < 40 and b < 40:
                sa[yy, xx] = (*INK, 255)
                continue
            sa[yy, xx] = (*nearest((int(r), int(g), int(b))), 255)
    fr = Image.fromarray(sa)
    frame = Image.new("RGBA", (80, 80), (0, 0, 0, 0))
    frame.alpha_composite(fr, ((80 - fr.width) // 2, 78 - fr.height + 1))
    return frame


def main():
    im = Image.open(ROOT / "docs/refs/ai/动画3.png")
    w, h = im.size  # 1664x2496
    # 三段布局：估计 idle 段 y≈0-780，dash 段 y≈880-1680，gain 段 y≈1780-2496
    # 标题行高约 150px；格子区从标题下开始
    # idle: 7 格
    idle_w = w // 7
    # dash: 4 格
    dash_w = w // 4
    # gain: 6 格
    gain_w = w // 6

    # 按视觉分段切（段边界找横向暗带，简化：按固定比例）
    seg_idle = (170, 760)   # y 范围
    seg_dash = (1030, 1620)
    seg_gain = (1810, 2400)

    plans = []
    for i in range(7):
        plans.append(("idle", i, (i * idle_w, seg_idle[0],
                                  (i + 1) * idle_w, seg_idle[1])))
    for i in range(4):
        plans.append(("dash", i, (i * dash_w, seg_dash[0],
                                  (i + 1) * dash_w, seg_dash[1])))
    for i in range(6):
        plans.append(("gain", i, (i * gain_w, seg_gain[0],
                                  (i + 1) * gain_w, seg_gain[1])))

    count = 0
    for anim, idx, box in plans:
        cell = im.crop(box)
        fr = cell_to_frame(cell)
        if fr is None:
            print(f"  {anim}_{idx}: empty")
            continue
        fr.save(OUT / f"ori_{anim}_{idx}.png")
        count += 1
    print(f"total: {count} frames → {OUT}")


if __name__ == "__main__":
    main()
