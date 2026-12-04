"""把 _edge_final/<v>/ 下已生成的 5 版帧，排成干净的对比图。

不复现抠图逻辑，只负责排版（上一版的排版把帧全叠一起了）。

产出：
    art/screenshots/_edge_final/compare_1x.png    每版一行，12 帧 1x 横排
    art/screenshots/_edge_final/compare_zoom.png  每版一行，前 6 帧 6x 放大
    art/screenshots/_edge_final/compare_single.png 单帧（#0）5 版 10x 并排

    python tools/_edge_make_compare.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "art/screenshots/_edge_final"

VARIANTS = [
    ("v0", "① 现状：二值 mask"),
    ("v1", "② 边缘回填 1 圈"),
    ("v2", "③ 双层回填（推荐）"),
    ("v3", "④ 收缩 1px + 回填"),
]

BG = (24, 22, 32, 255)
FG = (232, 226, 250)
DIM = (146, 140, 176)


def load(v: str, n: int = 12) -> list[Image.Image]:
    out = []
    for i in range(n):
        p = SRC / v / f"f{i:02d}.png"
        if p.exists():
            out.append(Image.open(p).convert("RGBA"))
    return out


def compose(im: Image.Image, k: int, crop) -> Image.Image:
    """放大 k 倍并裁到 crop（80 坐标系的闭区间矩形）。"""
    big = im.resize((80 * k, 80 * k), Image.NEAREST)
    x0, y0, x1, y1 = crop
    return big.crop((x0 * k, y0 * k, x1 * k, y1 * k))


def make_1x():
    k = 1
    pad, gap, labelh = 8, 4, 22
    cols = 12
    rows = len(VARIANTS)
    cw = 80 * k
    W = pad * 2 + cols * cw + (cols - 1) * gap
    H = pad * 2 + rows * (labelh + cw + 8)
    board = Image.new("RGBA", (W, H), BG)
    d = ImageDraw.Draw(board)
    y = pad
    for v, label in VARIANTS:
        d.text((pad, y + 4), label, fill=FG)
        y += labelh
        imgs = load(v)
        for i, im in enumerate(imgs[:cols]):
            x = pad + i * (cw + gap)
            board.alpha_composite(im.resize((cw, cw), Image.NEAREST), (x, y))
        y += cw + 8
    board.convert("RGB").save(SRC / "compare_1x.png")


def make_zoom(k: int = 6, crop=(12, 14, 68, 80), cols: int = 6):
    pad, gap, labelh = 8, 5, 22
    cw = 80 * k
    ch = 80 * k
    cw2 = (crop[2] - crop[0]) * k
    ch2 = (crop[3] - crop[1]) * k
    rows = len(VARIANTS)
    W = pad * 2 + cols * cw2 + (cols - 1) * gap
    H = pad * 2 + rows * (labelh + ch2 + 10)
    board = Image.new("RGBA", (W, H), BG)
    d = ImageDraw.Draw(board)
    y = pad
    for v, label in VARIANTS:
        d.text((pad, y + 4), label, fill=FG)
        y += labelh
        imgs = load(v)
        for i, im in enumerate(imgs[:cols]):
            x = pad + i * (cw2 + gap)
            board.alpha_composite(compose(im, k, crop), (x, y))
        y += ch2 + 10
    board.convert("RGB").save(SRC / "compare_zoom.png")


def make_single(idx: int = 0, k: int = 10, crop=(12, 14, 68, 80)):
    pad, gap, labelh = 8, 6, 24
    cw = (crop[2] - crop[0]) * k
    ch = (crop[3] - crop[1]) * k
    W = pad * 2 + len(VARIANTS) * cw + (len(VARIANTS) - 1) * gap
    H = pad * 2 + labelh + ch
    board = Image.new("RGBA", (W, H), BG)
    d = ImageDraw.Draw(board)
    x = pad
    for v, label in VARIANTS:
        d.text((x + 2, pad + 4), label, fill=FG)
        imgs = load(v)
        if idx < len(imgs):
            board.alpha_composite(compose(imgs[idx], k, crop), (x, pad + labelh))
        x += cw + gap
    board.convert("RGB").save(SRC / f"compare_single_f{idx:02d}.png")


def main() -> int:
    if not SRC.exists():
        print("先跑 tools/_edge_variants.py")
        return 1
    make_1x()
    make_zoom()
    make_single(0)
    make_single(10)
    rep = json.loads((SRC / "report.json").read_text(encoding="utf-8"))
    print(json.dumps(rep["variants"], ensure_ascii=False, indent=2))
    print("\n->", SRC)
    return 0


if __name__ == "__main__":
    sys.exit(main())
