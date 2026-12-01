"""抠图 v9：**去掉调色板量化**，保留原图颜色。

用户结论（已定量证实）：原图是干净的抗锯齿色块（头发区通道标准差仅 1.3），
噪点完全由"量化到 28 色板"引入——板里没有这个发色（最近板色差 43），
且最近两个候选只差 5.8，原图 ±3 的抖动就能让每个像素独立翻转，
同一块纯色被撕成紫/灰蓝随机棋子格。

既然出图质量本身已保证风格一致，本管线**不再量化**，只做：
1. 边缘泛洪抠背景（人物不受贴边影响，标签靠连通块剔除）
2. 预乘 alpha 缩放（保留原色，避免黑边渗入）
3. bbox 底部中心对齐 (40, 78)
4. 同批统一 scale

支持三张规格表：
- 动画1（6x6）：行1 奔跑 / 行2 跳跃 / 行3 落地
- 动画2（4x4）：atk1/atk2/heavy1/heavy2
- 动画3（三段）：idle / dash / gain（用画面自带边框线定位格子）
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

BG_T = 22
EDGE_MARGIN = 6
TARGET_H = 48


# ---------------- 抠图 ----------------
def cutout_mask(cell_rgb):
    """边缘泛洪 → 前景最大连通块 → 返回 mask 与 bbox。"""
    h, w = cell_rgb.shape[:2]
    is_bg = (cell_rgb[..., 0] < BG_T) & (cell_rgb[..., 1] < BG_T) \
        & (cell_rgb[..., 2] < BG_T)
    bg = np.zeros((h, w), bool)
    q = deque()
    m = EDGE_MARGIN
    for x in range(m, w - m):
        for y in (m, h - 1 - m):
            if is_bg[y, x] and not bg[y, x]:
                bg[y, x] = True
                q.append((y, x))
    for y in range(m, h - m):
        for x in (m, w - 1 - m):
            if is_bg[y, x] and not bg[y, x]:
                bg[y, x] = True
                q.append((y, x))
    while q:
        cy, cx = q.popleft()
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            ny, nx = cy + dy, cx + dx
            if 0 <= ny < h and 0 <= nx < w and not bg[ny, nx] and is_bg[ny, nx]:
                bg[ny, nx] = True
                q.append((ny, nx))
    fg = ~bg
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
    if len(best) < 400:
        return None, None
    mask = np.zeros((h, w), bool)
    for y, x in best:
        mask[y, x] = True
    ys = [p[0] for p in best]
    xs = [p[1] for p in best]
    return mask, (min(ys), max(ys), min(xs), max(xs))


def premultiplied_resize(rgb, mask, sw, sh):
    """预乘 alpha 缩放：只平均人物内部颜色，避免黑背景渗入造成暗边。"""
    f = rgb.astype(np.float32)
    a = mask.astype(np.float32)
    pm = f * a[..., None]
    pm_s = np.array(Image.fromarray(np.clip(pm, 0, 255).astype(np.uint8))
                    .resize((sw, sh), Image.BOX)).astype(np.float32)
    a_s = np.array(Image.fromarray((a * 255).astype(np.uint8))
                   .resize((sw, sh), Image.BOX)).astype(np.float32) / 255.0
    out = np.zeros((sh, sw, 3), np.float32)
    nz = a_s > 0.02
    out[nz] = pm_s[nz] / a_s[nz][:, None]
    return np.clip(out, 0, 255).astype(np.uint8), a_s


def build_frame(cell_rgb, scale):
    mask, bbox = cutout_mask(cell_rgb)
    if mask is None:
        return None
    y0, y1, x0, x1 = bbox
    rgb = cell_rgb[y0:y1 + 1, x0:x1 + 1]
    m = mask[y0:y1 + 1, x0:x1 + 1]
    bh, bw = rgb.shape[:2]
    sh = max(1, round(bh * scale))
    sw = max(1, round(bw * scale))
    small, a_s = premultiplied_resize(rgb, m, sw, sh)
    alpha = (a_s > 0.5).astype(np.uint8) * 255
    rgba = np.dstack([small, alpha])
    vy, vx = np.where(alpha > 0)
    if not len(vy):
        return None
    dx = int(round(40 - (vx.min() + vx.max()) / 2))
    dy = int(round(78 - vy.max()))
    frame = Image.new("RGBA", (80, 80), (0, 0, 0, 0))
    tmp = Image.new("RGBA", (240, 240), (0, 0, 0, 0))
    tmp.alpha_composite(Image.fromarray(rgba), (80, 80))
    frame.alpha_composite(tmp.crop((80 - dx, 80 - dy, 160 - dx, 160 - dy)))
    return frame


def emit(cell_rgb, scale, path: Path, label: str):
    fr = build_frame(cell_rgb, scale)
    if fr is None:
        print(f"  {label}: 失败")
        return False
    fr.save(path)
    fa = np.array(fr)
    fy, fx = np.where(fa[..., 3] > 0)
    cols = len(np.unique(fa[..., :3][fa[..., 3] > 0].reshape(-1, 3), axis=0))
    print(f"  {label}: w={fx.max()-fx.min()+1} h={fy.max()-fy.min()+1} "
          f"cx={(fx.min()+fx.max())/2:.0f} bot={fy.max()} 色数={cols}")
    return True


# ---------------- 网格批处理 ----------------
def run_grid(img_path, plans, tag, total_rows):
    im = Image.open(img_path).convert("RGB")
    w, h = im.size
    cols = max(n for _, n in plans.values())
    cw, ch = w // cols, h // total_rows
    for anim, (row, n) in plans.items():
        cells = [np.array(im.crop((c * cw, row * ch, (c + 1) * cw,
                                   (row + 1) * ch))) for c in range(n)]
        masks = [cutout_mask(c) for c in cells]
        hs = [m[1][1] - m[1][0] + 1 for m in masks if m[0] is not None]
        if not hs:
            print(f"{tag}/{anim}: 无有效主体")
            continue
        scale = TARGET_H / statistics.median(hs)
        print(f"{tag}/{anim}: 主体高 {hs} 中位 {statistics.median(hs)} scale={scale:.4f}")
        for idx, cell in enumerate(cells):
            emit(cell, scale, OUT / f"ori_{anim}_{idx}.png", f"{anim}_{idx}")


def detect_border_lines(a, y0, y1):
    """用列灰度中位+标准差找画面自带的暗色边框线。"""
    band = a[y0:y1].astype(np.int32)
    gray = band.mean(axis=2)
    colmed = np.median(gray, axis=0)
    colstd = np.std(gray, axis=0)
    cols = [x for x in range(a.shape[1])
            if 33 < colmed[x] < 60 and colstd[x] < 15]
    groups = []
    for x in cols:
        if groups and x - groups[-1][-1] <= 2:
            groups[-1].append(x)
        else:
            groups.append([x])
    return [g[0] for g in groups if len(g) >= 3]


def run_segmented(img_path, segs, tag):
    """动画3：三段布局，用边框线定位每格。"""
    im = Image.open(img_path).convert("RGB")
    a = np.array(im)
    for anim, (y0, y1, want) in segs.items():
        lines = detect_border_lines(a, y0, y1)
        # 用相邻边框线之间的区间做内容区，不足 want 格时按最大空隙补切
        spans = [(lines[i] + 8, lines[i + 1] - 4) for i in range(len(lines) - 1)]
        spans = [s for s in spans if s[1] - s[0] > 80]
        print(f"{tag}/{anim}: 边框线 {lines} → 内容区 {len(spans)} 段")
        if len(spans) < want:
            print(f"  ⚠️ 检测到 {len(spans)} 段，期望 {want}，改用等分")
            cw = a.shape[1] // want
            spans = [(c * cw, (c + 1) * cw - 1) for c in range(want)]
        spans = spans[:want]
        cells = [np.array(im.crop((x0, y0, x1 + 1, y1))) for (x0, x1) in spans]
        masks = [cutout_mask(c) for c in cells]
        hs = [m[1][1] - m[1][0] + 1 for m in masks if m[0] is not None]
        if not hs:
            continue
        scale = TARGET_H / statistics.median(hs)
        print(f"  主体高 {hs} 中位 {statistics.median(hs)} scale={scale:.4f}")
        for idx, cell in enumerate(cells):
            emit(cell, scale, OUT / f"ori_{anim}_{idx}.png", f"{anim}_{idx}")


def main():
    # 动画1：奔跑 / 跳跃 / 落地
    run_grid(ROOT / "docs/refs/ai/动画1.png",
             {"run": (1, 6), "jump": (2, 6), "land": (3, 6)}, "动画1", 6)
    for dst, src in ((0, 0), (1, 2), (2, 4)):
        p = OUT / f"ori_jump_{src}.png"
        if p.exists():
            Image.open(p).save(OUT / f"ori_jump_{dst}.png")
    if (OUT / "ori_run_0.png").exists():
        Image.open(OUT / "ori_run_0.png").save(OUT / "ori_run_6.png")
        Image.open(OUT / "ori_run_1.png").save(OUT / "ori_run_7.png")
    print("jump_0<-格1 jump_1<-格3 jump_2<-格5；run_6/7 循环衔接")

    # 动画2：攻击
    run_grid(ROOT / "docs/refs/ai/动画2.png",
             {"atk1": (0, 4), "atk2": (1, 4),
              "heavy1": (2, 4), "heavy2": (3, 4)}, "动画2", 4)
    for dst, src in (("atk3", "atk1"), ("atk4", "atk2"), ("heavy3", "heavy1")):
        need = 6 if dst.startswith("atk") else 8
        for k in range(need):
            s = OUT / f"ori_{src}_{k}.png"
            if s.exists():
                Image.open(s).save(OUT / f"ori_{dst}_{k}.png")
    # tscn 引用数补齐（末帧定格）
    for anim, need in (("atk1", 6), ("atk2", 6), ("heavy1", 8), ("heavy2", 8)):
        files = sorted(OUT.glob(f"ori_{anim}_*.png"))
        for k in range(len(files), need):
            Image.open(files[-1]).save(OUT / f"ori_{anim}_{k}.png")

    # 动画3：待机 / 闪避 / 拾取
    run_segmented(ROOT / "docs/refs/ai/动画3.png",
                  {"idle": (170, 760, 7),
                   "dash": (1030, 1620, 4),
                   "gain": (1810, 2400, 6)}, "动画3")
    # idle tscn 引用 8 帧
    if (OUT / "ori_idle_0.png").exists():
        Image.open(OUT / "ori_idle_0.png").save(OUT / "ori_idle_7.png")
        print("idle_7 <- idle_0（循环衔接）")


if __name__ == "__main__":
    main()
