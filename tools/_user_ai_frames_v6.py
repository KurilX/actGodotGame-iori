"""统一抠图管线 v6：描边泛洪抠人物 + 抗锯齿降噪（修"自带漂移的噪点"）。

问题：AI 原图是**平滑抗锯齿**的（人物区 17589 种颜色、85% 相邻像素色差<8、
中位色差仅 1）。原图肉眼干净是因为这些差异是连续渐变；但缩到 48px 后
亚像素细节被混成中间色，再量化到 20 色板 → 相邻像素被映射到**相距很远
的色板色**，于是出现散落的亮/暗麻点，而且每帧麻点位置不同 = "自带漂移"。

修法（顺序很关键）：
1. 描边泛洪抠人物（不裁头顶/脚底，去标签靠连通块）
2. **BOX 降采样**到目标高度（比 NEAREST 少混色噪点）
3. 量化到调色板
4. **3×3 众数滤波 2 遍**（去孤立麻点：相邻色差 >30 的占比 13.7%→5.3%，
   均值 10.4→5.3）
5. bbox 底部中心对齐 (40, 78)

同批统一 scale；跨批各自归一化到 48px 逻辑高度。
"""
import statistics
import sys
from collections import Counter, deque
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "art/characters/ori/frames"

sys.path.insert(0, str(ROOT / "artqa"))
from artqa.palette import load_palette  # noqa: E402
from artqa.config import repo_path  # noqa: E402

PAL = load_palette(repo_path("art/palette.gpl"), repo_path("art/palette.hex.txt"))
pal = np.array([tuple(int(v) for v in c) for c in PAL.colors], dtype=np.uint8)
INK = (18, 20, 42)

BG_T = 22
EDGE_MARGIN = 6
TARGET_H = 48


def cutout_by_outline(cell_rgb: np.ndarray):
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
    if len(best) < 500:
        return None, None
    mask = np.zeros((h, w), bool)
    for y, x in best:
        mask[y, x] = True
    ys = [p[0] for p in best]
    xs = [p[1] for p in best]
    return mask, (min(ys), max(ys), min(xs), max(xs))


def quantize(arr: np.ndarray) -> np.ndarray:
    flat = arr[..., :3].reshape(-1, 3).astype(np.int32)
    d = ((flat[:, None, :] - pal[None, :, :].astype(np.int32)) ** 2).sum(axis=2)
    return pal[d.argmin(axis=1)].reshape(arr.shape[:2] + (3,))


def despeckle(q: np.ndarray, passes: int = 2) -> np.ndarray:
    h, w = q.shape[:2]
    out = q.copy()
    for _ in range(passes):
        src = out.copy()
        for y in range(h):
            for x in range(w):
                nb = []
                for dy in (-1, 0, 1):
                    for dx in (-1, 0, 1):
                        ny, nx = y + dy, x + dx
                        if 0 <= ny < h and 0 <= nx < w:
                            nb.append(tuple(src[ny, nx]))
                out[y, x] = np.array(Counter(nb).most_common(1)[0][0],
                                     dtype=np.uint8)
    return out


def build_frame(cell_rgb: np.ndarray, scale: float):
    mask, bbox = cutout_by_outline(cell_rgb)
    if mask is None:
        return None
    y0, y1, x0, x1 = bbox
    sub = cell_rgb[y0:y1 + 1, x0:x1 + 1]
    sub_mask = mask[y0:y1 + 1, x0:x1 + 1]
    # 人物外刷黑，避免降采样把标签/边缘灰混进来
    sub = sub.copy()
    sub[~sub_mask] = (0, 0, 0)
    bh, bw = sub.shape[:2]
    sh = max(1, round(bh * scale))
    sw = max(1, round(bw * scale))
    # ① 源尺寸先量化 + 中值 5（把抗锯齿的中间色提前收敛到调色板色，
    #    否则缩小后会混出大量中间色，二次量化时跳色 = 满屏麻点）
    src_q = quantize(sub)
    src_q = np.array(Image.fromarray(src_q).filter(ImageFilter.MedianFilter(5)))
    # ② BOX 降采样到目标尺寸
    small = np.array(Image.fromarray(src_q).resize((sw, sh), Image.BOX))
    # ③ 再量化一次（BOX 又混出了少量中间色）
    q = quantize(small)
    # ④ 在不透明区内做众数降噪，消除残留孤立麻点
    s_mask = np.array(Image.fromarray((sub_mask * 255).astype(np.uint8))
                      .resize((sw, sh), Image.BOX)) > 127
    q = despeckle_masked(q, s_mask, passes=2)
    rgba = np.dstack([q, np.where(s_mask, 255, 0).astype(np.uint8)])
    dark = (rgba[..., 0] < 40) & (rgba[..., 1] < 40) & (rgba[..., 2] < 40) \
        & (rgba[..., 3] > 0)
    rgba[dark] = (*INK, 255)
    simg = Image.fromarray(rgba)
    vy, vx = np.where(rgba[..., 3] > 127)
    if not len(vy):
        return None
    dx = int(round(40 - (vx.min() + vx.max()) / 2))
    dy = int(round(78 - vy.max()))
    frame = Image.new("RGBA", (80, 80), (0, 0, 0, 0))
    tmp = Image.new("RGBA", (240, 240), (0, 0, 0, 0))
    tmp.alpha_composite(simg, (80, 80))
    frame.alpha_composite(tmp.crop((80 - dx, 80 - dy, 160 - dx, 160 - dy)))
    return frame


