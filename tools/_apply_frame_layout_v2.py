"""按 frame_layout.json 应用缩放+偏移，回写游戏帧。

布局由 tools/frame_align_workbench.html（配套 tools/layout_server.py）
产出，固定路径 docs/refs/ai/frame_layout.json。

每条记录语义：以 (CX=40, FOOT=78) 为锚点，把帧内容缩放 scale 倍后，
整体平移 (offsetX, offsetY) 像素。

用法：
    python tools/_apply_frame_layout_v2.py
    python tools/_apply_frame_layout_v2.py --dry-run
"""
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
LAYOUT = ROOT / "docs/refs/ai/frame_layout.json"
SRC_DIRS = [
    ROOT / "art/characters/ori/frames",            # 游戏正在用的（已切好的）
]
CX, FOOT, GRID = 40, 78, 80


def apply_one(src: Image.Image, scale: float, off_x: int, off_y: int) -> Image.Image:
    src = src.convert("RGBA")
    if abs(scale - 1.0) > 1e-6:
        w = max(1, round(GRID * scale))
        h = max(1, round(GRID * scale))
        scaled = src.resize((w, h), Image.NEAREST)
    else:
        scaled = src
        w, h = scaled.size
    out = Image.new("RGBA", (GRID, GRID), (0, 0, 0, 0))
    # 缩放锚点 (CX, FOOT) 在缩放后图上的位置
    ax = (CX + off_x) - CX * scale
    ay = (FOOT + off_y) - FOOT * scale
    out.alpha_composite(scaled, (int(round(ax)), int(round(ay))))
    return out


def main():
    dry = "--dry-run" in sys.argv
    if not LAYOUT.exists():
        print(f"布局文件不存在: {LAYOUT}")
        print("请先在 http://127.0.0.1:8777/ 工作台里调整并点「保存到文件」")
        return 1
    data = json.loads(LAYOUT.read_text(encoding="utf-8"))
    anchor = data.get("anchor") or {}
    if anchor.get("frame"):
        print(f"锚点帧: {anchor.get('anim')}/{anchor.get('frame')}")

    total = 0
    for anim, items in data.items():
        if anim == "anchor" or not isinstance(items, list):
            continue
        for it in items:
            name = it.get("frame")
            if not name:
                continue
            src = None
            for d in SRC_DIRS:
                p = d / name
                if p.exists():
                    src = p
                    break
            if src is None:
                print(f"  跳过 {name}: 源文件缺失")
                continue
            scale = float(it.get("scale", 1.0))
            ox = int(it.get("offsetX", 0))
            oy = int(it.get("offsetY", 0))
            if abs(scale - 1.0) < 1e-6 and ox == 0 and oy == 0:
                continue
            img = Image.open(src)
            out = apply_one(img, scale, ox, oy)
            if not dry:
                out.save(src)
            a = np.array(out)
            vis = a[..., 3] > 127
            if vis.any():
                ys, xs = np.where(vis)
                print(f"  {name}: scale={scale:.3f} off=({ox},{oy}) -> "
                      f"cx={(xs.min()+xs.max())/2:.1f} bottom={ys.max()} "
                      f"h={ys.max()-ys.min()+1}")
            total += 1
    tag = "（试运行，未写盘）" if dry else ""
    print(f"applied {total} frames{tag}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
