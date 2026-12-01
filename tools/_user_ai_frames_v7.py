"""抠图 v7：源分辨率量化 + 块众数降采样（彻底消除缩小时混色的麻点）。

噪点根因（已定量证实）：
- AI 原图是**平滑抗锯齿**的（人物区 17589 种颜色，相邻色差中位仅 1）
- 把 416px 宽的人物直接缩到 48px 高时，一个目标像素要平均约 30 个源像素，
  不同颜色被平均成**中间色**（例如灰 123,134,153 与紫 122,95,168 之间
  混出 121,110,160）
- 再量化到 28 色板时，这些中间色被就近映射到**相距很远的色板色**
  → 相邻像素在灰/紫之间反复跳 → 视觉上就是"自带漂移的麻点"

修法（关键顺序：先量化后缩小，且缩小只取样不混色）：
1. 描边泛洪抠人物（不裁头顶/脚底）
2. **在源分辨率**量化到调色板（此时大色块内是同一个板色，本来就平整）
3. 源分辨率 3×3 众数滤波 2 遍（抹掉细节噪点，保留大形）
4. **块众数降采样**：目标像素取对应源块内出现次数最多的板色
   —— 全程只有板色，绝不产生中间色
5. bbox 底部中心对齐 (40, 78)，同批统一 scale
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


def quantize(a):
    flat = a[..., :3].reshape(-1, 3).astype(np.int32)
    d = ((flat[:, None, :] - pal[None, :, :].astype(np.int32)) ** 2).sum(axis=2)
    return pal[d.argmin(axis=1)].reshape(a.shape[:2] + (3,))


def mode_filter(q, keep, passes=2):
    h, w = q.shape[:2]
    out = q.copy()
    for _ in range(passes):
        src = out.copy()
        for y in range(h):
            for x in range(w):
                if not keep[y, x]:
                    continue
                nb = []
                for dy in (-1, 0, 1):
                    for dx in (-1, 0, 1):
                        ny, nx = y + dy, x + dx
                        if 0 <= ny < h and 0 <= nx < w and keep[ny, nx]:
                            nb.append(tuple(src[ny, nx]))
                if nb:
                    out[y, x] = np.array(Counter(nb).most_common(1)[0][0],
                                         dtype=np.uint8)
    return out


def remove_isolated(q, keep, rounds=1):
    """清除真孤立点：4 邻域颜色全都不同的像素改用邻域众数色。"""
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
                for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    ny, nx = y + dy, x + dx
                    if 0 <= ny < h and 0 <= nx < w and keep[ny, nx]:
                        nb.append(tuple(src[ny, nx]))
                if nb and all(n != c for n in nb):
                    out[y, x] = np.array(Counter(nb).most_common(1)[0][0],
                                         dtype=np.uint8)
    return out


def block_mode_downscale(q, keep, sw, sh):
    """每个目标像素取对应源块内的**众数**板色（只取样，不混色）。"""
    bh, bw = q.shape[:2]
    out = np.zeros((sh, sw, 3), np.uint8)
    out_keep = np.zeros((sh, sw), bool)
    for oy in range(sh):
        sy0 = int(oy * bh / sh)
        sy1 = max(sy0 + 1, int((oy + 1) * bh / sh))
        for ox in range(sw):
            sx0 = int(ox * bw / sw)
            sx1 = max(sx0 + 1, int((ox + 1) * bw / sw))
            blk = q[sy0:sy1, sx0:sx1]
            kblk = keep[sy0:sy1, sx0:sx1]
            if kblk.size == 0 or kblk.sum() * 2 < kblk.size:
                continue
            cols = [tuple(p) for p in blk[kblk]]
            out[oy, ox] = np.array(Counter(cols).most_common(1)[0][0], np.uint8)
            out_keep[oy, ox] = True
    return out, out_keep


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


def lum_denoise(q, keep, radius=2, thresh=50, rounds=2):
    """亮度离群点消除。

    与邻域亮度中位数相差 > thresh 的像素替换为邻域众数色。
    只杀"明显不该在那儿"的亮点/暗点（抗锯齿混色后被量化到远处板色），
    保留低对比度的真实细节（发丝/裙褶）——不像纯众数滤波那样把脸糊掉。
    """
    h, w = q.shape[:2]
    out = q.copy()
    lum = q[..., :3].astype(np.int32).mean(axis=2)
    for _ in range(rounds):
        src = out.copy()
        srclum = lum.copy()
        for y in range(h):
            for x in range(w):
                if not keep[y, x]:
                    continue
                vals = []
                cols = []
                for dy in range(-radius, radius + 1):
                    for dx in range(-radius, radius + 1):
                        ny, nx = y + dy, x + dx
                        if 0 <= ny < h and 0 <= nx < w and keep[ny, nx]:
                            vals.append(srclum[ny, nx])
                            cols.append(tuple(src[ny, nx]))
                if len(vals) < 5:
                    continue
                if abs(srclum[y, x] - np.median(vals)) > thresh:
                    out[y, x] = np.array(Counter(cols).most_common(1)[0][0],
                                         dtype=np.uint8)
                    lum[y, x] = out[y, x][:3].astype(np.int32).mean()
    return out


def build_frame(cell_rgb, scale):
    mask, bbox = cutout_by_outline(cell_rgb)
    if mask is None:
        return None, 0.0
    y0, y1, x0, x1 = bbox
    sub = cell_rgb[y0:y1 + 1, x0:x1 + 1]
    keep = mask[y0:y1 + 1, x0:x1 + 1]
    # 人物外刷黑（保证量化时不会混进标签/边缘色）
    work = sub.copy()
    work[~keep] = (0, 0, 0)
    # ① 源分辨率量化 → 大色块内变成同一个板色
    q = quantize(work)
    # ② 源分辨率众数滤波 3 遍（把抗锯齿混色后的跳色点收干净；实测麻点
    #    10.8%→3.2%，同时保留发丝/裙褶的大形，不会把脸糊掉）
    q = mode_filter(q, keep, passes=3)
    # ③ 块众数降采样（只取样不混色）
    bh, bw = q.shape[:2]
    sh = max(1, round(bh * scale))
    sw = max(1, round(bw * scale))
    small, smask = block_mode_downscale(q, keep, sw, sh)
    # ④ 目标尺寸只清除"真孤立点"（4 邻域全不同），不用众数滤波，
    #    避免把眼睛/嘴这类 1-2px 的细节抹掉
    small = remove_isolated(small, smask, rounds=2)
    rgba = np.dstack([small, np.where(smask, 255, 0).astype(np.uint8)])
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
    fy, fx = np.where(fa[..., 3] > 127)
    m2 = (fa[..., 3] > 127)
    return frame, speckle_ratio(fa[..., :3], m2)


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