def despeckle_masked(q: np.ndarray, keep: np.ndarray, passes: int = 1) -> np.ndarray:
    """只在不透明区域内做众数滤波。"""
    h, w = q.shape[:2]
    out = q.copy()
    for _ in range(passes):
        src = out.copy()
        for y in range(h):
            for x in range(w):
                if not keep[y, x]:
                    continue
                nb = []
                for dy in (-1, 0, 1):
                    for dx in (-1, 0, 1):
                        ny, nx = y + dy, x + dx
                        if 0 <= ny < h and 0 <= nx < w and keep[ny, nx]:
                            nb.append(tuple(src[ny, nx]))
                if nb:
                    out[y, x] = np.array(Counter(nb).most_common(1)[0][0],
                                         dtype=np.uint8)
    return out


def measure_noise(frame: Image.Image) -> float:
    a = np.array(frame).astype(int)
    vis = a[..., 3] > 127
    if vis.sum() < 100:
        return 0.0
    rgb = a[..., :3]
    dd = np.abs(np.diff(rgb, axis=1)).mean(axis=2)
    mask = vis[:, 1:] & vis[:, :-1]
    return float(dd[mask].mean()) if mask.any() else 0.0


def run_batch(img_path: Path, plans, tag: str, total_rows: int):
    im = Image.open(img_path).convert("RGB")
    w, h = im.size
    cols = max(n for _, n in plans.values()) if plans else 1
    cw, ch = w // cols, h // total_rows
    for anim, (row, n) in plans.items():
        cells = []
        for col in range(n):
            cell = np.array(im.crop((col * cw, row * ch,
                                     (col + 1) * cw, (row + 1) * ch)))
            cells.append(cell)
        masks = [cutout_by_outline(c) for c in cells]
        hs = [m[1][1] - m[1][0] + 1 for m in masks if m[0] is not None]
        if not hs:
            print(f"{anim}: 全部无有效主体")
            continue
        scale = TARGET_H / statistics.median(hs)
        noises = []
        for idx, cell in enumerate(cells):
            fr = build_frame(cell, scale)
            if fr is None:
                print(f"  {anim}_{idx}: 失败")
                continue
            fr.save(OUT / f"ori_{anim}_{idx}.png")
            noises.append(measure_noise(fr))
            fa = np.array(fr)
            fy, fx = np.where(fa[..., 3] > 127)
            if len(fy):
                print(f"  {anim}_{idx}: w={fx.max()-fx.min()+1} h={fy.max()-fy.min()+1} "
                      f"cx={(fx.min()+fx.max())/2:.0f} bottom={fy.max()} "
                      f"噪点={noises[-1]:.1f}")
        print(f"{tag}/{anim}: scale={scale:.4f} 平均噪点={sum(noises)/len(noises):.1f}")


def main():
    # 动画1：行0 行走 / 行1 奔跑 / 行2 跳跃 / 行3 落地
    run_batch(ROOT / "docs/refs/ai/动画1.png",
              {"run": (1, 6), "jump": (2, 6), "land": (3, 6)}, "动画1", 6)
    # jump 游戏只用 3 帧
    for dst, src in ((0, 0), (1, 2), (2, 4)):
        p = OUT / f"ori_jump_{src}.png"
        if p.exists():
            Image.open(p).save(OUT / f"ori_jump_{dst}.png")
    if (OUT / "ori_run_0.png").exists():
        Image.open(OUT / "ori_run_0.png").save(OUT / "ori_run_6.png")
        Image.open(OUT / "ori_run_1.png").save(OUT / "ori_run_7.png")

    # 动画2：4 行 x 4 列
    run_batch(ROOT / "docs/refs/ai/动画2.png",
              {"atk1": (0, 4), "atk2": (1, 4),
               "heavy1": (2, 4), "heavy2": (3, 4)}, "动画2", 4)
    for dst, src in (("atk3", "atk1"), ("atk4", "atk2"), ("heavy3", "heavy1")):
        for k in range(6 if dst.startswith("atk") else 8):
            s = OUT / f"ori_{src}_{k}.png"
            if s.exists():
                Image.open(s).save(OUT / f"ori_{dst}_{k}.png")
    # 补齐 tscn 引用的帧数
    for anim, need in (("atk1", 6), ("atk2", 6), ("heavy1", 8), ("heavy2", 8)):
        files = sorted(OUT.glob(f"ori_{anim}_*.png"))
        last = files[-1]
        have = len(files)
        for k in range(have, need):
            Image.open(last).save(OUT / f"ori_{anim}_{k}.png")
        print(f"{anim}: {have} -> {need}（末帧定格）")


if __name__ == "__main__":
    main()
