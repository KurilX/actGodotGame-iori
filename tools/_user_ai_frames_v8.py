"""抠图 v8：k-means 色簇归一化（根治"麻点"）。

诊断结论（已定量验证，多轮对比）：
源图是 AI 直出的**高分辨率抗锯齿像素画**（人物 416x277，17589 种颜色，
相邻像素色差中位 1，边缘台阶间距中位 1px，即没有可对齐的"逻辑像素网格"）。

缩小到 48px 时任一方式都会失真：
- NEAREST：随机采样 → 边缘锯齿乱、细节丢失
- BOX：面积平均 → 产生大量中间色，量化到 28 色板时相邻像素落到
  **相距很远的板色**（灰 123,134,153 ↔ 紫 122,95,168 ↔ 深蓝 42,58,99）
  → 头发上满是灰蓝紫麻点，且每帧麻点位置不同 = "自带漂移的噪点"

正确做法：**先按感知色聚类，再把每个簇映射到唯一板色**
1. 描边泛洪抠人物（不裁头顶/脚底）
2. BOX 降采样到目标尺寸
3. 对人物像素做 k-means(k=8) 色聚类
4. 每个簇整体映射到最近的调色板色（同一簇内颜色完全一致 → 无麻点）
5. 孤立点清理一轮；bbox 底部中心对齐 (40,78)
"""
import statistics
import sys
from collections import Counter, deque
from pathlib import Path

import numpy as np
from PIL import Image

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "art/characters/ori/frames"

sys.path.insert(0, str(ROOT / "artqa"))
from artqa.palette import load_palette  # noqa: E402
from artqa.config import repo_path  # noqa: E402

PAL = load_palette(repo_path("art/palette.gpl"), repo_path("art/palette.hex.txt"))
pal = np.array([tuple(int(v) for v in c) for c in PAL.colors], dtype=np.uint8)
INK = (18, 20, 42)
BG_T = 22
EDGE_MARGIN = 6
TARGET_H = 48
K = 8


def cutout_by_outline(cell_rgb):
    h, w = cell_rgb.shape[:2]
    is_bg = (cell_rgb[..., 0] < BG_T) & (cell_rgb[..., 1] < BG_T) \
        & (cell_rgb[..., 2] < BG_T)
    bg = np.zeros((h, w), bool)
    q = deque()
    m = EDGE_MARGIN
    for x in range(m, w - m):
        for y in (m, h - 1 - m):
            if is_bg[y, x] and not bg[y, x]:
                bg[y, x] = True
                q.append((y, x))
    for y in range(m, h - m):
        for x in (m, w - 1 - m):
            if is_bg[y, x] and not bg[y, x]:
                bg[y, x] = True
                q.append((y, x))
    while q:
        cy, cx = q.popleft()
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            ny, nx = cy + dy, cx + dx
            if 0 <= ny < h and 0 <= nx < w and not bg[ny, nx] and is_bg[ny, nx]:
                bg[ny, nx] = True
                q.append((ny, nx))
    fg = ~bg
    seen = np.zeros_like(fg)
    best = []
    for y in range(h):
        for x in range(w):
            if fg[y, x] and not seen[y, x]:
                pts = []
                dq = deque([(y, x)])
                seen[y, x] = True
                while dq:
                    cy, cx = dq.popleft()
                    pts.append((cy, cx))
                    for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1),
                                   (1, 1), (-1, -1), (1, -1), (-1, 1)):
                        ny, nx = cy + dy, cx + dx
                        if 0 <= ny < h and 0 <= nx < w \
                                and fg[ny, nx] and not seen[ny, nx]:
                            seen[ny, nx] = True
                            dq.append((ny, nx))
                if len(pts) > len(best):
                    best = pts
    if len(best) < 500:
        return None, None
    mask = np.zeros((h, w), bool)
    for y, x in best:
        mask[y, x] = True
    ys = [p[0] for p in best]
    xs = [p[1] for p in best]
    return mask, (min(ys), max(ys), min(xs), max(xs))


def kmeans(X, k, iters=40, seed=0):
    rng = np.random.default_rng(seed)
    C = X[rng.choice(len(X), k, replace=False)].astype(np.float32)
    for _ in range(iters):
        d = ((X[:, None, :] - C[None, :, :]) ** 2).sum(axis=2)
        lab = d.argmin(axis=1)
        for j in range(k):
            m = lab == j
            if m.any():
                C[j] = X[m].mean(axis=0)
    return C


def cluster_posterize(rgb_u8, keep, k=K):
    """k-means 聚类后每簇映射到唯一板色。"""
    px = rgb_u8[keep].reshape(-1, 3).astype(np.float32)
    if len(px) < k:
        return rgb_u8
    C = kmeans(px, k)
    flat = rgb_u8.reshape(-1, 3).astype(np.float32)
    d = ((flat[:, None, :] - C[None, :, :]) ** 2).sum(axis=2)
    lab = d.argmin(axis=1).reshape(rgb_u8.shape[:2])
    # 每簇 -> 最近板色
    cluster_pal = np.array([
        pal[((pal.astype(np.float32) - c) ** 2).sum(axis=1).argmin()] for c in C
    ], dtype=np.uint8)
    out = cluster_pal[lab]
    out[~keep] = 0
    return out


def remove_isolated(q, keep, rounds=1):
    h, w = q.shape[:2]
    out = q.copy()
    for _ in range(rounds):
        src = out.copy()
        for y in range(h):
            for x in range(w):
                if not keep[y, x]:
                    continue
                c = tuple(src[y, x])
                nb = []
                for dy in (-1, 0, 1):
                    for dx in (-1, 0, 1):
                        if dy == 0 and dx == 0:
                            continue
                        ny, nx = y + dy, x + dx
                        if 0 <= ny < h and 0 <= nx < w and keep[ny, nx]:
                            nb.append(tuple(src[ny, nx]))
                if nb and all(n != c for n in nb):
                    out[y, x] = np.array(Counter(nb).most_common(1)[0][0],
                                         dtype=np.uint8)
    return out


