"""复算 INTERP-STRATEGY.md 第 8 节的关键指标，可重复执行。

用法：python tools/measure_gen_batch.py [--dir docs/refs/ai/gen] [--batch b-xxx]
不带 --batch 时扫描所有带 batch 的条目。
"""
import argparse
import colorsys
import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np
from PIL import Image

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = Path(__file__).resolve().parent.parent
PALETTE_LIMIT = 28


def panel_grid(rgb, th=235, frac_th=0.30, minlen=80):
    a = np.asarray(rgb).astype(np.int16)
    white = (a[:, :, 0] > th) & (a[:, :, 1] > th) & (a[:, :, 2] > th)

    def runs(frac):
        on = frac > frac_th
        out, start = [], None
        for i, v in enumerate(on):
            if v and start is None:
                start = i
            elif not v and start is not None:
                if i - start > minlen:
                    out.append((start, i))
                start = None
        if start is not None and len(on) - start > minlen:
            out.append((start, len(on)))
        return out

    return runs(white.mean(axis=0)), runs(white.mean(axis=1))


def effective_colors(cell, mask, q=16, min_share=0.002):
    px = cell[mask]
    if len(px) == 0:
        return 0
    keys = (px // q)[:, 0] * 1024 + (px // q)[:, 1] * 32 + (px // q)[:, 2]
    total = len(keys)
    return sum(1 for _k, v in Counter(keys).items() if v / total >= min_share)


def sword_ratio(cell, mask):
    mx = cell.max(axis=2)
    mn = cell.min(axis=2)
    sat = np.where(mx > 0, (mx - mn) / np.maximum(mx, 1), 0)
    blade = mask & (mx > 150) & (sat < 0.22)
    bys, bxs = np.nonzero(blade)
    if len(bxs) < 150:
        return None
    return ((bxs.max() - bxs.min()) ** 2 + (bys.max() - bys.min()) ** 2) ** 0.5


def hair_hue(cell, mask):
    px = cell[mask].astype(float)
    r, g, b = px[:, 0], px[:, 1], px[:, 2]
    mx, mn = px.max(axis=1), px.min(axis=1)
    sat = np.where(mx > 0, (mx - mn) / np.maximum(mx, 1), 0)
    cand = (b > r * 0.9) & (b > g * 1.05) & (sat > 0.35) & (mx > 60)
    if cand.sum() < 200:
        return None
    med = np.median(px[cand], axis=0)
    return colorsys.rgb_to_hls(*(med / 255))[0] * 360


def measure(raw: Path):
    im = Image.open(raw).convert("RGB")
    cols, rows = panel_grid(im)
    cells = []
    for y0, y1 in rows[:2]:
        for x0, x1 in cols:
            cell = np.asarray(im.crop((x0, y0, x1, y1))).astype(np.int16)
            mask = ~((cell[:, :, 0] > 225) & (cell[:, :, 1] > 225) & (cell[:, :, 2] > 225))
            ys, xs = np.nonzero(mask)
            if len(xs) < 5000:
                continue
            h = int(ys.max() - ys.min() + 1)
            w = int(xs.max() - xs.min() + 1)
            s_len = sword_ratio(cell, mask)
            cells.append({
                "w": w, "h": h,
                "colors": effective_colors(cell, mask),
                "sword_ratio": round(s_len / h, 2) if s_len else None,
                "hair_hue": round(hair_hue(cell, mask), 1) if hair_hue(cell, mask) else None,
            })
    return cells


def summarize(cells):
    if not cells:
        return {}
    ws = [c["w"] for c in cells]
    hs = [c["h"] for c in cells]
    cs = [c["colors"] for c in cells]
    sr = [c["sword_ratio"] for c in cells if c["sword_ratio"]]
    hues = [c["hair_hue"] for c in cells if c["hair_hue"]]
    out = {
        "panels": len(cells),
        "width": [min(ws), max(ws), round((max(ws) - min(ws)) / (sum(ws) / len(ws)) * 100)],
        "height": [min(hs), max(hs), round((max(hs) - min(hs)) / (sum(hs) / len(hs)) * 100)],
        "colors": [min(cs), max(cs), round(max(cs) / PALETTE_LIMIT, 1)],
    }
    if sr:
        out["sword_ratio"] = [min(sr), max(sr), round(max(sr) - min(sr), 2)]
    if hues:
        out["hair_hue"] = [min(hues), max(hues), round(max(hues) - min(hues), 1)]
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default="docs/refs/ai/gen")
    ap.add_argument("--batch", default="")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    gen = ROOT / args.dir
    ledger = json.loads((gen / "ledger.json").read_text(encoding="utf-8"))
    report = {}
    for e in ledger.get("entries", []):
        if not e.get("ok") or not e.get("image"):
            continue
        if args.batch and e.get("batch") != args.batch:
            continue
        if not args.batch and not e.get("batch"):
            continue
        raw = ROOT / e["image"]["path"]
        if not raw.exists():
            continue
        cells = measure(raw)
        report[e["id"]] = {"batch": e.get("batch"), "variant": e.get("variant"),
                           "cells": cells, "summary": summarize(cells)}

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0

    for eid, r in report.items():
        s = r["summary"]
        if not s:
            continue
        print(f"=== {eid}  batch={r['batch']} #{r['variant']}  {s['panels']} 格 ===")
        print(f"  宽 {s['width'][0]}~{s['width'][1]}  波动 {s['width'][2]}%")
        print(f"  高 {s['height'][0]}~{s['height'][1]}  波动 {s['height'][2]}%")
        print(f"  有效色 {s['colors'][0]}~{s['colors'][1]}  超调色板 {s['colors'][2]}x")
        if "sword_ratio" in s:
            print(f"  剑长/身高 {s['sword_ratio'][0]}~{s['sword_ratio'][1]}  极差 {s['sword_ratio'][2]}")
        if "hair_hue" in s:
            print(f"  发色 HUE {s['hair_hue'][0]}°~{s['hair_hue'][1]}°  跨度 {s['hair_hue'][2]}°")
        print()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
