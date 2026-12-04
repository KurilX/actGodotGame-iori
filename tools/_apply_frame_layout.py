"""读取 frame_position_editor.html 导出的排版 JSON，按用户手动微调的
offset 回写游戏帧。

用法：
    python tools/_apply_frame_layout.py layout.json
    python tools/_apply_frame_layout.py layout.json --target frames_user_ai3

JSON 格式（编辑器「导出 JSON」产出）：
{
  "idle": [ {"frame": "ori_idle_0.png", "offsetX": -2, "offsetY": 0}, ... ],
  ...
}

offset 语义：与编辑器一致——把帧图像整体平移 (offsetX, offsetY) 像素。
管线动作：读源帧 → 平移 → 贴回 80x80 透明画布（越界裁掉）→ 覆写。
"""
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = Path(__file__).resolve().parent.parent


def apply_offset(img: Image.Image, dx: int, dy: int) -> Image.Image:
    """把 80x80 帧内容平移 dx/dy（越界部分裁掉），返回新 80x80 帧。"""
    out = Image.new("RGBA", (80, 80), (0, 0, 0, 0))
    tmp = Image.new("RGBA", (240, 240), (0, 0, 0, 0))
    tmp.alpha_composite(img.convert("RGBA"), (80, 80))
    out.alpha_composite(tmp.crop((80 - dx, 80 - dy, 160 - dx, 160 - dy)))
    return out


def main():
    args = sys.argv[1:]
    if not args:
        print("usage: _apply_frame_layout.py <layout.json> [--target frames_user_ai3]")
        sys.exit(1)
    layout_path = Path(args[0])
    target_name = "frames_user_ai3"
    if "--target" in args:
        target_name = args[args.index("--target") + 1]
    target = ROOT / "art/characters/ori" / target_name
    src = ROOT / "art/characters/ori/frames_user_ai3"

    data = json.loads(layout_path.read_text(encoding="utf-8"))
    anchor = data.get("anchor", {})
    if anchor.get("frame"):
        print(f"锚点帧: {anchor['anim']}/{anchor['frame']}（offset 已按此对齐）")
    n = 0
    for anim, items in data.items():
        if anim == "anchor":
            continue
        for it in items:
            fname = it["frame"]
            src_p = src / fname
            if not src_p.exists():
                src_p = target / fname
            if not src_p.exists():
                print(f"  跳过 {fname}: 源不存在")
                continue
            img = Image.open(src_p)
            dx, dy = int(it["offsetX"]), int(it["offsetY"])
            if dx == 0 and dy == 0:
                continue
            out = apply_offset(img, dx, dy)
            (target / fname).save(out)
            a = np.array(out)
            vis = a[..., 3] > 127
            if vis.any():
                ys, xs = np.where(vis)
                print(f"  {fname}: offset({dx},{dy}) -> cx={(xs.min()+xs.max())/2:.0f}, "
                      f"bottom={ys.max()}")
            n += 1
    print(f"applied {n} offsets -> {target}")


if __name__ == "__main__":
    main()
