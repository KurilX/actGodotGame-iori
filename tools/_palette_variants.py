"""生成多个配色方案的预览图（只出图，不写回游戏帧）。

用户要求：糊的版本回退，多出几个版本预览图，先看再定。

每个方案只改"颜色处理"这一步，抠图/缩放/对齐完全一致，便于横向比较。
方案：
  V0 原样（去量化，当前线上）
  V1 28色板 · 逐像素 RGB 最近（旧的噪声版）
  V2 28色板 · 逐像素 HSV 加权（修发色误判）
  V3 k-means 24 色 · 批内共享簇 + HSV 匹配
  V4 k-means 32 色 · 批内共享簇 + HSV 匹配
  V5 28色板 + 远色保留（距板色 >40 的像素保留原色 → 发色不会被硬扭）
  V6 28色板 + 远色按族吸附（远色归一到同族代表色，色块内部仍纯）
"""
import colorsys
import sys
from collections import Counter, deque
from pathlib import Path

import numpy as np
from PIL import Image

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = Path(__file__).resolve().parent.parent
PREVIEW = ROOT / "art/screenshots/_palette_variants"
PREVIEW.mkdir(parents=True, exist_ok=True)

sys.path.insert(0, str(ROOT / "artqa"))
from artqa.palette import load_palette  # noqa: E402
from artqa.config import repo_path  # noqa: E402

PAL = load_palette(repo_path("art/palette.gpl"), repo_path("art/palette.hex.txt"))
pal = np.array([tuple(int(v) for v in c) for c in PAL.colors], dtype=np.float32)
P_HSV = np.array([colorsys.rgb_to_hsv(*(c / 255.0)) for c in pal])
BG_T = 22
EDGE_MARGIN = 6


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


def to_hsv_arr(a):
    out = np.zeros(a.shape, np.float32)
    flat = a.reshape(-1, 3) / 255.0
    res = np.array([colorsys.rgb_to_hsv(*c) for c in flat])
    return res.reshape(a.shape)


def match_rgb(rgb, keep):
    flat = rgb[keep].reshape(-1, 3)
    d = ((flat[:, None, :] - pal[None, :, :]) ** 2).sum(axis=2)
    idx = d.argmin(axis=1)
    out = rgb.copy()
    out[keep] = pal[idx].astype(np.uint8)
    return out


def match_hsv(rgb, keep, wS=2.0, wV=1.0):
    flat = rgb[keep].reshape(-1, 3)
    hsv = np.array([colorsys.rgb_to_hsv(*[x / 255.0 for x in c]) for c in flat])
    dh = np.abs(hsv[:, None, 0] - P_HSV[None, :, 0])
    dh = np.minimum(dh, 1 - dh) * 2.0
    ds = np.abs(hsv[:, None, 1] - P_HSV[None, :, 1]) * wS
    dv = np.abs(hsv[:, None, 2] - P_HSV[None, :, 2]) * wV
    idx = (dh + ds + dv).argmin(axis=1)
    out = rgb.copy()
    out[keep] = pal[idx].astype(np.uint8)
    return out


def kmeans(X, k, iters=40, seed=0):
    rng = np.random.default_rng(seed)
    k = min(k, len(X))
    C = X[rng.choice(len(X), k, replace=False)].astype(np.float32)
    for _ in range(iters):
        d = ((X[:, None, :] - C[None, :, :]) ** 2).sum(axis=2)
        lab = d.argmin(axis=1)
        for j in range(k):
            m = lab == j
            if m.any():
                C[j] = X[m].mean(axis=0)
    return C


def kmeans_to_palette(rgb, keep, k):
    flat = rgb[keep].reshape(-1, 3).astype(np.float32)
    if len(flat) < k:
        return match_hsv(rgb, keep)
    C = kmeans(flat, k)
    # 簇 → 板色（HSV 加权）
    cn = np.array([colorsys.rgb_to_hsv(*(c / 255.0)) for c in C])
    dh = np.abs(cn[:, None, 0] - P_HSV[None, :, 0])
    dh = np.minimum(dh, 1 - dh) * 2.0
    ds = np.abs(cn[:, None, 1] - P_HSV[None, :, 1]) * 2.0
    dv = np.abs(cn[:, None, 2] - P_HSV[None, :, 2])
    cidx = (dh + ds + dv).argmin(axis=1)
    cluster_pal = pal[cidx].astype(np.uint8)
    f2 = rgb.reshape(-1, 3).astype(np.float32)
    lab = ((f2[:, None, :] - C[None, :, :]) ** 2).sum(axis=2).argmin(axis=1)
    out = rgb.copy()
    mapped = cluster_pal[lab].reshape(rgb.shape)
    out[keep] = mapped[keep]
    return out


def keep_far(rgb, keep, thresh=40.0):
    """板色够近的映射到板色；太远的保留原色（发色不会被硬扭）。"""
    flat = rgb[keep].reshape(-1, 3).astype(np.float32)
    d = np.sqrt(((flat[:, None, :] - pal[None, :, :]) ** 2).sum(axis=2))
    near = d.min(axis=1)
    idx = d.argmin(axis=1)
    out = rgb.copy()
    sel = near < thresh
    cur = out[keep]
    cur[sel] = pal[idx[sel]].astype(np.uint8)
    out[keep] = cur
    return out


