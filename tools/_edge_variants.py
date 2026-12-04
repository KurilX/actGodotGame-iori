"""抠图边缘方案对比（统一调用 sheet_cutter 的正式实现）。

早期版本这个脚本自己复制了一份抠图/回填逻辑，导致「实验图」和「工作台实际效果」对不上
（比如 repaint_ring 的传播方向 bug 在两边都复现了）。现在全部走 sheet_cutter，
实验脚本只负责排版和指标。

产物：art/screenshots/_edge_final/
    report.json          每版指标
    v0/ v1/ v2/ v3/      每版 12 帧（v0=hard, v1=repaint1, v2=repaint2, v3=shrink1）

用法：
    python tools/_edge_variants.py
    python tools/_edge_make_compare.py     # 再排版成对比图
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import sheet_cutter as sc  # noqa: E402

SHEET = ROOT / "docs/refs/ai/gen/20261201-170411-437871/raw.png"
OUT = ROOT / "art/screenshots/_edge_final"

# (目录名, sheet_cutter 里的 edge 模式, 显示名)
VARIANTS = [
    ("v0", "hard", "① 现状：二值 mask"),
    ("v1", "repaint1", "② 边缘回填 1 圈"),
    ("v2", "repaint2", "③ 双层回填（推荐）"),
    ("v3", "shrink1", "④ 收缩 1px + 回填"),
]


def edge_distance(img: Image.Image) -> float:
    """边缘污染度：最外圈像素 vs 最近内芯像素的 RGB 距离。越小越干净。"""
    a = np.array(img).astype(float)
    al = a[..., 3] > 0
    if not al.any():
        return 0.0
    ring = al & ~ndimage.binary_erosion(al, iterations=1)
    inner = ndimage.binary_erosion(al, iterations=2)
    if not ring.any() or not inner.any():
        return 0.0
    idx = ndimage.distance_transform_edt(~inner, return_distances=False,
                                         return_indices=True)
    ref = a[..., :3][idx[0], idx[1]]
    return float(np.abs(a[..., :3][ring] - ref[ring]).mean(axis=1).mean())


def metrics(img: Image.Image) -> dict:
    a = np.array(img).astype(int)
    al = a[..., 3] > 0
    if not al.any():
        return {"empty": True}
    px = a[..., :3][al]
    return {
        "area": int(al.sum()),
        "edge_dist": round(edge_distance(img), 2),
        "white_ratio": round(float(((px.min(axis=1) > 190) &
                                    ((px.max(axis=1) - px.min(axis=1)) < 30)).mean()), 4),
        "colors": int(len(np.unique(px.reshape(-1, 3), axis=0))),
    }


def main() -> int:
    if not SHEET.exists():
        print("素材不在本机：", SHEET)
        return 1
    OUT.mkdir(parents=True, exist_ok=True)
    rgb = sc.load_rgb(SHEET)
    res = sc.analyze_sheet(SHEET)
    frames = res["frames"]
    scale = res and sc.suggest_scale(frames, 50.0)

    report = {}
    print(f"{'版本':22s} {'面积':>6s} {'边缘污染度':>10s} {'近白%':>7s} {'色数':>6s}")
    for v, mode, label in VARIANTS:
        imgs, ms = [], []
        for f in frames:
            got = sc.cut_cell(rgb, f["rect"])
            im = sc.compose_frame(got["rgba"], scale, 0, 0, edge=mode)
            imgs.append(im)
            ms.append(metrics(im))
        area = float(np.mean([m["area"] for m in ms]))
        dist = float(np.mean([m["edge_dist"] for m in ms]))
        wh = float(np.mean([m["white_ratio"] for m in ms]))
        co = float(np.mean([m["colors"] for m in ms]))
        print(f"{label:22s} {area:6.0f} {dist:10.1f} {wh * 100:7.2f} {co:6.0f}")
        report[v] = {"label": label, "edge": mode, "area": round(area, 1),
                     "edge_dist": round(dist, 2),
                     "white_ratio": round(wh, 4), "colors": round(co, 1)}
        d = OUT / v
        d.mkdir(exist_ok=True)
        for i, im in enumerate(imgs):
            im.save(d / f"f{i:02d}.png")

    (OUT / "report.json").write_text(
        json.dumps({"sheet": str(SHEET.relative_to(ROOT)), "scale": scale,
                    "variants": report}, ensure_ascii=False, indent=2),
        encoding="utf-8")
    print("\n->", OUT)
    print("（对比图请再跑 tools/_edge_make_compare.py）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
