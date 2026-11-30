"""动画3 抠图重做（v2）：真实格边界检测 + 干净抠图。

用户判定旧切帧存在严重问题：腿被裁掉、idle_1 影子重合、缩放不一致。
根因：均匀 237px 网格与真实格边界（约 208-226px 宽，且起点在 x=54）
不符，切进相邻格内容（影子）并裁掉本格边缘（腿）。

v2 流程：
1. 用内容空隙检测每段的真实格子边界（idle/dash/gain 各自检测）
2. 每格内清标签区（顶部 14%）+ 最大连通块=人物（8邻域）
3. 全段统一缩放：以各格人物高度中位数为基准（保留 AI 原始相对大小，
   不逐格独立缩放 → 无形变）
4. 人物 bbox 底部中心对齐 (40, 78) 贴 80x80 帧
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
OUT.mkdir(exist_ok=True)

sys.path.insert(0, str(ROOT / "artqa"))
from artqa.palette import load_palette  # noqa: E402
from artqa.config import repo_path  # noqa: E402

PAL = load_palette(repo_path("art/palette.gpl"), repo_path("art/palette.hex.txt"))
pal_colors = [tuple(int(v) for v in c) for c in PAL.colors]
INK = (18, 20, 42)


def nearest(c):
    return min(pal_colors, key=lambda q: sum((q[i] - c[i]) ** 2 for i in range(3)))


def detect_cells(band, min_gap=3):
    """band: bool[y, x] 内容 mask；返回 [(x0, x1)] 真实格子边界。

    用「空隙宽度 ≥ 阈值」分隔：格子间的黑色分隔带较宽（≥4px），
    格内人物肢体间的小空隙（1-2px）不拆分。
    """
    colhas = band.any(axis=0)
    cells = []
    x = 0
    n = len(colhas)
    while x < n:
        if colhas[x]:
            x0 = x
            while x < n and colhas[x]:
                x += 1
            cells.append((x0, x - 1))
        else:
            x += 1
    # 合并间隔 < min_gap 的相邻块（格内小空隙）
    merged = []
    for c in cells:
        if merged and c[0] - merged[-1][1] < min_gap:
            merged[-1] = (merged[-1][0], c[1])
        else:
            merged.append(list(c) if isinstance(c, tuple) else c)
            if not isinstance(merged[-1], tuple):
                merged[-1] = tuple(merged[-1])
    merged = [tuple(m) for m in merged]
    # 丢弃太窄的块（标签残影/边线，宽度 < 60px）
    merged = [c for c in merged if c[1] - c[0] >= 60]
    # 二次切分：仍粘连的巨块（多格粘成一条）按已知格数用「人像列密度谷」切开。
    # 简化：调用方知道期望格数，这里按期望数量在最大空隙处迭代切分。
    return merged


def split_into(band, cells, want):
    """把合并后的 cells 按空隙宽度优先切到 want 格。"""
    while len(cells) > want:
        # 找相邻块之间最宽的空隙
        best_i, best_gap = -1, -1
        for i in range(len(cells) - 1):
            gap = cells[i + 1][0] - cells[i][1]
            if gap > best_gap:
                best_gap, best_i = gap, i
        if best_i < 0:
            break
        mid = (cells[best_i][1] + cells[best_i + 1][0]) // 2
        cells = cells[:best_i] + [(cells[best_i][0], mid - 1),
                                  (mid + 1, cells[best_i + 1][1])] + cells[best_i + 2:]
    while len(cells) < want and len(cells) > 0:
        # 少于期望：把最宽的块对半切
        i = max(range(len(cells)), key=lambda k: cells[k][1] - cells[k][0])
        x0, x1 = cells[i]
        if x1 - x0 < 100:
            break
        mid = (x0 + x1) // 2
        cells = cells[:i] + [(x0, mid), (mid + 1, x1)] + cells[i + 1:]
    return cells[:want] if len(cells) >= want else cells


def largest_component(vis):
    h_c, w_c = vis.shape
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
    return best


def main():
    im = Image.open(ROOT / "docs/refs/ai/动画3.png").convert("RGB")
    a = np.array(im)
    segs = {
        "idle": (170, 760, 7),
        "dash": (1030, 1620, 4),
        "gain": (1810, 2400, 6),
    }
    fixed = {
        'idle': [(54, 279), (286, 496), (502, 713), (720, 932),
                 (937, 1148), (1154, 1361), (1370, 1581)],
    }
    for anim, (y0, y1, want_n) in segs.items():
        if anim in fixed:
            cells = fixed[anim]
        else:
            cells = split_into(band, detect_cells(band), want_n)
        band = ~((a[y0:y1, :, 0] < 12) & (a[y0:y1, :, 1] < 12) & (a[y0:y1, :, 2] < 12))
        # 排除顶部标签区（前 14%）
        tag_h = int((y1 - y0) * 0.14)
        band[:tag_h, :] = False
        print(f"{anim}: 检测到 {len(cells)} 格: {cells}")

        # 主体 bbox
        boxes = []
        for (cx0, cx1) in cells:
            sub = band[:, cx0:cx1 + 1]
            pts = largest_component(sub)
            if len(pts) < 300:
                boxes.append(None)
                continue
            ys = [p[0] for p in pts]
            xs = [p[1] + cx0 for p in pts]
            boxes.append((min(ys), max(ys), min(xs), max(xs)))
        heights = [b[1] - b[0] + 1 for b in boxes if b]
        med = statistics.median(heights)
        scale = 48.0 / med
        print(f"  人物高度: {heights}, 中位 {med}, 统一 scale {scale:.4f}")

        for gi, box in enumerate(boxes):
            if box is None:
                print(f"  {anim}_{gi}: 无有效主体，跳过")
                continue
            by0, by1, bx0, bx1 = box
            body = im.crop((bx0, y0 + by0, bx1 + 1, y0 + by1 + 1))
            bw, bh = body.size
            sw, sh = max(1, round(bw * scale)), max(1, round(bh * scale))
            small = body.resize((sw, sh), Image.NEAREST)
            sa = np.array(small)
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
            frame.save(OUT / f"ori_{anim}_{gi}.png")
            fa = np.array(frame)
            fvy, fvx = np.where(fa[..., 3] > 127)
            print(f"  {anim}_{gi}: w={fvx.max()-fvx.min()+1} h={fvy.max()-fvy.min()+1} "
                  f"cx={(fvx.min()+fvx.max())/2:.1f} bottom={fvy.max()}")


if __name__ == "__main__":
    main()
