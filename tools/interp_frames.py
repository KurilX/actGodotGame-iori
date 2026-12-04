"""补帧：把关键帧之间插出中间帧，让动作连贯。

诚实结论（先看这里，别指望奇迹）：
    这批素材相邻帧的 IoU 只有 0.14~0.56，姿势跨度极大（挥剑从待机直接到出剑）。
    在**两帧之间硬插中间帧**，四种方法都有可见的重影：
        dissolve  叠化      重影 100%（两个人影并排）
        tween     位移补间  重影 76%
        flow      光流      重影 14%（最好，但仍看得出两个身体）
        smear     拖影      重影 26%（残像感强，适合快速挥砍）
    真正能把动作补顺的办法是**生成新关键帧**（让 AI 按前后帧重画一张中间姿态），
    而不是靠像素插值。插值只能救「姿势差别小、只差位移/缩放」的相邻帧。

所以本模块定位是：
    · 给已有的关键帧**加一点运动模糊/拖影**，让快动作更顺（smear 用它最合适）
    · 给「只差位移」的帧（比如冲刺、位移过大的衔接）做 tween
    · 给组间衔接做短促的叠化，避免硬切

用法（作为库）：
    from interp_frames import METHODS, interp_pair, save_gif
    mids = interp_pair(A, B, n=2, method="flow")

命令行会跑一遍自检，在 art/screenshots/_interp/ 出对比图。
    python tools/interp_frames.py
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

sys.stdout.reconfigure(encoding="utf-8", errors="replace")


# ----------------------------------------------------------------- 基础工具
def _premul(im: np.ndarray) -> np.ndarray:
    a = im[..., 3:4].astype(np.float32) / 255.0
    return im[..., :3].astype(np.float32) * a


def _unpremul(pm: np.ndarray, a: np.ndarray) -> np.ndarray:
    out = np.zeros((*pm.shape[:2], 4), np.float32)
    nz = a > 0.004
    out[nz, :3] = pm[nz] / a[nz][:, None]
    out[..., 3] = a * 255.0
    return np.clip(out, 0, 255).astype(np.uint8)


def _blend(A: np.ndarray, B: np.ndarray, t: float) -> np.ndarray:
    """正确的预乘 alpha 叠化：先各自预乘，再线性混合，最后还原。"""
    aa = A[..., 3].astype(np.float32) / 255.0
    ba = B[..., 3].astype(np.float32) / 255.0
    pma = A[..., :3].astype(np.float32) * aa[..., None]
    pmb = B[..., :3].astype(np.float32) * ba[..., None]
    pm = pma * (1 - t) + pmb * t
    a = aa * (1 - t) + ba * t
    return _unpremul(pm, a)


def _bbox(im: np.ndarray):
    m = im[..., 3] > 12
    if not m.any():
        return None
    ys, xs = np.where(m)
    return xs.min(), xs.max(), ys.min(), ys.max()


# ----------------------------------------------------------------- 方法 1
def dissolve(A: np.ndarray, B: np.ndarray, t: float) -> np.ndarray:
    """交叉叠化。最简单，姿势差别小时够用；差别大就会两个人影并排。"""
    return _blend(A, B, t)


# ----------------------------------------------------------------- 方法 2
def tween(A: np.ndarray, B: np.ndarray, t: float) -> np.ndarray:
    """位移 + 等比缩放补间，然后叠化。

    把 A 的「底边中心」和「高度」按 t 朝 B 线性靠拢（B 同理朝 A 靠），
    这样两帧先被摆到同一个中间姿态，再叠化的重影会小很多。
    适合「姿势基本一样、只是位置/大小在变」的帧（冲刺、位移衔接）。
    """
    ba, bb = _bbox(A), _bbox(B)
    if not ba or not bb:
        return _blend(A, B, t)

    def place(im, box, target_cx, target_bottom, target_h):
        x0, x1, y0, y1 = box
        h = max(1, y1 - y0 + 1)
        cx = (x0 + x1) / 2.0
        s = target_h / h
        w = im.shape[1] * s
        hh = im.shape[0] * s
        left = target_cx - (cx + 0.5) * s
        top = target_bottom - (y1 + 1) * s
        big = Image.fromarray(im, "RGBA").resize(
            (max(1, int(round(w))), max(1, int(round(hh)))), Image.LANCZOS)
        out = Image.new("RGBA", (im.shape[1], im.shape[0]), (0, 0, 0, 0))
        out.alpha_composite(big, (int(round(left)), int(round(top))))
        return np.array(out)

    ax0, ax1, ay0, ay1 = ba
    bx0, bx1, by0, by1 = bb
    acx, abot, ah = (ax0 + ax1) / 2, ay1, ay1 - ay0 + 1
    bcx, bbot, bh = (bx0 + bx1) / 2, by1, by1 - by0 + 1
    cx = acx * (1 - t) + bcx * t
    bot = abot * (1 - t) + bbot * t
    h = ah * (1 - t) + bh * t

    A2 = place(A, ba, cx, bot, h)
    B2 = place(B, bb, cx, bot, h)
    return _blend(A2, B2, t)


# ----------------------------------------------------------------- 方法 3
def _block_flow(ga: np.ndarray, gb: np.ndarray, block: int = 8,
                search: int = 6) -> tuple[np.ndarray, np.ndarray]:
    """块匹配光流（A→B）。返回 (flow_x, flow_y)，尺寸与 ga 相同。"""
    h, w = ga.shape
    ph = (-h) % block
    pw = (-w) % block
    A = np.pad(ga, ((0, ph), (0, pw)), mode="edge")
    B = np.pad(gb, ((0, ph), (0, pw)), mode="edge")
    H, W = A.shape
    ny, nx = H // block, W // block

    best = np.full((ny, nx), np.inf, np.float32)
    fx = np.zeros((ny, nx), np.float32)
    fy = np.zeros((ny, nx), np.float32)

    for dy in range(-search, search + 1):
        for dx in range(-search, search + 1):
            Bs = np.roll(np.roll(B, -dy, axis=0), -dx, axis=1)
            diff = np.abs(A - Bs)
            d = diff.reshape(ny, block, nx, block).sum(axis=(1, 3))
            better = d < best
            best[better] = d[better]
            fx[better] = dx
            fy[better] = dy

    fx_full = ndimage.zoom(fx, (h / ny, w / nx), order=1)[:h, :w].astype(np.float32)
    fy_full = ndimage.zoom(fy, (h / ny, w / nx), order=1)[:h, :w].astype(np.float32)
    return fx_full, fy_full


def _warp(pm: np.ndarray, a: np.ndarray, fx: np.ndarray, fy: np.ndarray,
          scale: float) -> tuple[np.ndarray, np.ndarray]:
    """反向 warp：目标像素 p 取源图 p - flow*scale 处的值。"""
    h, w = a.shape
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    sx = xx - fx * scale
    sy = yy - fy * scale
    coords = np.stack([sy, sx], axis=0)
    out_pm = np.zeros_like(pm, np.float32)
    for c in range(3):
        out_pm[..., c] = ndimage.map_coordinates(
            pm[..., c], coords, order=1, mode="constant", cval=0.0)
    out_a = ndimage.map_coordinates(a, coords, order=1, mode="constant", cval=0.0)
    return out_pm, out_a


def flow(A: np.ndarray, B: np.ndarray, t: float, levels: int = 2) -> np.ndarray:
    """光流插帧：双向块匹配 + warp + 遮挡感知融合。

    四种方法里重影最少（实测 t=0.5 时重影区 14% vs 叠化 100%），
    但姿势跨度大时仍会出现"两个身体"的痕迹 —— 这是插值的物理上限。
    """
    ga = A[..., 3].astype(np.float32) / 255.0
    gb = B[..., 3].astype(np.float32) / 255.0
    pma, pmb = _premul(A), _premul(B)
    h, w = ga.shape

    s = 2 ** levels
    ga_s = np.array(Image.fromarray((ga * 255).astype(np.uint8))
                    .resize((max(1, w // s), max(1, h // s)), Image.BOX)).astype(np.float32) / 255
    gb_s = np.array(Image.fromarray((gb * 255).astype(np.uint8))
                    .resize((max(1, w // s), max(1, h // s)), Image.BOX)).astype(np.float32) / 255
    fx, fy = _block_flow(ga_s, gb_s, block=6, search=8)
    bx, by = _block_flow(gb_s, ga_s, block=6, search=8)
    fx = ndimage.zoom(fx, (h / fx.shape[0], w / fx.shape[1]), order=1)[:h, :w] * s
    fy = ndimage.zoom(fy, (h / fy.shape[0], w / fy.shape[1]), order=1)[:h, :w] * s
    bx = ndimage.zoom(bx, (h / bx.shape[0], w / bx.shape[1]), order=1)[:h, :w] * s
    by = ndimage.zoom(by, (h / by.shape[0], w / by.shape[1]), order=1)[:h, :w] * s

    fx = ndimage.gaussian_filter(fx, 1.5)
    fy = ndimage.gaussian_filter(fy, 1.5)
    bx = ndimage.gaussian_filter(bx, 1.5)
    by = ndimage.gaussian_filter(by, 1.5)

    pa, aa = _warp(pma, ga, fx, fy, t)
    pb, ba = _warp(pmb, gb, bx, by, 1 - t)

    wa = np.clip(aa, 0, 1)
    wb = np.clip(ba, 0, 1)
    conf = np.abs(wa - wb) < 0.35
    wgt_a = np.where(conf, wa * (1 - t), wa)
    wgt_b = np.where(conf, wb * t, wb)
    ssum = wgt_a + wgt_b
    good = ssum > 1e-4
    pm = np.zeros_like(pa)
    pm[good] = (pa[good] * wgt_a[good, None] + pb[good] * wgt_b[good, None]) / ssum[good, None]
    al = np.zeros_like(aa)
    al[good] = (wa[good] * wgt_a[good] + wb[good] * wgt_b[good]) / ssum[good]
    return _unpremul(pm, np.clip(al, 0, 1))


# ----------------------------------------------------------------- 方法 4
def smear(A: np.ndarray, B: np.ndarray, t: float, steps: int = 6) -> np.ndarray:
    """运动拖影（smear frame）：把 A 沿「A→B 的整体位移」方向叠加若干份。

    这是传统 2D 动画画快动作的惯用手法 —— 不是把两帧揉在一起，
    而是让一帧沿运动方向"拉长"，观感是有速度感而不是重影。
    """
    ba, bb = _bbox(A), _bbox(B)
    if not ba or not bb:
        return _blend(A, B, t)
    acx = (ba[0] + ba[1]) / 2
    bcx = (bb[0] + bb[1]) / 2
    acy = (ba[2] + ba[3]) / 2
    bcy = (bb[2] + bb[3]) / 2
    dx = (bcx - acx) * t
    dy = (bcy - acy) * t

    h, w = A.shape[:2]
    acc_pm = np.zeros((h, w, 3), np.float32)
    acc_a = np.zeros((h, w), np.float32)
    wsum = 0.0
    for i in range(steps):
        k = i / max(1, steps - 1)
        shift_x = dx * (k - 0.5) * 1.6
        shift_y = dy * (k - 0.5) * 1.6
        layer = np.array(Image.fromarray(A, "RGBA").transform(
            (w, h), Image.AFFINE, (1, 0, -shift_x, 0, 1, -shift_y),
            resample=Image.BILINEAR))
        wgt = 1.0 - 0.65 * abs(k - 0.5) * 2
        acc_pm += _premul(layer) * wgt
        acc_a += (layer[..., 3].astype(np.float32) / 255.0) * wgt
        wsum += wgt
    pm = acc_pm / max(wsum, 1e-6)
    al = np.clip(acc_a / max(wsum, 1e-6), 0, 1)
    out = _unpremul(pm, al)
    return _blend(out, B, t * 0.25)


METHODS = {
    "dissolve": dissolve,
    "tween": tween,
    "flow": flow,
    "smear": smear,
}


def interp_pair(A: Image.Image, B: Image.Image, n: int, method: str) -> list[Image.Image]:
    """在 A、B 之间插 n 个中间帧（不含两端）。"""
    fn = METHODS[method]
    if A.size != B.size:
        w = max(A.width, B.width)
        h = max(A.height, B.height)
        A = _pad_to(A, w, h)
        B = _pad_to(B, w, h)
    a = np.array(A.convert("RGBA"))
    b = np.array(B.convert("RGBA"))
    out = []
    for i in range(1, n + 1):
        t = i / (n + 1)
        out.append(Image.fromarray(fn(a, b, t), "RGBA"))
    return out


def _pad_to(im: Image.Image, w: int, h: int) -> Image.Image:
    out = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    out.alpha_composite(im.convert("RGBA"), (0, 0))
    return out


def save_gif(frames: list[Image.Image], path: Path, hold: list[int] | None = None,
             fps: int = 12, bg=(26, 24, 36)) -> None:
    """把一串帧存成 GIF（GIF 只有全透明/不透明，铺个深色底更好看）。"""
    ims = []
    for im in frames:
        canvas = Image.new("RGBA", im.size, bg + (255,))
        canvas.alpha_composite(im.convert("RGBA"))
        ims.append(canvas.convert("P", palette=Image.ADAPTIVE, colors=255))
    durs = [int(1000 / max(1, (hold[i] if hold else 1) * fps)) for i in range(len(ims))]
    ims[0].save(path, save_all=True, append_images=ims[1:], duration=durs,
                loop=0, disposal=2)


def main() -> int:
    ap = argparse.ArgumentParser(description="补帧方法自检")
    ap.add_argument("--frames", default="docs/refs/ai/sheet_frames/20261201-170411-437871")
    ap.add_argument("--out", default="art/screenshots/_interp")
    args = ap.parse_args()

    ROOT = Path(__file__).resolve().parent.parent
    fr = ROOT / args.frames
    out = ROOT / args.out
    out.mkdir(parents=True, exist_ok=True)
    a_p, b_p = fr / "atk1_0.png", fr / "atk1_1.png"
    if not (a_p.exists() and b_p.exists()):
        print("找不到样例帧，先用 8778 工作台导出")
        return 1
    A, B = Image.open(a_p).convert("RGBA"), Image.open(b_p).convert("RGBA")
    print("方法        重影区占比（t=0.5，越低越好）")
    for m in METHODS:
        mid = interp_pair(A, B, 1, m)[0]
        aa = np.array(A)[..., 3] > 127
        bb = np.array(B)[..., 3] > 127
        mm = np.array(mid)[..., 3] > 127
        ghost = float(((mm & aa) & (mm & bb)).sum() / max(1, mm.sum()))
        print(f"  {m:10s} {ghost:.3f}")
        buf = Image.new("RGBA", mid.size, (28, 26, 38, 255))
        buf.alpha_composite(mid)
        buf.convert("RGB").save(out / f"mid_{m}.png")
    print("\n->", out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
