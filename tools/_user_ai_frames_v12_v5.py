"""配色 v12 = V5（用户选定）：板色 + 远色保留原色。

规则（逐像素）：
- 若该像素到最近的调色板色距离 < 40  → 量化到该板色（风格统一）
- 若距离 >= 40（发色这类调色板里没有的颜色）→ **保留原色**，不做硬扭
这样：大色块（衣服/皮肤/描边）统一到板色；发色等调色板缺口区域保持原图质感，
不会被撕成紫/灰蓝的跳色噪点。

其余步骤沿用 v9：边缘泛洪抠图 → 预乘 alpha 缩放 → bbox 底部中心对齐(40,78)，同批统一 scale。
覆盖三张规格表 13 个动画。
"""
import sys
from collections import deque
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
pal = np.array([tuple(int(v) for v in c) for c in PAL.colors], dtype=np.float32)
BG_T = 22
EDGE_MARGIN = 6
TARGET_H = 48
FAR_THRESH = 40.0   # V5 的"远色"阈值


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


def apply_v5(rgb, keep, thresh=FAR_THRESH):
    """V5：近色量化到板色，远色保留原色。"""
    out = rgb.copy()
    flat = rgb[keep].reshape(-1, 3).astype(np.float32)
    if not len(flat):
        return out
    d = np.sqrt(((flat[:, None, :] - pal[None, :, :]) ** 2).sum(axis=2))
    near = d.min(axis=1)
    idx = d.argmin(axis=1)
    cur = out[keep].copy()
    sel = near < thresh
    cur[sel] = pal[idx[sel]].astype(np.uint8)
    # 远色（near >= thresh）保持原样
    out[keep] = cur
    return out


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


def emit(cell, scale, path, label):
    mask, bbox = cutout_mask(cell)
    if mask is None:
        print(f"  {label}: 失败")
        return
    y0, y1, x0, x1 = bbox
    rgb = cell[y0:y1 + 1, x0:x1 + 1]
    m = mask[y0:y1 + 1, x0:x1 + 1]
    bh, bw = rgb.shape[:2]
    sh = max(1, round(bh * scale))
    sw = max(1, round(bw * scale))
    small, a_s = premultiplied_resize(rgb, m, sw, sh)
    keep = a_s > 0.5
    v5 = apply_v5(small, keep)
    fr = place(v5, keep)
    if fr is None:
        print(f"  {label}: 失败")
        return
    fr.save(path)
    fa = np.array(fr)
    kk = fa[..., 3] > 0
    ncol = len(np.unique(fa[..., :3][kk].reshape(-1, 3), axis=0))
    fy, fx = np.where(kk)
    print(f"  {label}: w={fx.max()-fx.min()+1} h={fy.max()-fy.min()+1} "
          f"cx={(fx.min()+fx.max())/2:.0f} bot={fy.max()} 色数={ncol}")


def run_grid(img_path, plans, tag, total_rows):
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
        hs.sort()
        med = hs[len(hs) // 2] if len(hs) % 2 else (hs[len(hs)//2 - 1] + hs[len(hs)//2]) / 2
        scale = TARGET_H / med
        print(f"{tag}/{anim}: scale={scale:.4f}")
        for idx, cell in enumerate(cells):
            emit(cell, scale, OUT / f"ori_{anim}_{idx}.png", f"{anim}_{idx}")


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


def run_segmented(img_path, segs, tag):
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
        hs.sort()
        med = hs[len(hs) // 2] if len(hs) % 2 else (hs[len(hs)//2 - 1] + hs[len(hs)//2]) / 2
        scale = TARGET_H / med
        print(f"{tag}/{anim}: scale={scale:.4f}")
        for idx, cell in enumerate(cells):
            emit(cell, scale, OUT / f"ori_{anim}_{idx}.png", f"{anim}_{idx}")


def main():
    print(f"配色方案 V5（板色 + 远色保留原色，阈值 {FAR_THRESH}）")
    run_grid(ROOT / "docs/refs/ai/动画1.png",
             {"run": (1, 6), "jump": (2, 6), "land": (3, 6)}, "动画1", 6)
    for dst, src in ((0, 0), (1, 2), (2, 4)):
        p = OUT / f"ori_jump_{src}.png"
        if p.exists():
            Image.open(p).save(OUT / f"ori_jump_{dst}.png")
    if (OUT / "ori_run_0.png").exists():
        Image.open(OUT / "ori_run_0.png").save(OUT / "ori_run_6.png")
        Image.open(OUT / "ori_run_1.png").save(OUT / "ori_run_7.png")

    run_grid(ROOT / "docs/refs/ai/动画2.png",
             {"atk1": (0, 4), "atk2": (1, 4),
              "heavy1": (2, 4), "heavy2": (3, 4)}, "动画2", 4)
    # 先补齐 tscn 引用帧数（第 4 格是最后真实姿势），再复制到 atk3/atk4/heavy3
    for anim, need in (("atk1", 6), ("atk2", 6), ("heavy1", 8), ("heavy2", 8)):
        src = OUT / f"ori_{anim}_3.png"
        if src.exists():
            for j in range(4, need):
                Image.open(src).save(OUT / f"ori_{anim}_{j}.png")
    for dst, src in (("atk3", "atk1"), ("atk4", "atk2"), ("heavy3", "heavy1")):
        need = 6 if dst.startswith("atk") else 8
        for j in range(need):
            s = OUT / f"ori_{src}_{j}.png"
            if s.exists():
                Image.open(s).save(OUT / f"ori_{dst}_{j}.png")

    run_segmented(ROOT / "docs/refs/ai/动画3.png",
                  {"idle": (170, 760, 7),
                   "dash": (1030, 1620, 4),
                   "gain": (1810, 2400, 6)}, "动画3")
    if (OUT / "ori_idle_0.png").exists():
        Image.open(OUT / "ori_idle_0.png").save(OUT / "ori_idle_7.png")


if __name__ == "__main__":
    main()
