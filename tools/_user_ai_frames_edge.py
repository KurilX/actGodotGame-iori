"""按人物描边抠图（v5，替代固定矩形标签区清除）。

用户指出：跳帧头顶被截断。根因是旧管线用「清掉格子顶部 16% 矩形」来
去标签——但动画1 跳跃行的角色头顶/触角正好落在这条带里，被一起清掉。

用户建议：原图人物边缘本身有描边，按描边抠人物；标签/白边是另一回事。

v5 做法（边缘泛洪，完全不依赖固定矩形）：
1. 从格子四条边泛洪「接近纯黑」的像素 → 得到真正的背景
2. 未被泛洪到的非黑像素 = 前景（人物 + 标签 + 可能封闭空洞）
3. 取最大连通块 = 人物（标签是独立小块，自动丢弃）
4. 人物可能贴到格顶/格底也没关系——泛洪只走背景，不会切人物
5. 同批统一 scale，bbox 底部中心对齐 (40, 78)
"""
import statistics
import sys
from collections import deque
from pathlib import Path

import numpy as np
from PIL import Image

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "art/characters/ori/frames"
SRC1 = ROOT / "docs/refs/ai/动画1.png"
SRC2 = ROOT / "docs/refs/ai/动画2.png"

sys.path.insert(0, str(ROOT / "artqa"))
from artqa.palette import load_palette  # noqa: E402
from artqa.config import repo_path  # noqa: E402

PAL = load_palette(repo_path("art/palette.gpl"), repo_path("art/palette.hex.txt"))
pal_colors = [tuple(int(v) for v in c) for c in PAL.colors]
INK = (18, 20, 42)

BG_T = 22          # 背景黑阈值（含轻微噪点）
EDGE_MARGIN = 6    # 格子四边内缩，避免把格间缝隙当背景入口


def nearest(c):
    return min(pal_colors, key=lambda q: sum((q[i] - c[i]) ** 2 for i in range(3)))


def cutout_by_outline(cell_rgb: np.ndarray):
    """边缘泛洪抠人物，返回 (alpha_mask, bbox) ；失败返回 (None, None)。"""
    h, w = cell_rgb.shape[:2]
    is_bg_color = (cell_rgb[..., 0] < BG_T) & (cell_rgb[..., 1] < BG_T) \
        & (cell_rgb[..., 2] < BG_T)

    # 泛洪背景：从四边（内缩 EDGE_MARGIN）出发，只走「背景色」像素
    bg = np.zeros((h, w), bool)
    q = deque()
    m = EDGE_MARGIN
    for x in range(m, w - m):
        for y in (m, h - 1 - m):
            if is_bg_color[y, x] and not bg[y, x]:
                bg[y, x] = True
                q.append((y, x))
    for y in range(m, h - m):
        for x in (m, w - 1 - m):
            if is_bg_color[y, x] and not bg[y, x]:
                bg[y, x] = True
                q.append((y, x))
    while q:
        cy, cx = q.popleft()
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            ny, nx = cy + dy, cx + dx
            if 0 <= ny < h and 0 <= nx < w and not bg[ny, nx] and is_bg_color[ny, nx]:
                bg[ny, nx] = True
                q.append((ny, nx))

    fg = ~bg          # 前景 = 不是背景（人物 + 标签 + 封闭空洞）
    # 最大连通块
    seen = np.zeros_like(fg)
    best = []
    for y in range(h):
        for x in range(w):
            if fg[y, x] and not seen[y, x]:
                pts = []
                dq = deque([(y, x)])
                seen[y, x] = True
                while dq:
                    cy, cx = dq.popleft()
                    pts.append((cy, cx))
                    for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1),
                                   (1, 1), (-1, -1), (1, -1), (-1, 1)):
                        ny, nx = cy + dy, cx + dx
                        if 0 <= ny < h and 0 <= nx < w \
                                and fg[ny, nx] and not seen[ny, nx]:
                            seen[ny, nx] = True
                            dq.append((ny, nx))
                if len(pts) > len(best):
                    best = pts
    if len(best) < 500:
        return None, None
    mask = np.zeros((h, w), bool)
    for y, x in best:
        mask[y, x] = True
    ys = [p[0] for p in best]
    xs = [p[1] for p in best]
    return mask, (min(ys), max(ys), min(xs), max(xs))


def build_cell(img: Image.Image, row, col, cw, ch):
    cell = np.array(img.crop((col * cw, row * ch, (col + 1) * cw, (row + 1) * ch))
                    .convert("RGB"))
    mask, bbox = cutout_by_outline(cell)
    if mask is None:
        return None
    return {"cell": cell, "mask": mask, "bbox": bbox}