def speckle_ratio(q, keep):
    h, w = keep.shape
    cnt = tot = 0
    for y in range(1, h - 1):
        for x in range(1, w - 1):
            if not keep[y, x]:
                continue
            tot += 1
            c = tuple(q[y, x])
            nb = [tuple(q[y + dy, x + dx]) for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1))
                  if keep[y + dy, x + dx]]
            if nb and all(n != c for n in nb):
                cnt += 1
    return 100.0 * cnt / max(1, tot)


def build_frame(cell_rgb, scale):
    mask, bbox = cutout_by_outline(cell_rgb)
    if mask is None:
        return None, 0.0
    y0, y1, x0, x1 = bbox
    sub = cell_rgb[y0:y1 + 1, x0:x1 + 1]
    keep = mask[y0:y1 + 1, x0:x1 + 1]
    work = sub.copy()
    work[~keep] = (0, 0, 0)
    bh, bw = work.shape[:2]
    sh = max(1, round(bh * scale))
    sw = max(1, round(bw * scale))
    # ① BOX 降采样（保留整体形与明暗，代价是产生中间色）
    small = np.array(Image.fromarray(work).resize((sw, sh), Image.BOX))
    smask = np.array(Image.fromarray((keep * 255).astype(np.uint8))
                     .resize((sw, sh), Image.BOX)) > 127
    # ② k-means 色簇归一化：同一簇 → 同一板色，彻底消除麻点
    q = cluster_posterize(small, smask, k=K)
    # ③ 孤立点清理
    q = remove_isolated(q, smask, rounds=1)
    rgba = np.dstack([q, np.where(smask, 255, 0).astype(np.uint8)])
    dark = (rgba[..., 0] < 40) & (rgba[..., 1] < 40) & (rgba[..., 2] < 40) \
        & (rgba[..., 3] > 0)
    rgba[dark] = (*INK, 255)
    vy, vx = np.where(rgba[..., 3] > 127)
    if not len(vy):
        return None, 0.0
    dx = int(round(40 - (vx.min() + vx.max()) / 2))
    dy = int(round(78 - vy.max()))
    frame = Image.new("RGBA", (80, 80), (0, 0, 0, 0))
    tmp = Image.new("RGBA", (240, 240), (0, 0, 0, 0))
    tmp.alpha_composite(Image.fromarray(rgba), (80, 80))
    frame.alpha_composite(tmp.crop((80 - dx, 80 - dy, 160 - dx, 160 - dy)))
    fa = np.array(frame)
    return frame, speckle_ratio(fa[..., :3], fa[..., 3] > 127)


def run_batch(img_path, plans, tag, total_rows):
    im = Image.open(img_path).convert("RGB")
    w, h = im.size
    cols = max(n for _, n in plans.values())
    cw, ch = w // cols, h // total_rows
    for anim, (row, n) in plans.items():
        cells = [np.array(im.crop((c * cw, row * ch, (c + 1) * cw,
                                   (row + 1) * ch))) for c in range(n)]
        masks = [cutout_by_outline(c) for c in cells]
        hs = [m[1][1] - m[1][0] + 1 for m in masks if m[0] is not None]
        if not hs:
            continue
        scale = TARGET_H / statistics.median(hs)
        for idx, cell in enumerate(cells):
            fr, spk = build_frame(cell, scale)
            if fr is None:
                print(f"  {anim}_{idx}: 失败")
                continue
            fr.save(OUT / f"ori_{anim}_{idx}.png")
            fa = np.array(fr)
            fy, fx = np.where(fa[..., 3] > 127)
            print(f"  {anim}_{idx}: w={fx.max()-fx.min()+1} h={fy.max()-fy.min()+1} "
                  f"cx={(fx.min()+fx.max())/2:.0f} bot={fy.max()} 麻点={spk:.1f}%")
        print(f"{tag}/{anim}: scale={scale:.4f}")


def main():
    run_batch(ROOT / "docs/refs/ai/动画1.png",
              {"run": (1, 6), "jump": (2, 6), "land": (3, 6)}, "动画1", 6)
    for dst, src in ((0, 0), (1, 2), (2, 4)):
        p = OUT / f"ori_jump_{src}.png"
        if p.exists():
            Image.open(p).save(OUT / f"ori_jump_{dst}.png")
    if (OUT / "ori_run_0.png").exists():
        Image.open(OUT / "ori_run_0.png").save(OUT / "ori_run_6.png")
        Image.open(OUT / "ori_run_1.png").save(OUT / "ori_run_7.png")

    run_batch(ROOT / "docs/refs/ai/动画2.png",
              {"atk1": (0, 4), "atk2": (1, 4),
               "heavy1": (2, 4), "heavy2": (3, 4)}, "动画2", 4)
    for dst, src in (("atk3", "atk1"), ("atk4", "atk2"), ("heavy3", "heavy1")):
        for k in range(6 if dst.startswith("atk") else 8):
            s = OUT / f"ori_{src}_{k}.png"
            if s.exists():
                Image.open(s).save(OUT / f"ori_{dst}_{k}.png")
    for anim, need in (("atk1", 6), ("atk2", 6), ("heavy1", 8), ("heavy2", 8)):
        files = sorted(OUT.glob(f"ori_{anim}_*.png"))
        for k in range(len(files), need):
            Image.open(files[-1]).save(OUT / f"ori_{anim}_{k}.png")


if __name__ == "__main__":
    main()
