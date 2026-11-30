"""清理游戏帧中的抠图残留（第二大连通块=文字/剑光碎片）。

保留最大连通块（角色主体），清除其余小连通块。
只处理用户 AI 帧来源的动画（run/jump/land/atk1/atk2/heavy1/heavy2）。
"""
import sys
from collections import deque
from pathlib import Path

import numpy as np
from PIL import Image

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = Path(__file__).resolve().parent.parent
FRAMES = ROOT / "art/characters/ori/frames"

TARGET = [("run", 8), ("jump", 3), ("land", 6), ("atk1", 6),
          ("atk2", 6), ("heavy1", 8), ("heavy2", 8)]


def clean_frame(p: Path) -> int:
    a = np.array(Image.open(p).convert("RGBA"))
    vis = a[..., 3] > 127
    h, w = vis.shape
    seen = np.zeros_like(vis)
    comps = []
    for y in range(h):
        for x in range(w):
            if vis[y, x] and not seen[y, x]:
                q = deque([(y, x)])
                seen[y, x] = True
                pts = []
                while q:
                    cy, cx = q.popleft()
                    pts.append((cy, cx))
                    for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1),
                                   (1, 1), (-1, -1), (1, -1), (-1, 1)):
                        ny, nx = cy + dy, cx + dx
                        if 0 <= ny < h and 0 <= nx < w and vis[ny, nx] \
                                and not seen[ny, nx]:
                            seen[ny, nx] = True
                            q.append((ny, nx))
                comps.append(pts)
    if len(comps) <= 1:
        return 0
    comps.sort(key=len, reverse=True)
    removed = 0
    for pts in comps[1:]:
        # 保留较大的第二块（可能是分离的剑/裙摆），只清真正的碎片
        if len(pts) < 60:
            for y, x in pts:
                a[y, x] = (0, 0, 0, 0)
            removed += 1
    if removed:
        Image.fromarray(a).save(p)
    return removed


def main():
    total = 0
    for anim, n in TARGET:
        for i in range(n):
            p = FRAMES / f"ori_{anim}_{i}.png"
            if not p.exists():
                continue
            r = clean_frame(p)
            if r:
                print(f"  {anim}_{i}: removed {r} fragments")
                total += r
    print(f"cleaned {total} fragments")


if __name__ == "__main__":
    main()
