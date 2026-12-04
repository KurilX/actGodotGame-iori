"""动画3 idle 统一缩放重建（修复形变/缩放不一致）。

用户反馈：_userai3_idle.png 条带最后一帧明显形变，缩放完全不一致。

根因：旧管线每格独立 bbox 缩放到 48px 高 → AI 原图里人物画的相对
大小差异被抹平 + 每格缩放比不同 → 宽度 22~31px 波动 = 形变感。

修复：7 格人物高度 [362,545,332,353,355,345,364]（格1 是连通块误连
杂线），取中位数 353 为统一缩放基准 scale=48/353，只裁主体 bbox、
统一缩放、主体中心对齐 (40, 78)。帧间相对大小严格保留 = 零形变。
"""
import statistics
import sys
from collections import deque
from pathlib import Path

import numpy as np
from PIL import Image

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "art/characters/ori/frames_user_ai3"

sys.path.insert(0, str(ROOT / "artqa"))
from artqa.palette import load_palette  # noqa: E402
from artqa.config import repo_path  # noqa: E402

PAL = load_palette(repo_path("art/palette.gpl"), repo_path("art/palette.hex.txt"))
pal_colors = [tuple(int(v) for v in c) for c in PAL.colors]
INK = (18, 20, 42)


def nearest(c):
    return min(pal_colors, key=lambda q: sum((q[i] - c[i]) ** 2 for i in range(3)))


def person_bbox(cell):
    a = np.array(cell.convert("RGB"))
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
    return min(ys), max(ys), min(xs), max(xs)


def main():
    im = Image.open(ROOT / "docs/refs/ai/动画3.png")
    w, _ = im.size
    idle_w = w // 7
    seg = (170, 760)
    cells = [im.crop((gi * idle_w, seg[0], (gi + 1) * idle_w, seg[1])) for gi in range(7)]
    boxes = [person_bbox(c) for c in cells]
    hs = [b[1] - b[0] + 1 for b in boxes]
    med = statistics.median(hs)
    scale = 48.0 / med
    print("cell heights:", hs, "median:", med, "uniform scale:", round(scale, 4))

    for gi, (y0, y1, x0, x1) in enumerate(boxes):
        body = cells[gi].crop((x0, y0, x1 + 1, y1 + 1))
        bw, bh = body.size
        sw, sh = round(bw * scale), round(bh * scale)
        small = body.resize((sw, sh), Image.NEAREST)
        sa = np.array(small.convert("RGB"))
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
        simg = Image.fromarray(rgba)
        sa2 = np.array(simg)
        vy, vx = np.where(sa2[..., 3] > 127)
        dx = int(round(40 - (vx.min() + vx.max()) / 2))
        dy = int(round(78 - vy.max()))
        frame = Image.new("RGBA", (80, 80), (0, 0, 0, 0))
        tmp = Image.new("RGBA", (240, 240), (0, 0, 0, 0))
        tmp.alpha_composite(simg, (80, 80))
        frame.alpha_composite(tmp.crop((80 - dx, 80 - dy, 160 - dx, 160 - dy)))
        frame.save(OUT / f"ori_idle_{gi}.png")
        a3 = np.array(frame)
        v3 = a3[..., 3] > 127
        y3, x3 = np.where(v3)
        print(f"idle_{gi}: w={x3.max()-x3.min()+1} h={y3.max()-y3.min()+1} "
              f"cx={(x3.min()+x3.max())/2:.1f} bottom={y3.max()}")


if __name__ == "__main__":
    main()
