"""量化 v10：粗粒度分类（保留量化，但不再逐像素就近判定）。

用户观点：量化本身没问题（保证风格统一），问题是**判定分类范围太细**——
同一色块被拆到多个近似板色上，色块被撕出噪声。

根因补充：角色发色 HSV H=239°，而调色板紫色族在 H=260~262°、灰蓝在
H=218°——发色正好卡在两者中间（离紫 21°、离灰蓝 21°），逐像素就近判定
必然在两者间随机摇摆。

v10 做法（粗粒度 = 按"图像自己的主色"分类，而不是按"板色"分类）：
1. 边缘泛洪抠人物 + 预乘 alpha 缩放到 48px 高
2. 对人物像素做 k-means，聚成 k 个**图像主色**（k 取 10）
3. 每个主色簇 → 映射到**唯一一个**调色板色
   → 一整块头发 = 一个簇 = 一个板色，绝不会在紫/灰蓝之间摇摆
4. 保持调色板输出（风格统一），但不再产生单像素跳色
5. bbox 底部中心对齐 (40, 78)

与旧量化的区别：
- 旧：每像素独立找最近板色（发色卡边界 → 抖动翻转）
- 新：先按图像主色分簇（头发整体是一簇），再整簇映射板色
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
BG_T = 22
EDGE_MARGIN = 6
TARGET_H = 48
K = 10


def cutout_mask(cell_rgb):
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
    if len(best) < 400:
        return None, None
    mask = np.zeros((h, w), bool)
    for y, x in best:
        mask[y, x] = True
    ys = [p[0] for p in best]
    xs = [p[1] for p in best]
    return mask, (min(ys), max(ys), min(xs), max(xs))


def kmeans(X, k, iters=40, seed=0):
    rng = np.random.default_rng(seed)
    k = min(k, len(X))
    C = X[rng.choice(len(X), k, replace=False)].astype(np.float32)
    lab = np.zeros(len(X), dtype=np.int32)
    for _ in range(iters):
        d = ((X[:, None, :] - C[None, :, :]) ** 2).sum(axis=2)
        lab = d.argmin(axis=1)
        for j in range(k):
            m = lab == j
            if m.any():
                C[j] = X[m].mean(axis=0)
    return C, lab


def coarse_quantize(rgb, keep, k=K):
    """粗粒度：图像主色分簇 → 每簇一个板色。"""
    px = rgb[keep].reshape(-1, 3).astype(np.float32)
    if len(px) < k:
        return rgb
    C, _ = kmeans(px, k)
    # 每簇映射到最近板色（整簇统一，绝不会逐像素摇摆）
    cluster_pal = np.array([
        pal[((pal.astype(np.float32) - c) ** 2).sum(axis=1).argmin()] for c in C
    ], dtype=np.uint8)
    flat = rgb.reshape(-1, 3).astype(np.float32)
    d = ((flat[:, None, :] - C[None, :, :]) ** 2).sum(axis=2)
    lab = d.argmin(axis=1)
    out = cluster_pal[lab].reshape(rgb.shape)
    out[~keep] = 0
    return out


def premultiplied_resize(rgb, mask, sw, sh):
    f = rgb.astype(np.float32)
    a = mask.astype(np.float32)
    pm = f * a[..., None]
    pm_s = np.array(Image.fromarray(np.clip(pm, 0, 255).astype(np.uint8))
                    .resize((sw, sh), Image.BOX)).astype(np.float32)
    a_s = np.array(Image.fromarray((a * 255).astype(np.uint8))
                   .resize((sw, sh), Image.BOX)).astype(np.float32) / 255.0
    out = np.zeros((sh, sw, 3), np.float32)
    nz = a_s > 0.02
    out[nz] = pm_s[nz] / a_s[nz][:, None]
    return np.clip(out, 0, 255).astype(np.uint8), a_s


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


def build_frame(cell_rgb, scale, k=K):
    mask, bbox = cutout_mask(cell_rgb)
    if mask is None:
        return None, 0.0, 0
    y0, y1, x0, x1 = bbox
    rgb = cell_rgb[y0:y1 + 1, x0:x1 + 1]
    m = mask[y0:y1 + 1, x0:x1 + 1]
    bh, bw = rgb.shape[:2]
    sh = max(1, round(bh * scale))
    sw = max(1, round(bw * scale))
    small, a_s = premultiplied_resize(rgb, m, sw, sh)
    keep = a_s > 0.5
    q = coarse_quantize(small, keep, k)
    alpha = (keep.astype(np.uint8)) * 255
    rgba = np.dstack([q, alpha])
    vy, vx = np.where(alpha > 0)
    if not len(vy):
        return None, 0.0, 0
    dx = int(round(40 - (vx.min() + vx.max()) / 2))
    dy = int(round(78 - vy.max()))
    frame = Image.new("RGBA", (80, 80), (0, 0, 0, 0))
    tmp = Image.new("RGBA", (240, 240), (0, 0, 0, 0))
    tmp.alpha_composite(Image.fromarray(rgba), (80, 80))
    frame.alpha_composite(tmp.crop((80 - dx, 80 - dy, 160 - dx, 160 - dy)))
    fa = np.array(frame)
    fkeep = fa[..., 3] > 0
    ncol = len(np.unique(fa[..., :3][fkeep].reshape(-1, 3), axis=0))
    return frame, speckle_ratio(fa[..., :3], fkeep), ncol


def emit(cell_rgb, scale, path, label, k=K):
    fr, spk, ncol = build_frame(cell_rgb, scale, k)
    if fr is None:
        print(f"  {label}: 失败")
        return
    fr.save(path)
    fa = np.array(fr)
    fy, fx = np.where(fa[..., 3] > 0)
    print(f"  {label}: w={fx.max()-fx.min()+1} h={fy.max()-fy.min()+1} "
          f"cx={(fx.min()+fx.max())/2:.0f} bot={fy.max()} "
          f"色数={ncol} 麻点={spk:.1f}%")


def run_grid(img_path, plans, tag, total_rows, k=K):
    im = Image.open(img_path).convert("RGB")
    w, h = im.size
    cols = max(n for _, n in plans.values())
    cw, ch = w // cols, h // total_rows
    for anim, (row, n) in plans.items():
        cells = [np.array(im.crop((c * cw, row * ch, (c + 1) * cw,
                                   (row + 1) * ch))) for c in range(n)]
        masks = [cutout_mask(c) for c in cells]
        hs = [m[1][1] - m[1][0] + 1 for m in masks if m[0] is not None]
        if not hs:
            continue
        scale = TARGET_H / statistics.median(hs)
        print(f"{tag}/{anim}: scale={scale:.4f}")
        for idx, cell in enumerate(cells):
            emit(cell, scale, OUT / f"ori_{anim}_{idx}.png", f"{anim}_{idx}", k)


def detect_border_lines(a, y0, y1):
    band = a[y0:y1].astype(np.int32)
    gray = band.mean(axis=2)
    colmed = np.median(gray, axis=0)
    colstd = np.std(gray, axis=0)
    cols = [x for x in range(a.shape[1])
            if 33 < colmed[x] < 60 and colstd[x] < 15]
    groups = []
    for x in cols:
        if groups and x - groups[-1][-1] <= 2:
            groups[-1].append(x)
        else:
            groups.append([x])
    return [g[0] for g in groups if len(g) >= 3]


def run_segmented(img_path, segs, tag, k=K):
    im = Image.open(img_path).convert("RGB")
    a = np.array(im)
    for anim, (y0, y1, want) in segs.items():
        lines = detect_border_lines(a, y0, y1)
        spans = [(lines[i] + 8, lines[i + 1] - 4) for i in range(len(lines) - 1)]
        spans = [s for s in spans if s[1] - s[0] > 80]
        if len(spans) < want:
            cw = a.shape[1] // want
            spans = [(c * cw, (c + 1) * cw - 1) for c in range(want)]
        spans = spans[:want]
        cells = [np.array(im.crop((x0, y0, x1 + 1, y1))) for (x0, x1) in spans]
        masks = [cutout_mask(c) for c in cells]
        hs = [m[1][1] - m[1][0] + 1 for m in masks if m[0] is not None]
        if not hs:
            continue
        scale = TARGET_H / statistics.median(hs)
        print(f"{tag}/{anim}: scale={scale:.4f}")
        for idx, cell in enumerate(cells):
            emit(cell, scale, OUT / f"ori_{anim}_{idx}.png", f"{anim}_{idx}", k)


def main():
    k = K
    if "--k" in sys.argv:
        k = int(sys.argv[sys.argv.index("--k") + 1])
    print(f"粗粒度量化 k={k}")
    run_grid(ROOT / "docs/refs/ai/动画1.png",
             {"run": (1, 6), "jump": (2, 6), "land": (3, 6)}, "动画1", 6, k)
    for dst, src in ((0, 0), (1, 2), (2, 4)):
        p = OUT / f"ori_jump_{src}.png"
        if p.exists():
            Image.open(p).save(OUT / f"ori_jump_{dst}.png")
    if (OUT / "ori_run_0.png").exists():
        Image.open(OUT / "ori_run_0.png").save(OUT / "ori_run_6.png")
        Image.open(OUT / "ori_run_1.png").save(OUT / "ori_run_7.png")

    run_grid(ROOT / "docs/refs/ai/动画2.png",
             {"atk1": (0, 4), "atk2": (1, 4),
              "heavy1": (2, 4), "heavy2": (3, 4)}, "动画2", 4, k)
    for dst, src in (("atk3", "atk1"), ("atk4", "atk2"), ("heavy3", "heavy1")):
        need = 6 if dst.startswith("atk") else 8
        for j in range(need):
            s = OUT / f"ori_{src}_{j}.png"
            if s.exists():
                Image.open(s).save(OUT / f"ori_{dst}_{j}.png")
    for anim, need in (("atk1", 6), ("atk2", 6), ("heavy1", 8), ("heavy2", 8)):
        for j in range(4, need):
            p4 = OUT / f"ori_{anim}_3.png"
            if p4.exists():
                Image.open(p4).save(OUT / f"ori_{anim}_{j}.png")

    run_segmented(ROOT / "docs/refs/ai/动画3.png",
                  {"idle": (170, 760, 7),
                   "dash": (1030, 1620, 4),
                   "gain": (1810, 2400, 6)}, "动画3", k)
    if (OUT / "ori_idle_0.png").exists():
        Image.open(OUT / "ori_idle_0.png").save(OUT / "ori_idle_7.png")


if __name__ == "__main__":
    main()
