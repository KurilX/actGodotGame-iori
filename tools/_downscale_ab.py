"""降采样方案对比：为什么现在「糊」，以及怎么不糊。

问题定位（已量化）：
  · 角色高约 431px，要缩到约 52px → 缩放比 ≈ 0.12，**平均每个目标像素吃掉 8×8 个源像素**。
  · 现在用的是 BOX 面积平均：那 8×8 个源像素里往往同时有「头发亮面 + 头发暗面 + 深色描边 + 纸白」，
    一平均就变成一坨灰紫的泥 —— 这就是「糊」和「色块过度处理」的真实来源，
    **不是色板量化的锅（当前默认版根本没量化）**。
  · 另外源图并不是严格对齐的像素块（同色段长 1 的占绝大多数），
    所以不能简单用 NEAREST 点采样，那会得到锯齿乱边。

对比这 6 种降采样：
  box           面积平均（现状）
  nearest       点采样（锐利但走样）
  median        中位数（抗噪，但同样会混色）
  mode          众数（每块取出现最多的颜色 → 色块纯、边界硬）
  mode_q8       众数（先把颜色按 8 级归并再投票，避免同色被拆散）
  mode_q16      众数（16 级归并）
  box_snap      BOX 之后再吸附到最近的原图主色（补回饱和度）

用法：
    python tools/_downscale_ab.py
"""
from __future__ import annotations

import sys
from collections import Counter
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import sheet_cutter as sc  # noqa: E402

SHEET = ROOT / "docs/refs/ai/gen/20261201-170411-437871/raw.png"
OUT = ROOT / "art/screenshots/_downscale"
SCALE = 0.1209


# ---------------------------------------------------------------- 降采样器
def _block_bounds(src_len: int, dst_len: int):
    """非整数缩放用：目标像素 i 覆盖源区间 [floor(i*s), floor((i+1)*s))。"""
    s = src_len / dst_len
    b = [(int(np.floor(i * s)), max(int(np.floor((i + 1) * s)), int(np.floor(i * s)) + 1))
         for i in range(dst_len)]
    b[-1] = (b[-1][0], src_len)
    return b


