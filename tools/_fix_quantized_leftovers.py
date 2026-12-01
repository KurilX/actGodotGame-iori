"""修复量化版残留帧（tscn 引用帧数 > 规格表格数时，补齐环节没覆盖旧文件）。

问题：v9 补齐循环用 `files = sorted(OUT.glob(...))` 判断已有帧数，但目录里
早就有旧的量化版帧（atk1_4/5 等），len(files) 已经等于 need，range 空转，
旧量化帧从未被更新 → 20 帧仍为 20 色量化版。

修法：对每个动画，取「色数最多（=去量化版）且索引最大」的帧作为定格源，
复制到所有后续索引。
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = Path(__file__).resolve().parent.parent
FR = ROOT / "art/characters/ori/frames"

# tscn 引用的帧数
NEED = {
    "idle": 8, "run": 8, "jump": 3, "land": 6, "dash": 4, "gain": 6,
    "atk1": 6, "atk2": 6, "atk3": 6, "atk4": 6,
    "heavy1": 8, "heavy2": 8, "heavy3": 8,
}


def color_count(p: Path) -> int:
    a = np.array(Image.open(p).convert("RGBA"))
    vis = a[..., 3] > 0
    if not vis.any():
        return 0
    return len(np.unique(a[..., :3][vis].reshape(-1, 3), axis=0))


def main():
    fixed = 0
    for anim, need in NEED.items():
        files = {}
        for k in range(need):
            p = FR / f"ori_{anim}_{k}.png"
            if p.exists():
                files[k] = color_count(p)
        if not files:
            continue
        # 找色数最多（去量化版）的最高索引作为定格源
        rich = {k: v for k, v in files.items() if v > 100}
        if not rich:
            print(f"{anim}: 没有去量化版帧，跳过")
            continue
        src_idx = max(rich)
        src = FR / f"ori_{anim}_{src_idx}.png"
        for k in range(src_idx + 1, need):
            dst = FR / f"ori_{anim}_{k}.png"
            Image.open(src).save(dst)
            fixed += 1
            print(f"  {anim}_{k} <- {anim}_{src_idx}（去量化版定格）")
        # 若定格源之前的帧仍是低色数（量化残留），也重报一下
        low = [k for k, v in files.items() if v <= 100 and k < src_idx]
        if low:
            print(f"  ⚠️ {anim} 低色数帧 {low}（需从源重新切）")
    print(f"\n修复 {fixed} 帧")


if __name__ == "__main__":
    main()
