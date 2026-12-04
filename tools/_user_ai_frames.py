"""用户网页版 Seedream 5.5 生成的动画切帧接入（动画1/动画2.png）。

动画1（2496x1664，6 列 x 6 行网格，带标签行）：基础动作
  行1 行走01-06 → run 0-5
  行2 奔跑01-06 → run 6-7 + 备用
  行3 跳跃01-06 → jump
  行4 落地01-06 → land
  行5 硬直01-12（占 2 行）
动画2（1776x2368，4 列 x 4 大格）：攻击动作
  01 轻攻击四连（8 姿势：起势/上步/横挥/追击/回旋斩/闪身/连斩/收势）→ atk1
  02 重攻击三连（8 姿势：起势/重劈/横扫/旋身/上挑/空下斩/收剑/硬直）→ heavy1

切帧 → 抠底 → 主体裁切 → 缩 48 → 量化 → 80x80 帧。
用户已确认漂移不明显，直接接入试用。
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "art/characters/ori/frames_user_ai"
OUT.mkdir(exist_ok=True)

sys.path.insert(0, str(ROOT / "artqa"))
from artqa.palette import load_palette  # noqa: E402
from artqa.config import repo_path  # noqa: E402

PAL = load_palette(repo_path("art/palette.gpl"), repo_path("art/palette.hex.txt"))
pal_colors = [tuple(int(v) for v in c) for c in PAL.colors]
INK = (18, 20, 42)


def nearest(c):
    return min(pal_colors, key=lambda q: sum((q[i] - c[i]) ** 2 for i in range(3)))


def cell_to_frame(cell, skip_top_ratio=0.16):
    """黑底 → 透明，标签清除（保留最大连通块=角色），缩到 48px 高，
    量化，贴 80x80 帧。"""
    a = np.array(cell.convert("RGB"))
    h = a.shape[0]
    # 标签文字区（格子顶部 skip_top_ratio）：清成黑底
    top_n = int(h * skip_top_ratio)
    a[:top_n] = (0, 0, 0)
    # 底部字幕区（格子底部 8%）：清成黑底
    bot_n = int(h * 0.08)
    a[h - bot_n:] = (0, 0, 0)
    # 黑底 → 透明（立绘背景纯黑）
    bg = (a[..., 0] < 40) & (a[..., 1] < 40) & (a[..., 2] < 50)
    rgba = np.dstack([a, np.where(bg, 0, 255).astype(np.uint8)])
    cim = Image.fromarray(rgba)
    vis = rgba[..., 3] > 127
    if not vis.any():
        return None
    # 保留最大连通块（角色），清除文字残影等小分离块
    from collections import deque
    hh, ww = vis.shape
    seen = np.zeros_like(vis)
    best_pts = []
    for y in range(hh):
        for x in range(ww):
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
                        if 0 <= ny < hh and 0 <= nx < ww and vis[ny, nx] \
                                and not seen[ny, nx]:
                            seen[ny, nx] = True
                            q.append((ny, nx))
                if len(pts) > len(best_pts):
                    best_pts = pts
    aa = np.array(cim)
    keep = np.zeros_like(vis)
    for y, x in best_pts:
        keep[y, x] = True
    aa[~keep] = (0, 0, 0, 0)
    cim = Image.fromarray(aa)
    vis = aa[..., 3] > 127
    ys, xs = np.where(vis)
    cim = Image.fromarray(rgba)
    vis = rgba[..., 3] > 127
    if not vis.any():
        return None
    ys, xs = np.where(vis)
    crop = cim.crop((xs.min(), ys.min(), xs.max() + 1, ys.max() + 1))
    # 高缩到 48（NEAREST 保像素硬边）
    h48 = 48
    w48 = max(1, round(crop.width * h48 / crop.height))
    small = crop.resize((w48, h48), Image.NEAREST)
    sa = np.array(small).copy()
    for yy in range(sa.shape[0]):
        for xx in range(sa.shape[1]):
            r, g, b, al = sa[yy, xx]
            if al < 128:
                sa[yy, xx] = (0, 0, 0, 0)
                continue
            if r < 40 and g < 40 and b < 40:
                sa[yy, xx] = (*INK, 255)
                continue
            sa[yy, xx] = (*nearest((int(r), int(g), int(b))), 255)
    fr = Image.fromarray(sa)
    frame = Image.new("RGBA", (80, 80), (0, 0, 0, 0))
    frame.alpha_composite(fr, ((80 - fr.width) // 2, 78 - fr.height + 1))
    return frame


def main():
    # ── 动画1：基础动作 ──
    im = Image.open(ROOT / "docs/refs/ai/动画1.png")
    w, h = im.size
    cw, ch = w // 6, h // 6
    # 行1 行走 → run 0-5（行走 6 帧）
    # 行2 奔跑 → run 用奔跑帧替换（奔跑 6 帧更符合"跑"）
    # 决策：行走01-06 → idle 辅助或 walk；奔跑01-06 → run
    # 游戏只有 run——用奔跑 6 帧
    # 行3 跳跃 → jump（游戏 jump 3 帧：取 1/3/5 或全部缩成 3）
    # 行4 落地 → land（游戏 land 6 帧：直接 6 帧）
    # 行5+6 硬直 12 帧 → 可做 hurt/stun（游戏暂无 hurt 动画，存备用）
    plans = {
        "run": [(1, c) for c in range(6)],        # 奔跑01-06
        "walk": [(0, c) for c in range(6)],       # 行走01-06（备用）
        "jump": [(2, c) for c in range(6)],       # 跳跃01-06（游戏 jump 3 帧，先全存）
        "land": [(3, c) for c in range(6)],       # 落地01-06
        "stun": [(4, c) for c in range(6)] + [(5, c) for c in range(6)],  # 硬直12
    }
    count = 0
    for anim, cells in plans.items():
        for idx, (row, col) in enumerate(cells):
            cell = im.crop((col * cw, row * ch, (col + 1) * cw, (row + 1) * ch))
            fr = cell_to_frame(cell)
            if fr is None:
                print(f"  {anim}_{idx}: empty")
                continue
            fr.save(OUT / f"ori_{anim}_{idx}.png")
            count += 1

    # ── 动画2：攻击 ──
    im2 = Image.open(ROOT / "docs/refs/ai/动画2.png")
    w2, h2 = im2.size
    cw2, ch2 = w2 // 4, h2 // 4
    # 01 轻攻击四连（8 姿势在 4x2 布局：上排 1-4，下排 5-8）
    # → 游戏 atk1-4 各 6 帧。8 姿势映射：
    #   起势→atk1_0, 上步→atk1_1, 横挥→atk1_2, 追击→atk1_3,
    #   回旋斩→atk2_0, 闪身→atk2_1, 连斩→atk2_2, 收势→atk2_3
    # 02 重攻击三连（8 姿势）→ heavy1-3：
    #   起势→heavy1_0, 重劈→heavy1_1, 横扫→heavy1_2, 旋身→heavy1_3,
    #   上挑→heavy2_0, 空下斩→heavy2_1, 收剑→heavy2_2, 硬直→heavy2_3
    atk_map = {
        "atk1": [(0, 0), (0, 1), (0, 2), (0, 3)],
        "atk2": [(1, 0), (1, 1), (1, 2), (1, 3)],
        "heavy1": [(2, 0), (2, 1), (2, 2), (2, 3)],
        "heavy2": [(3, 0), (3, 1), (3, 2), (3, 3)],
    }
    for anim, cells in atk_map.items():
        for idx, (row, col) in enumerate(cells):
            cell = im2.crop((col * cw2, row * ch2,
                             (col + 1) * cw2, (row + 1) * ch2))
            fr = cell_to_frame(cell)
            if fr is None:
                print(f"  {anim}_{idx}: empty")
                continue
            fr.save(OUT / f"ori_{anim}_{idx}.png")
            count += 1

    print(f"total: {count} frames → {OUT}")


if __name__ == "__main__":
    main()
