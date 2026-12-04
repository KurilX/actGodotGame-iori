"""把补帧接进工作台：为每组生成一版「插帧预览 GIF」，并给出每对帧的建议方法。

不做花哨的自动决策 —— 每对帧按 IoU 分档：
    IoU >= 0.55   → 不用补，直接播
    0.30~0.55     → dissolve（差别小，叠化看不出问题）
    < 0.30        → flow（差别大，只有光流能压住重影），并标注「建议重画关键帧」

用法：
    python tools/interp_build.py                 # 生成全部组
    python tools/interp_build.py --group atk1    # 只做一组
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import interp_frames as itp  # noqa: E402

FR = ROOT / "docs/refs/ai/sheet_frames/20261201-170411-437871"
LAYOUT = ROOT / "docs/refs/ai/sheet_studio.json"
OUT = ROOT / "art/screenshots/_interp"


def iou(a: Image.Image, b: Image.Image) -> float:
    A = np.array(a)[..., 3] > 127
    B = np.array(b)[..., 3] > 127
    u = (A | B).sum()
    return float((A & B).sum() / u) if u else 0.0


def pick(i: float) -> tuple[str, int]:
    """返回 (方法, 插几张)。"""
    if i >= 0.55:
        return "", 0
    if i >= 0.30:
        return "dissolve", 1
    return "flow", 2


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--group", default="")
    ap.add_argument("--fps", type=int, default=12)
    args = ap.parse_args()

    OUT.mkdir(parents=True, exist_ok=True)
    layout = json.loads(LAYOUT.read_text(encoding="utf-8"))
    report = {}

    for g in layout["groups"]:
        name = g["name"]
        if args.group and name != args.group:
            continue
        frames = []
        for i in range(len(g["frames"])):
            p = FR / f"{name}_{i}.png"
            if p.exists():
                frames.append(Image.open(p).convert("RGBA"))
        if len(frames) < 2:
            continue

        print(f"\n=== {name} ===")
        seq: list[Image.Image] = []
        holds: list[int] = []
        plan = []
        for i in range(len(frames) - 1):
            A, B = frames[i], frames[i + 1]
            v = iou(A, B)
            method, n = pick(v)
            hold_a = max(1, int(g["frames"][i].get("hold", 1)))
            seq.append(A)
            holds.append(hold_a)
            if n:
                mids = itp.interp_pair(A, B, n, method)
                for m in mids:
                    seq.append(m)
                    holds.append(1)
            plan.append({"from": i, "to": i + 1, "iou": round(v, 3),
                         "method": method or "none", "inserted": n})
            print(f"  {i}->{i+1}: IoU={v:.3f} → {method or '不补'}"
                  f"{f' 插 {n} 帧' if n else ''}")
        seq.append(frames[-1])
        holds.append(max(1, int(g["frames"][-1].get("hold", 1))))

        gif = OUT / f"interp_{name}.gif"
        itp.save_gif(seq, gif, hold=holds, fps=args.fps)
        print(f"  -> {gif.name}  ({len(seq)} 帧, 原 {len(frames)} 帧)")
        report[name] = {"plan": plan, "frames_in": len(frames),
                        "frames_out": len(seq), "gif": str(gif.relative_to(ROOT))}

    (OUT / "interp_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print("\n->", OUT)
    return 0


if __name__ == "__main__":
    sys.exit(main())