def downscale(rgb: np.ndarray, alpha: np.ndarray, tw: int, th: int, mode: str) -> tuple[np.ndarray, np.ndarray]:
    """返回 (rgb_uint8 HxWx3, alpha_uint8 HxW)。"""
    sh, sw = alpha.shape
    xb = _block_bounds(sw, tw)
    yb = _block_bounds(sh, th)
    out = np.zeros((th, tw, 3), np.uint8)
    aout = np.zeros((th, tw), np.uint8)

    if mode in ("box", "box_snap"):
        pm = rgb.astype(np.float32) * (alpha[..., None] / 255.0)
        pm_s = np.array(Image.fromarray(np.clip(pm, 0, 255).astype(np.uint8))
                        .resize((tw, th), Image.BOX)).astype(np.float32)
        a_s = np.array(Image.fromarray(alpha).resize((tw, th), Image.BOX)).astype(np.float32) / 255.0
        o = np.zeros((th, tw, 3), np.float32)
        nz = a_s > 0.004
        o[nz] = pm_s[nz] / a_s[nz][:, None]
        out = np.clip(o, 0, 255).astype(np.uint8)
        aout = (a_s * 255).astype(np.uint8)
    elif mode == "nearest":
        for j, (sx0, sx1) in enumerate(xb):
            cx = min(sw - 1, (sx0 + sx1) // 2)
            for i, (sy0, sy1) in enumerate(yb):
                cy = min(sh - 1, (sy0 + sy1) // 2)
                out[i, j] = rgb[cy, cx]
                aout[i, j] = alpha[cy, cx]
    elif mode == "median":
        for j, (sx0, sx1) in enumerate(xb):
            for i, (sy0, sy1) in enumerate(yb):
                blk_rgb = rgb[sy0:sy1, sx0:sx1].reshape(-1, 3)
                blk_a = alpha[sy0:sy1, sx0:sx1].reshape(-1)
                solid = blk_a > 127
                frac = solid.mean()
                aout[i, j] = 255 if frac >= 0.5 else 0
                if frac < 0.5:
                    continue
                out[i, j] = np.median(blk_rgb[solid], axis=0).astype(np.uint8)
    elif mode.startswith("mode"):
        q = 1
        if mode == "mode_q8":
            q = 8
        elif mode == "mode_q16":
            q = 16
        for j, (sx0, sx1) in enumerate(xb):
            for i, (sy0, sy1) in enumerate(yb):
                blk_rgb = rgb[sy0:sy1, sx0:sx1].reshape(-1, 3).astype(np.int32)
                blk_a = alpha[sy0:sy1, sx0:sx1].reshape(-1)
                solid = blk_a > 127
                frac = solid.mean()
                aout[i, j] = 255 if frac >= 0.5 else 0
                if frac < 0.5:
                    continue
                px = blk_rgb[solid]
                if q > 1:                    # 量化到 q 级再投票，避免同色被拆票
                    key = (px // q) * q
                else:
                    key = px
                k = key[:, 0] * 65536 + key[:, 1] * 256 + key[:, 2]
                vals, counts = np.unique(k, return_counts=True)
                win = vals[np.argmax(counts)]
                # 用胜出组内的真实颜色均值，避免输出被量化成 q 的倍数
                sel = (k == win)
                out[i, j] = px[sel].mean(axis=0).astype(np.uint8)
    else:
        raise ValueError(mode)

    if mode == "box_snap":
        # BOX 之后把颜色吸附回「原图里真实出现过的颜色」，补回饱和度
        solid = aout > 127
        if solid.any():
            src_px = rgb[alpha > 127].astype(np.int16)
            # 采样源色做调色板，避免 5 万个颜色全比一遍
            rng = np.random.default_rng(0)
            pick = src_px[rng.choice(len(src_px), size=min(4000, len(src_px)), replace=False)]
            pal = np.unique(pick, axis=0).astype(np.int32)
            dst = out[solid].astype(np.int32)
            d = ((dst[:, None, :] - pal[None, :, :]) ** 2).sum(axis=2)
            out[solid] = pal[np.argmin(d, axis=1)].astype(np.uint8)
    return out, aout


# ---------------------------------------------------------------- 指标
def stats(img: Image.Image) -> dict:
    a = np.array(img).astype(int)
    al = a[..., 3] > 0
    if not al.any():
        return {}
    px = a[..., :3][al]
    mx, mn = px.max(axis=1), px.min(axis=1)
    sat = (mx - mn)
    return {
        "colors": int(len(np.unique(px.reshape(-1, 3), axis=0))),
        "sat_mean": round(float(sat.mean()), 1),
        "sat_p90": round(float(np.percentile(sat, 90)), 1),
        "lum_std": round(float(px.mean(axis=1).std()), 1),
        "area": int(al.sum()),
    }


MODES = ["box", "nearest", "median", "mode", "mode_q8", "mode_q16", "box_snap"]
LABEL = {
    "box": "BOX 面积平均（现状）",
    "nearest": "NEAREST 点采样",
    "median": "MEDIAN 中位数",
    "mode": "MODE 众数",
    "mode_q8": "MODE 众数（8级归并）",
    "mode_q16": "MODE 众数（16级归并）",
    "box_snap": "BOX + 吸附回原色",
}


def build(cut: Image.Image, mode: str) -> Image.Image:
    a = np.array(cut)
    w = max(1, round(cut.width * SCALE))
    h = max(1, round(cut.height * SCALE))
    rgb, al = downscale(a[..., :3], a[..., 3], w, h, mode)
    big = Image.fromarray(np.dstack([rgb, al]), "RGBA")
    out = Image.new("RGBA", (80, 80), (0, 0, 0, 0))
    out.alpha_composite(big, (int(round(40 - big.width / 2)), int(round(78 - big.height))))
    return out


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    rgb = sc.load_rgb(SHEET)
    res = sc.analyze_sheet(SHEET)
    frames = res["frames"]

    print(f"{'方案':26s} {'色数':>6s} {'平均饱和':>9s} {'饱和p90':>8s} {'亮度std':>8s}")
    imgs = {}
    for mode in MODES:
        lst = []
        for f in frames:
            got = sc.cut_cell(rgb, f["rect"])
            lst.append(build(got["rgba"], mode))
        imgs[mode] = lst
        ss = [stats(i) for i in lst]
        print(f"{LABEL[mode]:26s} {np.mean([s['colors'] for s in ss]):6.0f} "
              f"{np.mean([s['sat_mean'] for s in ss]):9.1f} "
              f"{np.mean([s['sat_p90'] for s in ss]):8.1f} "
              f"{np.mean([s['lum_std'] for s in ss]):8.1f}")
        d = OUT / mode
        d.mkdir(exist_ok=True)
        for i, im in enumerate(lst):
            im.save(d / f"f{i:02d}.png")

    # 单帧 10x 放大对比
    k, crop = 10, (14, 16, 66, 80)
    cw, ch = (crop[2] - crop[0]) * k, (crop[3] - crop[1]) * k
    for idx in (0, 10):
        board = Image.new("RGBA", (len(MODES) * (cw + 8) + 8, ch + 32), (24, 22, 32, 255))
        d = ImageDraw.Draw(board)
        for i, mode in enumerate(MODES):
            im = imgs[mode][idx]
            big = im.resize((80 * k, 80 * k), Image.NEAREST).crop(
                (crop[0] * k, crop[1] * k, crop[2] * k, crop[3] * k))
            x = 8 + i * (cw + 8)
            board.alpha_composite(big, (x, 30))
            d.text((x + 2, 10), LABEL[mode], fill=(225, 215, 248))
        board.convert("RGB").save(OUT / f"row_{idx}.png")

    # 单个方案单独大图，方便细看
    for mode in MODES:
        im = imgs[mode][0]
        k2 = 14
        big = im.resize((80 * k2, 80 * k2), Image.NEAREST).crop(
            (crop[0] * k2, crop[1] * k2, crop[2] * k2, crop[3] * k2))
        bg = Image.new("RGBA", big.size, (28, 26, 38, 255))
        bg.alpha_composite(big)
        bg.convert("RGB").save(OUT / f"big_{mode}.png")

    print("\n->", OUT)
    return 0


if __name__ == "__main__":
    sys.exit(main())
