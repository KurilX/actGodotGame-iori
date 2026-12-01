"""动画1 奔跑行重切（修 run_5 腿被裁 + run_6/7 混入旧骨骼帧）。

两个问题：
1) run_6 / run_7 从来没被用户 AI 帧替换过，一直是旧骨骼合成帧
   （cx=24.5/19 严重左偏、w=31~42 与其他帧 46~49 不符）——因为动画1
   奔跑只有 6 格，而 player.tscn 的 run 引用 8 帧。
2) run_5（奔跑06）腿被裁：旧管线 `_user_ai_frames.py` 有 bug——
   第 89~93 行把 `cim`/`vis` 用未清理的 `rgba` 重新赋值，导致连通块
   清理作废、bbox 用未清理范围；并且底部 8% 固定裁切把脚踝/靴子
   切掉了。

v2 修法：
- 只清顶部标签区（16%），**不裁底部**（脚在格底附近）
- 最大连通块严格生效后再算 bbox
- 同批（奔跑 6 帧）统一 scale，锚点 脚底=78 / 中心=40
- run_6/run_7 用 run_0/run_1 循环衔接（tscn 引用 8 帧不变）
"""
import statistics
import sys
from collections import deque
from pathlib import Path

import numpy as np
from PIL import Image

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "art/characters/ori/frames"
TMP = ROOT / "art/characters/ori/frames_user_ai"
TMP.mkdir(exist_ok=True)

sys.path.insert(0, str(ROOT / "artqa"))
from artqa.palette import load_palette  # noqa: E402
from artqa.config import repo_path  # noqa: E402

PAL = load_palette(repo_path("art/palette.gpl"), repo_path("art/palette.hex.txt"))
pal_colors = [tuple(int(v) for v in c) for c in PAL.colors]
INK = (18, 20, 42)


def nearest(c):
    return min(pal_colors, key=lambda q: sum((q[i] - c[i]) ** 2 for i in range(3)))


def largest_component(vis):
    hh, ww = vis.shape
    seen = np.zeros_like(vis)
    best = []
    for y in range(hh):
        for x in range(ww):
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
                        if 0 <= ny < hh and 0 <= nx < ww \
                                and vis[ny, nx] and not seen[ny, nx]:
                            seen[ny, nx] = True
                            q.append((ny, nx))
                if len(pts) > len(best):
                    best = pts
    return best


def main():
    im = Image.open(ROOT / "docs/refs/ai/动画1.png").convert("RGB")
    w, h = im.size
    cw, ch = w // 6, h // 6
    ROW_RUN = 1

    bodies = []
    for col in range(6):
        cell = im.crop((col * cw, ROW_RUN * ch, (col + 1) * cw, (ROW_RUN + 1) * ch))
        a = np.array(cell)
        # 只清顶部标签区，不裁底部
        a[:int(a.shape[0] * 0.16)] = (0, 0, 0)
        vis = ~((a[..., 0] < 12) & (a[..., 1] < 12) & (a[..., 2] < 12))
        pts = largest_component(vis)
        ys = [p[0] for p in pts]
        xs = [p[1] for p in pts]
        bodies.append({
            "cell": cell,
            "y0": min(ys), "y1": max(ys),
            "x0": min(xs), "x1": max(xs),
            "pts": pts,
        })
        print(f"奔跑{col+1:02d}: 主体 y {min(ys)}-{max(ys)} "
              f"(h={max(ys)-min(ys)+1}) x {min(xs)}-{max(xs)} px={len(pts)}")

    heights = [b["y1"] - b["y0"] + 1 for b in bodies]
    med = statistics.median(heights)
    scale = 48.0 / med
    print(f"统一 scale = 48/{med} = {scale:.4f}（同批等比，零形变）")

    for idx, b in enumerate(bodies):
        body = b["cell"].crop((b["x0"], b["y0"], b["x1"] + 1, b["y1"] + 1))
        bw, bh = body.size
        sw, sh = max(1, round(bw * scale)), max(1, round(bh * scale))
        small = body.resize((sw, sh), Image.NEAREST)
        sa = np.array(small)
        # 黑底转透明 + 量化
        bg = (sa[..., 0] < 12) & (sa[..., 1] < 12) & (sa[..., 2] < 12)
        rgba = np.dstack([sa, np.where(bg, 0, 255).astype(np.uint8)])
        for yy in range(rgba.shape[0]):
            for xx in range(rgba.shape[1]):
                r, g, bb, al = rgba[yy, xx]
                if al < 128:
                    rgba[yy, xx] = (0, 0, 0, 0)
                    continue
                if r < 40 and g < 40 and bb < 40:
                    rgba[yy, xx] = (*INK, 255)
                    continue
                rgba[yy, xx] = (*nearest((int(r), int(g), int(bb))), 255)
        simg = Image.fromarray(rgba)
        sa2 = np.array(simg)
        vy, vx = np.where(sa2[..., 3] > 127)
        dx = int(round(40 - (vx.min() + vx.max()) / 2))
        dy = int(round(78 - vy.max()))
        frame = Image.new("RGBA", (80, 80), (0, 0, 0, 0))
        tmp = Image.new("RGBA", (240, 240), (0, 0, 0, 0))
        tmp.alpha_composite(simg, (80, 80))
        frame.alpha_composite(tmp.crop((80 - dx, 80 - dy, 160 - dx, 160 - dy)))
        frame.save(TMP / f"ori_run_{idx}.png")
        frame.save(OUT / f"ori_run_{idx}.png")
        fa = np.array(frame)
        fy, fx = np.where(fa[..., 3] > 127)
        print(f"  run_{idx}: w={fx.max()-fx.min()+1} h={fy.max()-fy.min()+1} "
              f"cx={(fx.min()+fx.max())/2:.1f} bottom={fy.max()}")

    # run_6 / run_7：tscn 引用 8 帧，用 run_0/run_1 接回循环（避免旧骨骼帧）
    for dst, src in ((6, 0), (7, 1)):
        img = Image.open(TMP / f"ori_run_{src}.png")
        img.save(OUT / f"ori_run_{dst}.png")
        img.save(TMP / f"ori_run_{dst}.png")
    print("run_6 <- run_0, run_7 <- run_1（循环衔接，替换旧骨骼帧）")


if __name__ == "__main__":
    main()
