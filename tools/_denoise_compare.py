"""降噪方案对比：把同一帧用几种管线处理并输出放大图，肉眼选最好的。

用户反馈：帧上有"意义不明自带漂移的噪点"，主要出现在头发等大面积纯色区。
原因：AI 原图是平滑抗锯齿（17589 种颜色、相邻色差中位仅 1），缩到 48px 后
细节混成大量中间色，量化到 28 色调色板时相邻像素被映射到**相距很远的
色板色**（比如灰 123,134,153 ↔ 紫 122,95,168），视觉上就是脏兮兮的麻点。
"""
import sys
from collections import Counter
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "artqa"))
from artqa.palette import load_palette  # noqa: E402
from artqa.config import repo_path  # noqa: E402

PAL = load_palette(repo_path("art/palette.gpl"), repo_path("art/palette.hex.txt"))
pal = np.array([tuple(int(v) for v in c) for c in PAL.colors], dtype=np.uint8)


def quantize(a):
    flat = a[..., :3].reshape(-1, 3).astype(np.int32)
    d = ((flat[:, None, :] - pal[None, :, :].astype(np.int32)) ** 2).sum(axis=2)
    return pal[d.argmin(axis=1)].reshape(a.shape[:2] + (3,))


def kmeans(X, k, iters=30, seed=0):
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


def kmeans_postersize(a, fg, k=8):
    """按主色 k-means 归一化，再把每个主色映射到调色板（区域内变纯色）。"""
    px = a[fg].reshape(-1, 3).astype(np.float32)
    if len(px) < k:
        return quantize(a)
    C = kmeans(px, k)
    d = ((a.reshape(-1, 3).astype(np.float32)[:, None, :] - C[None, :, :]) ** 2).sum(axis=2)
    lab = d.argmin(axis=1).reshape(a.shape[:2])
    mean_to_pal = np.array([
        pal[((pal.astype(np.float32) - c) ** 2).sum(axis=1).argmin()] for c in C
    ], dtype=np.uint8)
    out = mean_to_pal[lab]
    out[~fg] = 0
    return out


def variants(cell_img):
    hs = 48
    ws = max(1, round(cell_img.width * hs / cell_img.height))
    res = {}

    box = np.array(cell_img.resize((ws, hs), Image.BOX))
    fg = box.mean(axis=2) > 22
    res["A_BOX_quant"] = (quantize(box), fg)

    b5 = np.array(cell_img.resize((ws, hs), Image.BOX)
                  .filter(ImageFilter.MedianFilter(5)))
    res["B_BOX_median5_quant"] = (quantize(b5), b5.mean(axis=2) > 22)

    # D: BOX → k-means 8 色 → 映射调色板
    res["D_BOX_kmeans8"] = (kmeans_postersize(box, fg, 8), fg)

    # E: BOX → k-means 6 色
    res["E_BOX_kmeans6"] = (kmeans_postersize(box, fg, 6), fg)

    # F: 源尺寸 k-means 8 → BOX
    src = np.array(cell_img)
    srcfg = src.mean(axis=2) > 22
    ks = kmeans_postersize(src, srcfg, 8)
    f2 = np.array(Image.fromarray(ks).resize((ws, hs), Image.BOX))
    res["F_源kmeans8_BOX"] = (f2, f2.mean(axis=2) > 22)
    return res, ws, hs


def main():
    im = Image.open(ROOT / "docs/refs/ai/动画1.png").convert("RGB")
    w, h = im.size
    cw, ch = w // 6, h // 6
    cell = im.crop((0 * cw, 2 * ch, 1 * cw, 3 * ch))   # 跳跃01
    res, ws, hs = variants(cell)

    sheet = Image.new("RGB", (ws * 8 * len(res) + 10 * len(res), hs * 8 + 30),
                      (24, 22, 40))
    x = 0
    for name, (q, fg) in res.items():
        rgba = np.dstack([q, np.where(fg, 255, 0).astype(np.uint8)])
        img = Image.fromarray(rgba).resize((ws * 8, hs * 8), Image.NEAREST)
        bg = Image.new("RGBA", img.size, (26, 24, 44, 255))
        bg.alpha_composite(img)
        sheet.paste(bg.convert("RGB"), (x, 0))
        print(f"{name}: {ws*8}px  唯一色={len(np.unique(q[fg], axis=0))}")
        x += ws * 8 + 10
    sheet.save(ROOT / "art/screenshots/_denoise_variants.png")
    print("saved art/screenshots/_denoise_variants.png (左→右: " +
          " / ".join(res.keys()) + ")")


if __name__ == "__main__":
    main()
