"""修帧归一化 V2：按头部宽度归一（替代整身等比缩 48）。

问题：AI 每格画的角色高矮不一，"主体裁切→等比缩到高48"会把
蹲/跳帧放大、站帧缩小 → 身体宽度随帧波动 → 实机攻击变形。

锚定版实测：idle 身宽 26~42（差16），手绘版只有 2。
手绘版稳的原因：它按固定身高画，h 变化只来自动作（蹲/跳）。

归一化新基准：**头部宽度**（发球最宽横排）。
手绘版头部在所有帧恒定（头不参与动作缩放），AI 版头部每格大小
也不该变（锚定锁了头）。测每格的头宽 → 缩放系数 = 目标头宽 / 该格头宽
→ 等比缩放后头部尺寸恒定，身高变化就真实反映动作（蹲变矮是合理的）。

目标头宽：从基底立绘帧测（手绘 backup idle 的头宽 ≈ 20 逻辑px？）
实际取：锚定帧中头宽的中位数。
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "docs/refs/ai/poses_full"
OUT = ROOT / "art/characters/ori/frames_ark_full_v2"
FRAMES = ROOT / "art/characters/ori/frames"
GRID = 18

sys.path.insert(0, str(ROOT / "artqa"))
from artqa.palette import load_palette  # noqa: E402
from artqa.config import repo_path  # noqa: E402

PAL = load_palette(repo_path("art/palette.gpl"), repo_path("art/palette.hex.txt"))
pal_colors = [tuple(int(v) for v in c) for c in PAL.colors]
INK = (18, 20, 42)


def nearest(c):
    return min(pal_colors, key=lambda q: sum((q[i] - c[i]) ** 2 for i in range(3)))


def head_width(sprite: Image.Image) -> int | None:
    """测头部宽度：顶部 1/3 区域（头）的可见宽度。"""
    a = np.array(sprite.convert("RGBA"))
    vis = a[..., 3] > 127
    if not vis.any():
        return None
    ys, xs = np.where(vis)
    top = ys.min()
    band = vis[top:top + (ys.max() - ys.min()) // 3]
    cols = np.where(band.any(axis=0))[0]
    if not len(cols):
        return None
    return int(cols.max() - cols.min() + 1)


def torso_width(sprite: Image.Image) -> int:
    """测躯干宽：身高 55% 处的水平可见宽度（手绘基准 ~22px）。"""
    a = np.array(sprite.convert("RGBA"))
    vis = a[..., 3] > 127
    if not vis.any():
        return 0
    ys, xs = np.where(vis)
    top, bottom = ys.min(), ys.max()
    waist = top + int((bottom - top) * 0.55)
    row = vis[min(waist, bottom)]
    xs2 = np.where(row)[0]
    return int(xs2.max() - xs2.min() + 1) if len(xs2) else 0


def quantize(sa: np.ndarray) -> np.ndarray:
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
    return sa


BATCH_MAP = {
    "b1_idle": [("idle", 0), ("idle", 1), ("idle", 2), ("idle", 3),
                ("idle", 4), ("idle", 5), ("idle", 6), ("idle", 7),
                ("land", 5)],
    "b2_run": [("run", 0), ("run", 1), ("run", 2), ("run", 3),
               ("run", 4), ("run", 5), ("run", 6), ("run", 7),
               ("jump", 1)],
    "b3_atk12": [("atk1", 0), ("atk1", 1), ("atk1", 2), ("atk1", 3),
                 ("atk1", 4), ("atk1", 5), ("atk2", 0), ("atk2", 1),
                 ("atk2", 2)],
    "b4_atk23": [("atk2", 3), ("atk2", 4), ("atk2", 5), ("atk3", 0),
                 ("atk3", 1), ("atk3", 2), ("atk3", 3), ("atk3", 4),
                 ("atk3", 5)],
    "b5_atk4dash": [("atk4", 0), ("atk4", 1), ("atk4", 2), ("atk4", 3),
                    ("atk4", 4), ("atk4", 5), ("dash", 0), ("dash", 1),
                    ("dash", 2)],
    "b6_heavy1": [("heavy1", 0), ("heavy1", 1), ("heavy1", 2),
                  ("heavy1", 3), ("heavy1", 4), ("heavy1", 5),
                  ("heavy1", 6), ("heavy1", 7), ("land", 0)],
    "b7_heavy2": [("land", 1), ("heavy2", 0), ("heavy2", 1), ("heavy2", 2),
                  ("heavy2", 3), ("heavy2", 4), ("heavy2", 5),
                  ("heavy2", 6), ("heavy2", 7)],
    "b8_heavy3": [("heavy3", 0), ("heavy3", 1), ("heavy3", 2),
                  ("heavy3", 3), ("heavy3", 4), ("heavy3", 5),
                  ("heavy3", 6), ("heavy3", 7), ("land", 2)],
    "b9_misc": [("gain", 0), ("gain", 1), ("gain", 2), ("gain", 3),
                ("gain", 4), ("gain", 5), ("land", 3), ("land", 4),
                ("jump", 2)],
}


def main():
    OUT.mkdir(exist_ok=True)
    # 归一基准：**躯干宽**（身高 55% 处），目标 = 手绘版 idle 腰宽 ≈22px。
    # 手绘帧躯干宽逐帧稳定（idle 17~28 / heavy2 23~29），
    # AI 帧躯干宽忽胖忽瘦（idle 30~48 差18）—— 这是变形感的真正来源。
    # 全帧统一缩放：scale = TARGET_TORSO / 该帧躯干宽，钳制 0.55~1.1。
    cells = {}
    for batch, mapping in BATCH_MAP.items():
        raw = SRC / f"{batch}_raw.jpeg"
        if not raw.exists():
            continue
        im = Image.open(raw).convert("RGB")
        w, h = im.size
        w2, h2 = (w // GRID) * GRID, (h // GRID) * GRID
        x0, y0 = (w - w2) // 2, (h - h2) // 2
        cropped = im.crop((x0, y0, x0 + w2, y0 + h2))
        small = cropped.resize((w2 // GRID, h2 // GRID), Image.NEAREST)
        aligned = small.resize((w2, h2), Image.NEAREST)
        cw, ch = aligned.width // 3, aligned.height // 3
        for gi, (anim, idx) in enumerate(mapping):
            gx, gy = gi % 3, gi // 3
            cell = aligned.crop((gx * cw, gy * ch,
                                 (gx + 1) * cw, (gy + 1) * ch)).convert("RGBA")
            a = np.array(cell)
            bg = (a[..., 0] < 45) & (a[..., 1] < 45) & (a[..., 2] < 55)
            a[bg] = (0, 0, 0, 0)
            cim = Image.fromarray(a)
            aa = np.array(cim)
            vis = aa[..., 3] > 127
            if not vis.any():
                continue
            ys, xs = np.where(vis)
            crop = cim.crop((xs.min(), ys.min(), xs.max() + 1, ys.max() + 1))
            cells[(anim, idx)] = crop
    print("cells:", len(cells))

    TARGET_TORSO = 22.0
    swapped = 0
    for (anim, idx), crop in cells.items():
        tw = torso_width(crop)
        if tw <= 0:
            scale = 1.0
        else:
            scale = max(0.55, min(1.1, TARGET_TORSO / tw))
        new_w = max(1, round(crop.width * scale))
        new_h = max(1, round(crop.height * scale))
        if new_h > 62:
            k = 62 / new_h
            new_w, new_h = round(new_w * k), 62
        spr = crop.resize((new_w, new_h), Image.NEAREST)
        sa = np.array(spr).copy()
        sa = quantize(sa)
        spr = Image.fromarray(sa)
        fr = Image.new("RGBA", (80, 80), (0, 0, 0, 0))
        fr.alpha_composite(spr, ((80 - spr.width) // 2, 78 - spr.height + 1))
        fr.save(OUT / f"ori_{anim}_{idx}.png")
        dst = FRAMES / f"ori_{anim}_{idx}.png"
        import shutil
        shutil.copy(OUT / f"ori_{anim}_{idx}.png", dst)
        swapped += 1
    print(f"swapped {swapped} frames (torso-normalized to {TARGET_TORSO})")
    anims = {}
    for p in sorted(FRAMES.glob("ori_*.png")):
        stem = p.name[len("ori_"):-len(".png")]
        anim, idx = stem.rsplit("_", 1)
        a = np.array(Image.open(p).convert("RGBA"))
        vis = a[..., 3] > 127
        if not vis.any():
            continue
        ys, xs = np.where(vis)
        top, bottom = ys.min(), ys.max()
        waist = top + int((bottom - top) * 0.55)
        row = vis[min(waist, bottom)]
        xs2 = np.where(row)[0]
        tw = int(xs2.max() - xs2.min() + 1) if len(xs2) else 0
        anims.setdefault(anim, []).append((int(idx), tw))
    print("== 复审腰宽波动 ==")
    for k in sorted(anims):
        ws = [t for _, t in anims[k] if t > 0]
        if ws:
            print(f"  {k:8s} 腰宽 {min(ws)}~{max(ws)} (差{max(ws)-min(ws)})")


if __name__ == "__main__":
    main()
