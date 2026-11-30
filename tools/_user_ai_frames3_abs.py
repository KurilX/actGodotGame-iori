"""动画3 idle/dash/gain 绝对定位重切（修复帧间漂移）。

根因：切帧管线对每帧独立 bbox 裁切+居中，帧间人物位置逐帧漂移
（idle 帧宽 22~31px 波动，用户看到"从左到右偏移"）。

修复：同一段动画内所有格子用**统一缩放比例**整格缩放（保持格内
相对位置），脚底对齐 78、x 按源格人物中心比例放置——帧间零漂移。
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


def reprocess_abs(anim: str, cells, seg_y):
    """cells: list of PIL Image 整格；seg_y: (y0, y1) 段范围

    格子内有浅色边框线，黑底判定不能算 bbox——用最大连通块（人物）
    bbox，统一缩放后按格内相对位置放置（绝对定位，帧间零漂移）。
    """
    from collections import deque

    def person_bbox(c):
        a = np.array(c.convert("RGB"))
        h_c, w_c = a.shape[:2]
        vis = ~((a[..., 0] < 12) & (a[..., 1] < 12) & (a[..., 2] < 12))
        seen = np.zeros_like(vis)
        best = []
        for y in range(h_c):
            for x in range(w_c):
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
                            if 0 <= ny < h_c and 0 <= nx < w_c \
                                    and vis[ny, nx] and not seen[ny, nx]:
                                seen[ny, nx] = True
                                q.append((ny, nx))
                    if len(pts) > len(best):
                        best = pts
        ys = [p[0] for p in best]
        xs = [p[1] for p in best]
        return min(ys), max(ys), min(xs), max(xs), len(best)

    bboxes = [person_bbox(c) for c in cells]  # (y0,y1,x0,x1,size)
    max_h = max(b[1] - b[0] + 1 for b in bboxes)
    scale = 48.0 / max_h

    frames = []
    for c, bb in zip(cells, bboxes):
        y0, y1, x0, x1 = bb[:4]
        w, h = c.size
        sw, sh = round(w * scale), round(h * scale)
        small = c.resize((sw, sh), Image.NEAREST)
        sa = np.array(small.convert("RGB"))
        # 黑底转透明（纯黑 <12）+ 量化
        bg = (sa[..., 0] < 12) & (sa[..., 1] < 12) & (sa[..., 2] < 12)
        rgba = np.dstack([sa, np.where(bg, 0, 255).astype(np.uint8)])
        for yy in range(rgba.shape[0]):
            for xx in range(rgba.shape[1]):
                r, g, b, al = rgba[yy, xx]
                if al < 128:
                    rgba[yy, xx] = (0, 0, 0, 0)
                    continue
                if r < 40 and g < 40 and b < 40:
                    rgba[yy, xx] = (*INK, 255)
                    continue
                rgba[yy, xx] = (*nearest((int(r), int(g), int(b))), 255)
        sa_img = Image.fromarray(rgba)
        sa = np.array(sa_img)
        vis = sa[..., 3] > 127
        if not vis.any():
            continue
        vy, vx = np.where(vis)
        cur_y1 = vy.max()
        cur_cx = (vx.min() + vx.max()) / 2
        # 目标：脚底=78；x 按源格人物中心比例（保持格内相对位置）
        src_cx_ratio = (x0 + x1) / 2 / c.size[0]
        dst_cx = src_cx_ratio * 80
        dx = int(round(dst_cx - cur_cx))
        dy = 78 - cur_y1
        frame = Image.new("RGBA", (80, 80), (0, 0, 0, 0))
        tmp = Image.new("RGBA", (sw + 160, sh + 160), (0, 0, 0, 0))
        tmp.alpha_composite(sa_img, (80, 80))
        frame.alpha_composite(tmp.crop((80 + dx, 80 + dy, 80 + dx + 80, 80 + dy + 80)))
        frames.append(frame)
    return frames


def main():
    im = Image.open(ROOT / "docs/refs/ai/动画3.png")
    w, h = im.size
    idle_w = w // 7
    dash_w = w // 4
    gain_w = w // 6

    seg_idle = (170, 760)
    seg_dash = (1030, 1620)
    seg_gain = (1810, 2400)

    plans = {
        "idle": [(im.crop((i * idle_w, seg_idle[0], (i + 1) * idle_w, seg_idle[1]))
                  for i in range(7))],
        "dash": [(im.crop((i * dash_w, seg_dash[0], (i + 1) * dash_w, seg_dash[1]))
                  for i in range(4))],
        "gain": [(im.crop((i * gain_w, seg_gain[0], (i + 1) * gain_w, seg_gain[1]))
                  for i in range(6))],
    }
    counts = {}
    for anim, (gen,) in plans.items():
        cells = list(gen)
        frames = reprocess_abs(anim, cells, None)
        for i, fr in enumerate(frames):
            fr.save(OUT / f"ori_{anim}_{i}.png")
        counts[anim] = len(frames)
    print("counts:", counts)


if __name__ == "__main__":
    main()