def snap_family(rgb, keep, thresh=40.0):
    """远色按"族"吸附：用原图里出现最多的远色作代表，同族近色都归到它。"""
    flat = rgb[keep].reshape(-1, 3).astype(np.float32)
    d = np.sqrt(((flat[:, None, :] - pal[None, :, :]) ** 2).sum(axis=2))
    near = d.min(axis=1)
    idx = d.argmin(axis=1)
    out = rgb.copy()
    cur = out[keep].copy()

    far_mask = near >= thresh
    if far_mask.any():
        # 对远色做小 k-means，每簇取均值并量化到"最有代表性的原色"
        far_px = flat[far_mask]
        k = min(6, max(1, len(far_px) // 60))
        if k >= 2:
            C = kmeans(far_px, k)
            lab = ((far_px[:, None, :] - C[None, :, :]) ** 2).sum(axis=2).argmin(axis=1)
            for j in range(k):
                m = lab == j
                if m.sum() < 10:
                    continue
                # 该簇代表色 = 簇内出现最多的实际颜色
                rep = Counter(map(tuple, far_px[m].astype(np.uint8))).most_common(1)[0][0]
                idxs = np.where(far_mask)[0][m]
                cur[idxs] = np.array(rep, np.uint8)
    sel = ~far_mask
    cur[sel] = pal[idx[sel]].astype(np.uint8)
    out[keep] = cur
    return out


def build_base(cell, scale):
    mask, bbox = cutout_mask(cell)
    if mask is None:
        return None
    y0, y1, x0, x1 = bbox
    rgb = cell[y0:y1 + 1, x0:x1 + 1]
    m = mask[y0:y1 + 1, x0:x1 + 1]
    bh, bw = rgb.shape[:2]
    sh = max(1, round(bh * scale))
    sw = max(1, round(bw * scale))
    small, a_s = premultiplied_resize(rgb, m, sw, sh)
    keep = a_s > 0.5
    return small, keep


def place(small, keep):
    alpha = keep.astype(np.uint8) * 255
    rgba = np.dstack([small, alpha])
    vy, vx = np.where(alpha > 0)
    if not len(vy):
        return None
    dx = int(round(40 - (vx.min() + vx.max()) / 2))
    dy = int(round(78 - vy.max()))
    frame = Image.new("RGBA", (80, 80), (0, 0, 0, 0))
    tmp = Image.new("RGBA", (240, 240), (0, 0, 0, 0))
    tmp.alpha_composite(Image.fromarray(rgba), (80, 80))
    frame.alpha_composite(tmp.crop((80 - dx, 80 - dy, 160 - dx, 160 - dy)))
    return frame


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


def main():
    im = Image.open(ROOT / "docs/refs/ai/动画1.png").convert("RGB")
    W, H = im.size
    cw, ch = W // 6, H // 6
    # 用跳跃01（头顶完整、发色大面积）做样本
    cell = np.array(im.crop((0 * cw, 2 * ch, 1 * cw, 3 * ch)))
    # 与 v9 一致的 scale（跳跃 0.2021）
    scale = 0.2021
    small, keep = build_base(cell, scale)
    print(f"样本 {small.shape[1]}x{small.shape[0]}，人物像素 {keep.sum()}")

    variants = {
        "V0_原样去量化": small,
        "V1_板色RGB": match_rgb(small, keep),
        "V2_板色HSV": match_hsv(small, keep),
        "V3_kmeans24": kmeans_to_palette(small, keep, 24),
        "V4_kmeans32": kmeans_to_palette(small, keep, 32),
        "V5_板色+远色保留": keep_far(small, keep, 40.0),
        "V6_板色+远色族吸附": snap_family(small, keep, 40.0),
    }

    frames = {}
    stats = []
    for name, rgb in variants.items():
        fr = place(rgb, keep)
        frames[name] = fr
        fa = np.array(fr)
        kk = fa[..., 3] > 0
        ncol = len(np.unique(fa[..., :3][kk].reshape(-1, 3), axis=0))
        spk = speckle_ratio(fa[..., :3], kk)
        stats.append((name, ncol, spk))
        fr.save(PREVIEW / f"{name}.png")
        print(f"  {name}: 色数={ncol:4d} 麻点={spk:5.1f}%")

    # 拼接对照图：整帧 5x + 头部 10x
    names = list(frames)
    fs = 5
    hs = 10
    W1, H1 = 80 * fs, 80 * fs
    head_box = (18, 25, 62, 70)
    W2 = (head_box[2] - head_box[0]) * hs
    H2 = (head_box[3] - head_box[1]) * hs
    pad = 12
    sheet = Image.new("RGB", ((W1 + W2 + pad) * len(names) + pad,
                              max(H1, H2) + 46), (22, 20, 36))
    for i, name in enumerate(names):
        fr = frames[name]
        bg = Image.new("RGBA", (80, 80), (26, 24, 44, 255))
        bg.alpha_composite(fr)
        rgb_img = bg.convert("RGB")
        sheet.paste(rgb_img.resize((W1, H1), Image.NEAREST),
                    (pad + i * (W1 + W2 + pad), 8))
        sheet.paste(rgb_img.crop(head_box).resize((W2, H2), Image.NEAREST),
                    (pad + i * (W1 + W2 + pad) + W1, 8))
    sheet.save(PREVIEW / "_compare_sheet.png")
    print(f"\n对照图: art/screenshots/_palette_variants/_compare_sheet.png")
    print("方案列表（左→右）:")
    for i, (name, ncol, spk) in enumerate(stats):
        print(f"  {i+1}. {name}  色数={ncol} 麻点={spk:.1f}%")


if __name__ == "__main__":
    main()
