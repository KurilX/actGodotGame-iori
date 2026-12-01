"""修复其余动画的帧缺陷（jump/land 未居中、heavy1/2 尾部混入旧骨骼帧）。

发现（与 run_6/7 同源）：
- jump_0/1/2 与 land 多数帧 cx≈50 而非 40：旧管线 `_user_ai_frames.py`
  用 `(80 - fr.width) // 2` 按整帧居中，而非按人物 bbox 居中 → 系统偏移。
- land_1 cx=38 与其余 50 不一致：每帧独立居中导致的帧间抖动。
- heavy1_6/7、heavy2_6/7：w=31、cx=19 —— 旧骨骼合成帧残留（tscn 引用 8
  帧，但用户 AI 帧只有 6 帧有效）。

修法：
- jump/land 全部按 bbox 底部中心对齐 (40, 78) 重贴（大小不变，只对中）
- heavy1_6←heavy1_5、heavy1_7←heavy1_5（保持收招定格）
- heavy2_6←heavy2_5、heavy2_7←heavy2_5
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = Path(__file__).resolve().parent.parent
FR = ROOT / "art/characters/ori/frames"


def recenter(path: Path) -> bool:
    img = Image.open(path).convert("RGBA")
    a = np.array(img)
    vis = a[..., 3] > 127
    if not vis.any():
        return False
    ys, xs = np.where(vis)
    cx = (xs.min() + xs.max()) / 2
    bot = ys.max()
    dx = int(round(40 - cx))
    dy = int(round(78 - bot))
    if dx == 0 and dy == 0:
        return False
    out = Image.new("RGBA", (80, 80), (0, 0, 0, 0))
    tmp = Image.new("RGBA", (240, 240), (0, 0, 0, 0))
    tmp.alpha_composite(img, (80, 80))
    out.alpha_composite(tmp.crop((80 - dx, 80 - dy, 160 - dx, 160 - dy)))
    out.save(path)
    return True


def main():
    n = 0
    for anim, cnt in (("jump", 3), ("land", 6)):
        for i in range(cnt):
            p = FR / f"ori_{anim}_{i}.png"
            if p.exists() and recenter(p):
                n += 1
                a = np.array(Image.open(p))
                vis = a[..., 3] > 127
                ys, xs = np.where(vis)
                print(f"  {anim}_{i}: 已对中 -> cx={(xs.min()+xs.max())/2:.0f} "
                      f"bottom={ys.max()}")
    print(f"对中 {n} 帧")

    # heavy1/heavy2 尾部两帧：用最后一帧有效姿势定格
    for anim in ("heavy1", "heavy2"):
        src = FR / f"ori_{anim}_5.png"
        if not src.exists():
            print(f"  {anim}: 缺 5，跳过")
            continue
        img = Image.open(src)
        for dst in (6, 7):
            img.save(FR / f"ori_{anim}_{dst}.png")
        print(f"  {anim}_6/{anim}_7 <- {anim}_5（替换旧骨骼帧）")


if __name__ == "__main__":
    main()