def emit(item, scale, path: Path, report: str):
    y0, y1, x0, x1 = item["bbox"]
    cell = item["cell"]
    mask = item["mask"]
    # 只保留 mask 内像素，透明其余
    rgba = np.dstack([cell, np.where(mask, 255, 0).astype(np.uint8)])
    sub = rgba[y0:y1 + 1, x0:x1 + 1]
    body = Image.fromarray(sub)
    bw, bh = body.size
    sw, sh = max(1, round(bw * scale)), max(1, round(bh * scale))
    small = np.array(body.resize((sw, sh), Image.NEAREST))
    bg = (small[..., 0] < BG_T) & (small[..., 1] < BG_T) & (small[..., 2] < BG_T)
    small[..., 3] = np.where(bg, 0, small[..., 3])
    for yy in range(small.shape[0]):
        for xx in range(small.shape[1]):
            r, g, b, al = small[yy, xx]
            if al < 128:
                small[yy, xx] = (0, 0, 0, 0)
                continue
            if r < 40 and g < 40 and b < 40:
                small[yy, xx] = (*INK, 255)
                continue
            small[yy, xx] = (*nearest((int(r), int(g), int(b))), 255)
    simg = Image.fromarray(small)
    vy, vx = np.where(small[..., 3] > 127)
    dx = int(round(40 - (vx.min() + vx.max()) / 2))
    dy = int(round(78 - vy.max()))
    frame = Image.new("RGBA", (80, 80), (0, 0, 0, 0))
    tmp = Image.new("RGBA", (240, 240), (0, 0, 0, 0))
    tmp.alpha_composite(simg, (80, 80))
    frame.alpha_composite(tmp.crop((80 - dx, 80 - dy, 160 - dx, 160 - dy)))
    frame.save(path)
    fa = np.array(frame)
    fy, fx = np.where(fa[..., 3] > 127)
    print(f"  {report}: w={fx.max()-fx.min()+1} h={fy.max()-fy.min()+1} "
          f"cx={(fx.min()+fx.max())/2:.0f} bottom={fy.max()}")


def main():
    # ── 动画1：行0 行走 / 行1 奔跑 / 行2 跳跃 / 行3 落地 ──
    im1 = Image.open(SRC1).convert("RGB")
    w1, h1 = im1.size
    cw1, ch1 = w1 // 6, h1 // 6
    plan1 = {
        "run": (1, 6),
        "jump": (2, 6),
        "land": (3, 6),
    }
    for anim, (row, n) in plan1.items():
        items = []
        for col in range(n):
            it = build_cell(im1, row, col, cw1, ch1)
            if it:
                items.append(it)
        hs = [it["bbox"][1] - it["bbox"][0] + 1 for it in items]
        scale = 48.0 / statistics.median(hs)
        print(f"{anim}: 人物高 {hs} 中位 {statistics.median(hs)} scale={scale:.4f}")
        for idx, it in enumerate(items):
            emit(it, scale, OUT / f"ori_{anim}_{idx}.png", f"{anim}_{idx}")

    # jump 游戏只用 3 帧（0/2/4），取第 1/3/5 格的姿势
    for dst, src in ((0, 0), (1, 2), (2, 4)):
        p = OUT / f"ori_jump_{src}.png"
        if p.exists():
            Image.open(p).save(OUT / f"ori_jump_{dst}.png")
    print("jump 映射: jump_0<-格1, jump_1<-格3, jump_2<-格5")

    # run tscn 引用 8 帧，后两帧循环
    if (OUT / "ori_run_0.png").exists():
        Image.open(OUT / "ori_run_0.png").save(OUT / "ori_run_6.png")
        Image.open(OUT / "ori_run_1.png").save(OUT / "ori_run_7.png")
        print("run_6 <- run_0, run_7 <- run_1")

    # ── 动画2：攻击 4 行 x 4 列 ──
    im2 = Image.open(SRC2).convert("RGB")
    w2, h2 = im2.size
    cw2, ch2 = w2 // 4, h2 // 4
    atk_rows = {"atk1": 0, "atk2": 1, "heavy1": 2, "heavy2": 3}
    for anim, row in atk_rows.items():
        items = []
        for col in range(4):
            it = build_cell(im2, row, col, cw2, ch2)
            if it:
                items.append(it)
        if not items:
            print(f"{anim}: 无有效格")
            continue
        # 攻击批统一 scale（用动画2 自身中位高）
        hs = [it["bbox"][1] - it["bbox"][0] + 1 for it in items]
        scale = 48.0 / statistics.median(hs)
        print(f"{anim}: 高 {hs} scale={scale:.4f}")
        for idx, it in enumerate(items):
            emit(it, scale, OUT / f"ori_{anim}_{idx}.png", f"{anim}_{idx}")
        # 补齐 tscn 引用的 6/8 帧：用最后一帧定格
        need = 6 if anim in ("atk1", "atk2") else 8
        last = OUT / f"ori_{anim}_{len(items)-1}.png"
        for k in range(len(items), need):
            Image.open(last).save(OUT / f"ori_{anim}_{k}.png")
        # atk3/atk4 复用 atk1/atk2
        if anim in ("atk1", "atk2"):
            dst = "atk3" if anim == "atk1" else "atk4"
            for k in range(6):
                Image.open(OUT / f"ori_{anim}_{k}.png").save(
                    OUT / f"ori_{dst}_{k}.png")
            print(f"{dst} <- {anim}")
        if anim == "heavy1":
            for k in range(8):
                Image.open(OUT / f"ori_heavy1_{k}.png").save(
                    OUT / f"ori_heavy3_{k}.png")
            print("heavy3 <- heavy1")


if __name__ == "__main__":
    main()
