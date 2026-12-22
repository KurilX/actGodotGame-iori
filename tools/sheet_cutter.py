"""规格图（多格关键帧表）自动切帧 + 抠图 + 合成 80×80 游戏帧。

整条链只依赖 numpy / scipy / Pillow，不联网。给两个东西共用：

  - tools/sheet_studio_server.py   （帧表工作台，自动检测 + 预览）
  - tools/_apply_sheet_layout.py   （把工作台存的布局落成 PNG + 时长表）

流程：
  1. 找格子：用卡片之间的浅灰间隙切出 rows × cols 张卡片；
     每张卡片里再用「深色表头条 → 浅色序号带 → 分隔线」定位真正的绘图区。
  2. 抠图：从边缘泛洪吃掉纸面白底（脚下投影也算可通行，这样两腿之间的
     白色楔形也能被吃掉），泛洪完再把贴着主体的投影补回来。
     水印/纸屑这类「整块都亮」的残留会被丢掉。
  3. 合成：预乘 alpha 的 BOX 缩放（透明边缘不发黑），底边中心对齐
     (cx=40, foot=78)，再叠加每帧的缩放与偏移。

命令行自检 / 出调试图：
    python tools/sheet_cutter.py --sheet docs/refs/ai/gen/xxx/raw.png
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = Path(__file__).resolve().parent.parent

# ---- 纸面 / 间隙判据 ----
GAP_GRAY = (222, 248)     # 卡片间隙的浅灰
GAP_SAT = 10              # 间隙几乎无彩
GAP_COL_RATIO = 0.85      # 一列里多少比例是间隙才算间隙列
GAP_MIN_LEN = 4
PAPER_MIN_CH = 228        # 纸面：三通道都 > 228
PAPER_SAT = 22            # 且最大-最小 < 22
LIGHT_MIN_CH = 200        # 「整块都亮」的残留（水印）判据
SPEC_MIN_AREA = 40
HEADER_DARK = 90          # 表头深色条：三通道都 < 90
HEADER_RATIO = 0.40
TITLE_LIGHT_CH = 110      # 表头里标题文字：至少一个通道 > 110
TITLE_RATIO = 0.05        # 左 70% 区域里亮像素比例超过它 → 这张卡片带组标题

FRAME_GRID = 80
FRAME_CX = 40
FRAME_FOOT = 78

# ---- 边缘处理方案 ----
# 白边根因：mask 最外圈是「角色色 + 纸白」的抗锯齿混合像素，被当成 100% 不透明，
# 缩到 80px 后糊成 1px 白雾。实测最外圈平均亮度 156.8、24% 近白，
# 往里一圈 59.9、0.1% 近白。
#   hard        不处理（旧行为，边上有白雾）
#   repaint1    缩小后把最外 1 圈颜色换成内圈颜色
#   repaint2    原图先回填 2 圈 → 缩小 → 再回填 1 圈              ← 默认
#   shrink1     原图腐蚀 1px 再回填 1 圈                          （最干净但会瘦一圈，剑尖会掉）
EDGE_MODES = ("hard", "repaint1", "repaint2", "shrink1")
DEFAULT_EDGE = "repaint2"

# ---- 降采样方案 ----
# 「糊」的真正来源不是色板量化，是降采样算法：
# 角色高约 431px 缩到约 52px（约 8 倍），BOX 面积平均会把一个目标像素里的
# 「亮面 + 暗面 + 描边 + 纸白」一起搅成一坨灰。实测：
#     box        974 色 / 平均饱和 35.0 / 亮度 std 53.4    ← 糊、发灰
#     mode_q8    737 色 / 平均饱和 39.9 / 亮度 std 70.8    ← 色块硬、描边在
#     mode_q8 + 32色共享调色板  更干净，且不像素抖动
#   box        BOX 面积平均（旧行为）
#   nearest    点采样（锐但边缘跳）
#   median     中位数（抗噪但同样混色）
#   mode       众数（每块取出现最多的颜色）
#   mode_q8    众数 + 颜色按 8 级归并再投票                  ← 默认
DOWNSAMPLE_MODES = ("box", "nearest", "median", "mode", "mode_q8")
DEFAULT_DOWNSAMPLE = "mode_q8"


def load_rgb(path: str | Path) -> np.ndarray:
    return np.array(Image.open(path).convert("RGB"))


def _repaint_ring(rgb: np.ndarray, mask: np.ndarray, iters: int) -> np.ndarray:
    """把 mask 最外 iters 圈的颜色替换成「真正内芯」的颜色（mask 本身不变）。

    只动 RGB、不动 alpha：形状和像素阶梯完整保留，只是不再被纸白污染。

    注意：参考色必须取 **腐蚀 iters 圈之后的内芯**，不能取「紧邻内圈」——
    紧邻内圈那圈本身也被纸白污染着，拿它当参考等于把白涂到白上，
    迭代多少轮都削不干净（这是早些版本的真实 bug）。
    """
    if iters <= 0:
        return rgb.astype(np.uint8).copy()
    core = ndimage.binary_erosion(mask, iterations=iters)
    if not core.any():
        return rgb.astype(np.uint8).copy()
    band = mask & ~core
    if not band.any():
        return rgb.astype(np.uint8).copy()
    out = rgb.astype(np.float32).copy()
    idx = ndimage.distance_transform_edt(
        ~core, return_distances=False, return_indices=True)
    out[band] = out[idx[0][band], idx[1][band]]
    return np.clip(out, 0, 255).astype(np.uint8)


def _runs(mask: np.ndarray, min_len: int = 1) -> list[tuple[int, int]]:
    out: list[tuple[int, int]] = []
    for i, v in enumerate(mask):
        if not v:
            continue
        if out and i == out[-1][1] + 1:
            out[-1] = (out[-1][0], i)
        else:
            out.append((i, i))
    return [r for r in out if r[1] - r[0] + 1 >= min_len]


def _gap_mask(rgb: np.ndarray) -> np.ndarray:
    mx = rgb.max(axis=2).astype(np.int16)
    mn = rgb.min(axis=2).astype(np.int16)
    gray = rgb.mean(axis=2)
    return (gray > GAP_GRAY[0]) & (gray < GAP_GRAY[1]) & ((mx - mn) < GAP_SAT)


def _white_mask(rgb: np.ndarray) -> np.ndarray:
    """纯白（新式规格表的格线 / 纸边）。"""
    mn = rgb.min(axis=2).astype(np.int16)
    mx = rgb.max(axis=2).astype(np.int16)
    return (mn > 244) & ((mx - mn) < 10)


def _beige_mask(rgb: np.ndarray) -> np.ndarray:
    """米黄格底（新式规格表）。R>G>B、够亮但不纯白。"""
    r = rgb[..., 0].astype(np.int16)
    b = rgb[..., 2].astype(np.int16)
    return (r > 210) & (r < 252) & ((r - b) > 12) & (b > 170)


def _detect_layout_style(rgb: np.ndarray) -> str:
    """判断是哪种规格表版式。

    dark-header : 白纸卡片 + 深色表头条（老版，20261201 那套）
    beige-cell  : 米黄格底 + 白色格线 + 标号在图下方（新版，20261202 那套）
    """
    h, w = rgb.shape[:2]
    dark = (rgb.max(axis=2) < HEADER_DARK)
    dark_ratio = dark[:, int(w * 0.02):int(w * 0.98)].mean(axis=1)
    if (dark_ratio > HEADER_RATIO).sum() >= 8:
        return "dark-header"
    if _beige_mask(rgb).mean() > 0.30:
        return "beige-cell"
    return "dark-header"


def _detect_beige_grid(rgb: np.ndarray) -> dict:
    """新式：米黄格底 + 白色格线 + 标号在图下方。

    关键：只用**白色格线**切格，不要用米黄占比 —— 角色会占掉大半格子，
    米黄会被切成碎段（第一版就是这么错的，一行被切成 11 段）。

    实测（20261202 那套，2496×1664）：
      竖白线 x ≈ 328, 634, 940, 1247, 1553, 1858, 2165  → 8 列
      横白线 y ≈ 420, 829, 1251(弱), 1650            → 4 行
    每格：上部是角色，底部约 18% 是「数字 + 名称」标号带。
    """
    h, w = rgb.shape[:2]
    white = _white_mask(rgb)
    beige = _beige_mask(rgb)

    # --- 竖白线：一条线要「几乎整列都是白」才算格线 ---
    colfrac = white.mean(axis=0)
    raw = _runs(colfrac > 0.45, 2)
    xcenters = sorted(int((a + b) / 2) for a, b in raw)
    # 去掉最外侧纸边
    xcenters = [x for x in xcenters if 30 < x < w - 30]
    # 相邻太近的合并（一条线可能被拆成几段）
    merged_x: list[int] = []
    for x in xcenters:
        if merged_x and x - merged_x[-1] <= 12:
            merged_x[-1] = (merged_x[-1] + x) // 2
        else:
            merged_x.append(x)
    xs = [0] + merged_x + [w - 1]
    cols = [(xs[i] + 2, xs[i + 1] - 2)
            for i in range(len(xs) - 1) if xs[i + 1] - xs[i] > 40]

    # --- 横白线 ---
    rowfrac = white.mean(axis=1)
    raw_y = _runs(rowfrac > 0.45, 2)
    ycenters = sorted(int((a + b) / 2) for a, b in raw_y)
    ycenters = [y for y in ycenters if 30 < y < h - 30]
    merged_y: list[int] = []
    for y in ycenters:
        if merged_y and y - merged_y[-1] <= 12:
            merged_y[-1] = (merged_y[-1] + y) // 2
        else:
            merged_y.append(y)
    ys = [0] + merged_y + [h - 1]
    row_bands = [(ys[i] + 2, ys[i + 1] - 2)
                 for i in range(len(ys) - 1) if ys[i + 1] - ys[i] > 40]

    # 降级兜底：白线没检测全时，用米黄的行/列投影找周期
    if len(row_bands) < 2:
        rowfrac_b = beige.mean(axis=1)
        rb = [r for r in _runs(rowfrac_b > 0.5, 20)]
        if len(rb) >= 2:
            row_bands = [(a, b) for a, b in rb]
    if len(cols) < 2:
        colfrac_b = beige.mean(axis=0)
        cb = [r for r in _runs(colfrac_b > 0.5, 20)]
        if len(cb) >= 2:
            cols = [(a, b) for a, b in cb]

    # --- 每格去掉底部标号带 ---
    # 实测（20261202 那套，每行底部从下往上）：
    #   格线残影   y407~415  峰 0.859  高 9
    #   标号文字   y361~390  峰 0.147  高 30     ← "3 挥击中段"
    #   角色本体   y301~348  峰 0.471  高 48
    # 规则：从底部往上扫，跳过「很薄(≤12px)的格线」和「峰<0.35 的标号」，
    #       第一个峰≥0.35 的段就是角色本体，content 到底边就定在它的下沿。
    rows_meta = []
    for (y0, y1) in row_bands:
        sub = rgb[y0:y1 + 1]
        content = ~_beige_mask(sub) & ~_white_mask(sub)
        prof = content.mean(axis=1).astype(np.float32)
        n = len(prof)

        segs = []                     # (start, end, peak, height)，按 y 从下往上
        i = n - 1
        while i > int(n * 0.45):
            if prof[i] < 0.03:
                i -= 1
                continue
            seg_end = i
            while i > 0 and prof[i] >= 0.03:
                i -= 1
            seg_start = i + 1
            segs.append((seg_start, seg_end,
                         float(prof[seg_start:seg_end + 1].max()),
                         seg_end - seg_start + 1))

        bottom = n - 1
        for (s0, s1, peak, sh) in segs:
            if sh <= 12:              # 格线残影
                bottom = s0 - 1
                continue
            if peak < 0.35:           # 标号文字
                bottom = s0 - 1
                continue
            bottom = s1 + 8           # 角色本体，留 8px 余量
            break

        # 顶部行标题（「攻击1 横斩 · 6帧」）：只在第 0 列有，靠左、字号大。
        top = 2
        lim = int(n * 0.30)
        t = 0
        while t < lim:
            if prof[t] < 0.03:
                t += 1
                continue
            ts = t
            while t < n and prof[t] >= 0.03:
                t += 1
            te = t - 1
            seg_h = te - ts + 1

            # 顶部格线残留：很薄（≤14px），直接跳过
            if seg_h <= 14:
                top = te + 2
                continue
            if seg_h >= 90:            # 太高，已经到角色头上了
                break

            # 判断是否只集中在左半边（标题特征）
            band = rgb[y0 + ts:y0 + te + 1]
            m = ~_beige_mask(band) & ~_white_mask(band)
            split = int(band.shape[1] * 0.42)
            left = m[:, :split].mean()
            right = m[:, split:].mean()
            if left > 0.04 and right < left * 0.5:
                top = te + 6            # 是标题，切掉
                continue
            break

        content_bottom = y0 + max(6, min(bottom, n - 1))
        rows_meta.append({"y0": y0, "y1": y1, "header": None, "divider": None,
                          "content": (y0 + top, content_bottom)})

    cells = []
    for ri, meta in enumerate(rows_meta):
        ct, cb = meta["content"]
        for ci, (x0, x1) in enumerate(cols):
            cells.append({"row": ri, "col": ci,
                          "rect": [int(x0 + 3), int(ct), int(x1 - 3), int(cb)]})
    return {
        "cols": len(cols),
        "rows": len(rows_meta),
        "col_spans": [[int(a), int(b)] for a, b in cols],
        "row_bands": [[int(m["y0"]), int(m["y1"])] for m in rows_meta],
        "rows_meta": [
            {"y0": int(m["y0"]), "y1": int(m["y1"]), "header": None,
             "divider": None,
             "content": [int(m["content"][0]), int(m["content"][1])]}
            for m in rows_meta
        ],
        "cells": cells,
        "style": "beige-cell",
    }


def detect_grid(rgb: np.ndarray) -> dict:
    """返回 {cols, rows, col_spans, row_bands, rows_meta, cells, style}。

    支持两种版式（自动判别，见 _detect_layout_style）：
      dark-header  白纸卡片 + 深色表头条   （老版）
      beige-cell   米黄格底 + 白色格线     （新版）
    cells 是每格卡片里「真正画图」的矩形 [x0, y0, x1, y1]，闭区间。
    """
    if _detect_layout_style(rgb) == "beige-cell":
        return _detect_beige_grid(rgb)

    h, w = rgb.shape[:2]
    gap = _gap_mask(rgb)

    # --- 竖间隙 → 列 ---
    band = gap[int(h * 0.12):int(h * 0.96)]
    col_ratio = band.mean(axis=0)
    gap_cols = _runs(col_ratio > GAP_COL_RATIO, GAP_MIN_LEN)
    col_spans: list[tuple[int, int]] = []
    prev_end = -1
    for g0, g1 in gap_cols:
        if g0 - prev_end > 40:
            col_spans.append((prev_end + 1, g0 - 1))
        prev_end = g1
    if w - 1 - prev_end > 40:
        col_spans.append((prev_end + 1, w - 1))
    if not col_spans:                       # 没检测到间隙：整张图当一列
        col_spans = [(0, w - 1)]

    # --- 深色表头条 → 行 ---
    dark = (rgb.max(axis=2) < HEADER_DARK)
    dark_ratio = dark[:, int(w * 0.02):int(w * 0.98)].mean(axis=1)
    headers = [(a, b) for a, b in _runs(dark_ratio > HEADER_RATIO, 8)]

    row_gap = gap[:, int(w * 0.02):int(w * 0.98)].mean(axis=1)
    gap_runs = _runs(row_gap > GAP_COL_RATIO, 2)

    rows_meta = []
    if headers:
        for i, (hy0, hy1) in enumerate(headers):
            row_end = (headers[i + 1][0] - 1) if i + 1 < len(headers) else (h - 1)
            # 表头下方的分隔线：表头 + 至少 20px 序号带之后的横向浅灰线。
            # 只认紧贴标题带的那条（≤200px），别把行与行之间的大缝当分隔线。
            sub_gap = gap[hy1 + 1:row_end + 1].mean(axis=1)
            divider = None
            for a, b in _runs(sub_gap > 0.80, 2):
                if 20 <= a <= 200:
                    divider = (hy1 + 1 + a, hy1 + 1 + b)
                    break
            content_top = (divider[1] + 2) if divider else (hy1 + 1 + 5)
            # 卡片底边：表头下方最后一段「几乎整行是间隙」的横缝起点（行间大缝）
            tail = [r for r in gap_runs
                    if r[0] > hy1 + 60 and r[1] <= row_end]
            content_bottom = (tail[-1][0] - 3) if tail else (row_end - 3)
            if content_bottom <= content_top:        # 兜底，别产出空矩形
                content_bottom = row_end - 3
            rows_meta.append({"y0": hy0, "y1": row_end, "header": (hy0, hy1),
                              "divider": divider,
                              "content": (content_top, content_bottom)})
    else:
        bands: list[tuple[int, int]] = []
        prev_end = -1
        for g0, g1 in gap_runs:
            if g0 - prev_end > 40:
                bands.append((prev_end + 1, g0 - 1))
            prev_end = g1
        if h - 1 - prev_end > 40:
            bands.append((prev_end + 1, h - 1))
        if not bands:
            bands = [(0, h - 1)]
        for y0, y1 in bands:
            rows_meta.append({"y0": y0, "y1": y1, "header": None, "divider": None,
                              "content": (y0 + 3, y1 - 3)})

    cells = []
    for ri, meta in enumerate(rows_meta):
        ct, cb = meta["content"]
        for ci, (x0, x1) in enumerate(col_spans):
            cells.append({
                "row": ri,
                "col": ci,
                "rect": [int(x0 + 4), int(ct), int(x1 - 4), int(cb)],
            })
    return {
        "cols": len(col_spans),
        "rows": len(rows_meta),
        "col_spans": [[int(a), int(b)] for a, b in col_spans],
        "row_bands": [[int(m["y0"]), int(m["y1"])] for m in rows_meta],
        "rows_meta": [
            {"y0": int(m["y0"]), "y1": int(m["y1"]),
             "header": list(m["header"]) if m["header"] else None,
             "divider": list(m["divider"]) if m["divider"] else None,
             "content": [int(m["content"][0]), int(m["content"][1])]}
            for m in rows_meta
        ],
        "cells": cells,
    }


def _has_title(rgb: np.ndarray, grid: dict, cell: dict) -> bool:
    """卡片表头里有没有组标题文字（有 → 这一格是新的一组的第一帧）。"""
    meta = grid["rows_meta"][cell["row"]]
    hdr = meta.get("header")
    if not hdr:
        return False
    x0, _, x1, _ = cell["rect"]
    band = rgb[hdr[0]:hdr[1] + 1, x0:x1 + 1]
    if band.size == 0:
        return False
    left = band[:, :max(1, int(band.shape[1] * 0.7))]
    light = (left.min(axis=2) > TITLE_LIGHT_CH).mean()
    return bool(light > TITLE_RATIO)


def detect_groups(rgb: np.ndarray, grid: dict) -> list[dict]:
    """切组。两种版式规则不同：

    dark-header（老版）：一行里可能有多组，靠「表头带标题的格」分隔。
    beige-cell（新版）：一行就是一组（行标题在最左边那格顶部），
        每行帧数不同（6/5/7/7），行尾空格已剔除。
    """
    style = grid.get("style", "dark-header")

    idx_map = {id(c): i for i, c in enumerate(grid["cells"])}

    if style == "beige-cell":
        by_row: dict[int, list[int]] = {}
        for i, c in enumerate(grid["cells"]):
            by_row.setdefault(c["row"], []).append(i)
        rows = sorted(by_row)
        return [{
            "name": f"atk{gi + 1}" if len(rows) == 4 else f"anim{gi + 1}",
            "cells": list(by_row[r]),
            "row": r,
        } for gi, r in enumerate(rows)]

    # 老版：每行第一格 + 带标题的格 各开一组
    starts: list[int] = []
    for i, cell in enumerate(grid["cells"]):
        if cell["col"] == 0 or _has_title(rgb, grid, cell):
            starts.append(i)
    groups: list[dict] = []
    for gi, s in enumerate(starts):
        e = starts[gi + 1] if gi + 1 < len(starts) else len(grid["cells"])
        groups.append({
            "name": f"atk{gi + 1}" if len(starts) == 4 else f"anim{gi + 1}",
            "cells": list(range(s, e)),
        })
    return groups


def _dominant_color(sub: np.ndarray) -> np.ndarray:
    """格子背景色：取「整格里出现最多的那一个色簇」的中位数。

    实测这套新素材的格底非常均匀（纯背景 std≈1.0、到中位色最大距离 7），
    但四边带子会混进角色/标号，取中位数会被拉偏 → 改成聚类找最大色簇。

    背景色随版式变化（老版纸白 ~250 / 新版米黄 ~237,225,211），
    写死阈值必翻车：米黄和角色皮肤的 (251,222,198) 只差十来级。
    """
    flat = sub.reshape(-1, 3)
    # 粗量化找最大簇（8 级足够分开纸白和皮肤，又不会被纹理拆票）
    q = (flat // 8) * 8
    key = q[:, 0].astype(np.int64) * 65536 + q[:, 1].astype(np.int64) * 256 + q[:, 2]
    vals, counts = np.unique(key, return_counts=True)
    best = vals[np.argmax(counts)]
    sel = key == best
    # 用该簇真实像素的中位数（不是量化值）
    return np.median(flat[sel], axis=0)


def cut_cell(rgb: np.ndarray, rect: list[int]) -> dict | None:
    """裁一格并抠出主体（含脚下投影），返回 {rgba, bbox, area}。

    背景判定走「从边缘泛洪」，但泛洪时把脚下投影（暖棕色）也算可通行：
    这样两腿之间那块被身体和投影围住的纸面也会被一起抠掉（否则会留下一块
    白色楔形）。泛洪完再把投影按「贴着主体」补回来。

    这里返回的是**原始分辨率**的抠图（含边缘抗锯齿像素），
    去白边在 compose_frame 里按 edge 模式做，因为那里才知道最终缩放比。
    """
    x0, y0, x1, y1 = [int(v) for v in rect]
    sub = rgb[y0:y1 + 1, x0:x1 + 1].astype(np.int32)
    if sub.size == 0:
        return None
    mn = sub.min(axis=2)
    mx = sub.max(axis=2)
    r, g, b = sub[..., 0], sub[..., 1], sub[..., 2]

    # 背景色用「格子内出现最多的颜色」自动采样，而不是写死白/米黄。
    # 写死阈值会翻车：新版米黄底 (237,224,209) 和角色皮肤 (251,222,198) 太接近，
    # 皮肤会被当成背景一起抠掉（实测整张图大面积破损）。
    bg_color = _dominant_color(sub)

    # 背景 = 与主色非常接近（容差内）的像素。米黄底的均匀度实测 std 1.3，容差 12 够用。
    dist_bg = np.abs(sub - bg_color[None, None, :]).max(axis=2)
    paper = dist_bg <= 14
    # 另外白纸（老版纸白）也要算：主色可能采到米黄，但纸白同时存在时一并处理
    white_paper = (mn > PAPER_MIN_CH) & ((mx - mn) < PAPER_SAT)
    paper |= white_paper

    # 脚下投影：明显的棕褐色，比背景暗一截、且 R 明显大于 B。
    # ⚠️ 这套新素材的角色皮肤是 (251,222,198)，和浅棕投影只差十来级 ——
    # 判定必须收紧到"明显更暗 + 强暖"（r-b > 45 且亮度 < 200），
    # 否则会把皮肤、纸张纹理一起判成投影，整块区域被翻成前景（实测大面积破损）。
    shadowish = (r > 70) & (r < 205) & (g > 45) & (g < 175) & \
                ((r - b) > 45) & ((r - g) > 18) & (mn < 195)

    # ⚠️ 泛洪的可通行区要用**更宽**的判据：泛洪必须能穿过投影，
    # 才能吃到两腿之间那块被腿和投影围住的背景；用收紧后的 shadowish
    # 会把路堵死，留下一块浅色楔形（实测就是这样）。
    shadow_pass = (r > 90) & (g > 55) & ((r - b) > 22) & (mn < 240)

    lab, n = ndimage.label(paper | shadow_pass)
    if n == 0:
        return None
    edge_ids = set(np.concatenate([
        lab[0, :], lab[-1, :], lab[:, 0], lab[:, -1],
    ]).tolist())
    edge_ids.discard(0)
    bg = np.isin(lab, list(edge_ids))

    fg = ~bg
    # 被身体围住的投影是 bg 的一部分，补回来；纯纸面（腿间白楔）不补。
    sl, ns = ndimage.label(shadowish & bg)
    if ns:
        grown = ndimage.binary_dilation(fg, iterations=2)
        for cid in range(1, ns + 1):
            comp = (sl == cid)
            if (comp & grown).any():
                fg |= comp

    lab2, n2 = ndimage.label(fg)
    if n2 == 0:
        return None
    sizes = ndimage.sum(fg, lab2, range(1, n2 + 1))
    order = np.argsort(sizes)[::-1] + 1
    main_id = int(order[0])
    slices = ndimage.find_objects(lab2, max_label=n2)
    main_slice = slices[main_id - 1]
    my0, my1 = main_slice[0].start, main_slice[0].stop - 1
    mx0, mx1 = main_slice[1].start, main_slice[1].stop - 1

    keep = np.zeros_like(fg)
    keep |= (lab2 == main_id)
    for cid in order[1:]:
        cid = int(cid)
        if sizes[cid - 1] < SPEC_MIN_AREA:
            continue
        sl2 = slices[cid - 1]
        cy0, cy1 = sl2[0].start, sl2[0].stop - 1
        cx0, cx1 = sl2[1].start, sl2[1].stop - 1
        # 图块整体太亮 → 水印/纸屑，不要
        comp = (lab2[sl2] == cid)
        vals = sub[sl2][comp]
        if vals.size and int(vals.min()) > LIGHT_MIN_CH:
            continue
        # 只保留和主体挨着（外扩 8px）的部件，例如脚下投影
        if (cy0 <= my1 + 8 and cy1 >= my0 - 8
                and cx0 <= mx1 + 8 and cx1 >= mx0 - 8):
            keep |= (lab2 == cid)

    ys, xs = np.where(keep)
    if len(ys) == 0:
        return None

    # ── 后处理：只剔「贴着裁切框边缘」的背景色大块 ─────────────────────
    # 实测这套新素材每格：贴边的近背景块只有 **1 个**、占格 65%（就是真背景），
    # 其余 87 个是内部小块（角色白高光、浅皮肤），**不能碰**。
    # 早期按颜色无差别剔除 → 满身破洞；连内部块一起剔 → 整帧消失。
    # 所以：只剔「贴边 且 面积 > 该格 8%」的那一个块。
    color_bg = (np.abs(sub - bg_color[None, None, :]).max(axis=2) <= 12)
    cand = color_bg & keep
    lab3, n3 = ndimage.label(cand)
    if n3:
        sizes3 = ndimage.sum(cand, lab3, range(1, n3 + 1))
        edge_ids = set(np.concatenate([
            lab3[0, :], lab3[-1, :], lab3[:, 0], lab3[:, -1],
        ]).tolist())
        edge_ids.discard(0)
        area = sub.shape[0] * sub.shape[1]
        drop = [cid for cid in edge_ids
                if sizes3[cid - 1] > area * 0.08]
        if drop and len(drop) < n3:      # 别把整格都剔光
            keep &= ~np.isin(lab3, drop)

    ys, xs = np.where(keep)
    if len(ys) == 0:
        return None
    by0, by1, bx0, bx1 = ys.min(), ys.max(), xs.min(), xs.max()
    rgb_cut = sub[by0:by1 + 1, bx0:bx1 + 1].astype(np.uint8)
    a_cut = (keep[by0:by1 + 1, bx0:bx1 + 1] * 255).astype(np.uint8)
    rgba = Image.fromarray(np.dstack([rgb_cut, a_cut]), "RGBA")
    return {
        "rgba": rgba,
        "bbox": [int(x0 + bx0), int(y0 + by0), int(x0 + bx1), int(y0 + by1)],
        "w": int(bx1 - bx0 + 1),
        "h": int(by1 - by0 + 1),
        "area": int(keep.sum()),
    }


def premultiplied_resize(rgba: Image.Image, tw: int, th: int) -> Image.Image:
    """预乘 alpha 的 BOX 缩小，避免透明边缘发黑。"""
    a = np.array(rgba).astype(np.float32)
    rgb = a[..., :3]
    alpha = a[..., 3:4] / 255.0
    pm = rgb * alpha
    pm_s = np.array(Image.fromarray(np.clip(pm, 0, 255).astype(np.uint8))
                    .resize((tw, th), Image.BOX)).astype(np.float32)
    a_s = np.array(Image.fromarray((alpha[..., 0] * 255).astype(np.uint8))
                   .resize((tw, th), Image.BOX)).astype(np.float32) / 255.0
    out = np.zeros((th, tw, 4), np.float32)
    nz = a_s > 0.004
    out[nz, :3] = pm_s[nz] / a_s[nz][:, None]
    out[..., 3] = a_s * 255.0
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8), "RGBA")


def _block_bounds(src_len: int, dst_len: int) -> list[tuple[int, int]]:
    """非整数缩放：目标像素 i 覆盖源区间 [floor(i*s), floor((i+1)*s))。"""
    s = src_len / dst_len
    b = [(int(np.floor(i * s)), max(int(np.floor((i + 1) * s)), int(np.floor(i * s)) + 1))
         for i in range(dst_len)]
    b[-1] = (b[-1][0], src_len)
    return b


def resize_with_mode(rgba: Image.Image, tw: int, th: int, mode: str,
                     palette: np.ndarray | None = None) -> Image.Image:
    """按 mode 降采样。mode = box / nearest / median / mode / mode_q8。

    mode 系列解决「糊」：BOX 把 8×8 个源像素平均成一坨灰，众数则保留该块里
    出现最多的那个颜色 —— 色块边界变硬、描边留住、饱和度不掉。
    mode_q8 = 先把颜色按 8 级归并再投票，避免同一色块因为细微渐变被拆成散票。
    palette 给了的话，缩完再吸附到这套共享调色板（同批同色，不会逐帧跳）。
    """
    if mode == "box" and palette is None:
        return premultiplied_resize(rgba, tw, th)

    a = np.array(rgba)
    rgb = a[..., :3]
    alpha = a[..., 3]
    sh, sw = alpha.shape
    if mode == "box":
        out = np.array(premultiplied_resize(rgba, tw, th))
        if palette is not None and len(palette):
            return _snap_palette(Image.fromarray(out, "RGBA"), palette)
        return Image.fromarray(out, "RGBA")

    xb = _block_bounds(sw, tw)
    yb = _block_bounds(sh, th)
    o = np.zeros((th, tw, 3), np.uint8)
    ao = np.zeros((th, tw), np.uint8)

    if mode == "nearest":
        for j, (sx0, sx1) in enumerate(xb):
            cx = min(sw - 1, (sx0 + sx1) // 2)
            for i, (sy0, sy1) in enumerate(yb):
                cy = min(sh - 1, (sy0 + sy1) // 2)
                o[i, j] = rgb[cy, cx]
                ao[i, j] = alpha[cy, cx]
    else:
        q = 8 if mode == "mode_q8" else 1
        for j, (sx0, sx1) in enumerate(xb):
            for i, (sy0, sy1) in enumerate(yb):
                blk_a = alpha[sy0:sy1, sx0:sx1].reshape(-1)
                solid = blk_a > 127
                frac = float(solid.mean())
                ao[i, j] = 255 if frac >= 0.5 else 0
                if frac < 0.5:
                    continue
                px = rgb[sy0:sy1, sx0:sx1].reshape(-1, 3)[solid].astype(np.int32)
                if mode == "median":
                    o[i, j] = np.median(px, axis=0).astype(np.uint8)
                    continue
                key = (px // q) * q if q > 1 else px
                k = key[:, 0] * 65536 + key[:, 1] * 256 + key[:, 2]
                vals, counts = np.unique(k, return_counts=True)
                win = vals[np.argmax(counts)]
                sel = (k == win)
                o[i, j] = px[sel].mean(axis=0).astype(np.uint8)

    img = Image.fromarray(np.dstack([o, ao]), "RGBA")
    if palette is not None and len(palette):
        img = _snap_palette(img, palette)
    return img


def _snap_palette(img: Image.Image, palette: np.ndarray) -> Image.Image:
    """把实心像素吸附到调色板里最近的颜色（同批同色，不逐帧跳）。"""
    a = np.array(img)
    alpha = a[..., 3]
    mask = alpha > 127
    if not mask.any():
        return img
    out = a.copy()
    flat = a[..., :3][mask].astype(np.float32)
    palf = palette.astype(np.float32)
    res = np.empty((len(flat), 3), np.uint8)
    step = 40000
    for i in range(0, len(flat), step):
        chunk = flat[i:i + step]
        d = ((chunk[:, None, :] - palf[None, :, :]) ** 2).sum(axis=2)
        res[i:i + step] = palette[d.argmin(axis=1)]
    out[..., :3][mask] = res
    return Image.fromarray(out, "RGBA")


def build_palette(cuts: list[Image.Image], k: int = 32, seed: int = 0) -> np.ndarray:
    """在一批抠图上做共享调色板。

    用「同批共享」而不是逐帧：逐帧会各自选出略有差异的色板，
    相邻帧之间同一块头发可能出现两种近似色 → 播放时抖动。

    实现用 PIL 的 MEDIANCUT（C 实现，毫秒级）。早期用 numpy k-means，
    40k 像素 × 32 簇 × 14 轮要 3.5 秒，而结果肉眼看不出区别。
    """
    if not cuts or k <= 0:
        return np.zeros((0, 3), np.uint8)
    # 把所有帧的实心像素抠出来拼成一张长条图，再让 PIL 统计
    cols: list[np.ndarray] = []
    for c in cuts:
        if c is None:
            continue
        a = np.array(c)
        px = a[..., :3][a[..., 3] > 127]
        if len(px):
            cols.append(px)
    if not cols:
        return np.zeros((0, 3), np.uint8)
    px = np.concatenate(cols)
    # 去掉「近纸白」的像素再建色板：边缘上还残留少量抗锯齿白，
    # 让它进色板会占掉一个宝贵的色位，而且会把白裙白剑往纯白拉。
    bright = (px.min(axis=1) > 240) & ((px.max(axis=1) - px.min(axis=1)) < 12)
    if (~bright).sum() > 1000:
        px = px[~bright]
    rng = np.random.default_rng(seed)
    if len(px) > 60000:                      # 抽样即可，色板不需要每个像素
        px = px[rng.choice(len(px), size=60000, replace=False)]
    # 拼成一条 1 像素高的图交给 PIL 量化（保持颜色原样）
    strip = Image.fromarray(px.reshape(1, -1, 3).astype(np.uint8), "RGB")
    q = strip.quantize(colors=min(k, 256), method=Image.MEDIANCUT, dither=Image.NONE)
    pal = q.getpalette()[: (min(k, 256) * 3)]
    return np.array(pal, np.uint8).reshape(-1, 3)[:k]


def compose_frame(cut_rgba: Image.Image, scale: float, off_x: int = 0, off_y: int = 0,
                  grid: int = FRAME_GRID, cx: int = FRAME_CX,
                  foot: int = FRAME_FOOT, edge: str = DEFAULT_EDGE,
                  downsample: str = DEFAULT_DOWNSAMPLE,
                  palette: np.ndarray | None = None,
                  grid_h: int | None = None) -> Image.Image:
    """把抠好的整块裁图按 scale 缩放后，底边中心对齐 (cx+offX, foot+offY)。

    grid / grid_h：画布宽 / 高。grid_h 不给时就是正方形 grid。
        动画帧测试用大画布（原分辨率），接游戏用 80×80。
    edge：边缘处理（见 EDGE_MODES），只在真要缩小时生效。
    downsample：缩放算法（见 DOWNSAMPLE_MODES）。
    palette：共享调色板，给了就吸附（可选，默认不用）。
    """
    if downsample not in DOWNSAMPLE_MODES:
        downsample = DEFAULT_DOWNSAMPLE
    src = cut_rgba
    if edge == "shrink1":
        a = np.array(src)
        m = ndimage.binary_erosion(a[..., 3] > 127, iterations=1)
        ys, xs = np.where(m)
        if len(ys):
            y0, y1, x0, x1 = ys.min(), ys.max(), xs.min(), xs.max()
            src = Image.fromarray(
                np.dstack([a[y0:y1 + 1, x0:x1 + 1, :3],
                           (m[y0:y1 + 1, x0:x1 + 1] * 255).astype(np.uint8)]), "RGBA")

    w = max(1, round(src.width * scale))
    h = max(1, round(src.height * scale))
    # 原尺寸（缩放比接近 1）不做任何重采样，直接原样保留
    src_matches = (w == src.width and h == src.height)
    no_resample = src_matches and scale > 0.9

    # 边缘回填只在「真的要缩小」时做：它的目的是修缩小后混进纸白的那圈，
    # 原尺寸下没有这个问题，回填只会把真实抗锯齿边缘涂掉。
    if not no_resample:
        pre_fill = 2 if edge in ("repaint2", "shrink1") else 0
        if pre_fill:
            a = np.array(src)
            m = a[..., 3] > 127
            rgb = _repaint_ring(a[..., :3], m, pre_fill)
            src = Image.fromarray(np.dstack([rgb, a[..., 3]]), "RGBA")

    scaled = src if no_resample else resize_with_mode(src, w, h, downsample, palette)

    if (not no_resample) and edge != "hard":
        a = np.array(scaled)
        # 用连续 alpha 的 0.5 当阈值决定形状，再回填颜色。
        # 回填后形状（alpha）不再改 —— 只把被纸白污染的外圈颜色换成内芯颜色。
        a_bin = np.where(a[..., 3] >= 128, 255, 0).astype(np.uint8)
        rgb = _repaint_ring(a[..., :3], a_bin > 0, 1)
        scaled = Image.fromarray(np.dstack([rgb, a_bin]), "RGBA")

    out = Image.new("RGBA", (grid, grid_h or grid), (0, 0, 0, 0))
    dx = int(round(cx + off_x - w / 2))
    dy = int(round(foot + off_y - h))
    out.alpha_composite(scaled, (dx, dy))
    return out


def suggest_scale(frames: list[dict], target_h: float = 0.0) -> float:
    """同批统一缩放。

    target_h <= 0 表示**保持原始分辨率**（scale = 1）——
    这是「动画帧测试」需要的行为：不为了套游戏规格把画面压糊。
    target_h > 0 才按「中位高度 → target_h」换算（接游戏时用）。
    """
    if target_h <= 0:
        return 1.0
    hs = sorted(f["cuth"] for f in frames)
    if not hs:
        return 1.0
    med = hs[len(hs) // 2] if len(hs) % 2 else (hs[len(hs) // 2 - 1] + hs[len(hs) // 2]) / 2
    return round(target_h / med, 4)


def suggest_canvas(frames: list[dict], scale: float = 1.0,
                   margin: float = 1.12) -> dict:
    """按整批内容算画布尺寸和脚底/中心锚点。

    动画帧测试不需要 80×80 的游戏画布；把画布做成「刚好装得下这批角色 + 一点余量」，
    锚点放在底边中心，这样各帧之间对位关系和游戏里一致，但一点细节都不丢。
    """
    if not frames:
        return {"grid_w": FRAME_GRID, "grid_h": FRAME_GRID,
                "cx": FRAME_CX, "foot": FRAME_FOOT}
    ws = [max(1, round(f["cutw"] * scale)) for f in frames]
    hs = [max(1, round(f["cuth"] * scale)) for f in frames]
    w = int(round(max(ws) * margin))
    h = int(round(max(hs) * margin))
    # 保证至少能装下最宽的姿势（左右伸展），居中对齐
    w = max(w, max(ws) + 8)
    h = max(h, max(hs) + 4)
    return {"grid_w": w, "grid_h": h, "cx": w // 2, "foot": h - 2}


def analyze_sheet(path: str | Path) -> dict:
    """整张表：检测格子 + 分组 + 逐格抠图。返回可直接 JSON 化的结构。

    空格子（行尾没画东西的格）会被剔除，group 里的 cells 也随之收窄，
    所以新式表「每行帧数不同」（6/5/7/7）也能正确分组。
    """
    rgb = load_rgb(path)
    grid = detect_grid(rgb)

    # 先抠一遍，判出哪些格是真有内容、哪些是空格
    cuts: dict[int, dict] = {}
    for i, cell in enumerate(grid["cells"]):
        got = cut_cell(rgb, cell["rect"])
        if got is None:
            continue
        cw_ = cell["rect"][2] - cell["rect"][0] + 1
        ch_ = cell["rect"][3] - cell["rect"][1] + 1
        # 空格子判据：面积太小，或内容尺寸远小于该格
        if got["area"] < 400 or got["w"] < cw_ * 0.25 or got["h"] < ch_ * 0.25:
            continue
        cuts[i] = got

    # 用「有内容的格」重建 grid.cells，分组才不会带上空格
    live = [c for i, c in enumerate(grid["cells"]) if i in cuts]
    grid_live = {**grid, "cells": live}
    # live 里的下标就是新 index（顺序与 sorted(cuts) 一致）
    groups = detect_groups(rgb, grid_live)
    # detect_groups 返回的就是 live 的下标，不用再映射

    group_of: dict[int, int] = {}
    for gi, g in enumerate(groups):
        for ci in g["cells"]:
            group_of[ci] = gi

    frames = []
    for new_i, old_i in enumerate(sorted(cuts)):
        got = cuts[old_i]
        cell = grid["cells"][old_i]
        frames.append({
            "index": new_i,
            "row": cell["row"],
            "col": cell["col"],
            "group": group_of.get(new_i, 0),
            "rect": cell["rect"],
            "bbox": got["bbox"],
            "cutw": got["w"],
            "cuth": got["h"],
            "area": got["area"],
            "_rgba": got["rgba"],
        })
    return {"size": [int(rgb.shape[1]), int(rgb.shape[0])], "grid": grid,
            "groups": groups, "frames": frames}


def bbox_report(img: Image.Image) -> dict:
    a = np.array(img)
    vis = a[..., 3] > 0
    if not vis.any():
        return {"empty": True}
    ys, xs = np.where(vis)
    return {
        "w": int(xs.max() - xs.min() + 1),
        "h": int(ys.max() - ys.min() + 1),
        "cx": round(float((xs.min() + xs.max()) / 2), 1),
        "bottom": int(ys.max()),
        "colors": int(len(np.unique(a[..., :3][vis].reshape(-1, 3), axis=0))),
    }


# --------------------------------------------------------------------------
# 帧序列目录（bundle）：K 帧工作台的导出 / 本台自己的导出
#   kframes/<id>/frames/*.png + durations.json（+ meta.json + preview.png）
#   sheet_frames/<id>/*.png   + durations.json（+ _contact.png）
# 都是「已经抠好的一叠帧」——当输入用时直接读 RGBA，不能再走 cut_cell 的
# 背景泛洪（那是在抠白底规格表，对透明帧是二次破坏）。
# --------------------------------------------------------------------------
BUNDLE_MAX = 400


def is_bundle(path: str | Path) -> bool:
    """帧序列目录判定：有 durations.json（清单在前），或有 frames/ 子目录。

    ⚠️ 不能只看「目录里有 PNG」：kframes/_ui/ 是 UI 截图堆放处，不是帧序列。
    """
    p = Path(path)
    if not p.is_dir():
        return False
    if bundle_manifest(p) is not None:
        return True
    fr = p / "frames"
    return fr.is_dir() and any(fr.glob("*.png"))


def bundle_manifest(bundle: str | Path) -> dict | None:
    f = Path(bundle) / "durations.json"
    if not f.is_file():
        return None
    try:
        data = json.loads(f.read_text(encoding="utf-8"))
    except (ValueError, OSError) as exc:
        raise ValueError("invalid sequence durations.json") from exc
    if not isinstance(data, dict) or not data:
        raise ValueError("empty or invalid sequence manifest")
    return data


def bundle_frames(bundle: str | Path) -> list[Path]:
    """目录里的帧 PNG（不含 _ 前缀的衍生物，如 _contact.png）。

    K 帧导出在 frames/ 子目录；本台导出（sheet_frames/<id>/）在根目录。
    """
    b = Path(bundle)
    fr = b / "frames"
    if fr.is_dir():
        return sorted(p for p in fr.glob("*.png") if not p.name.startswith("_"))
    return sorted(p for p in b.glob("*.png")
                  if not p.name.startswith("_") and p.name != "preview.png")


def bundle_file_path(bundle: str | Path, name: str) -> Path | None:
    """durations.json 里的 file → 实际路径（K 帧导出在 frames/ 子目录，本台导出在根）。"""
    if not name or Path(name).name != name:
        return None
    b = Path(bundle)
    for cand in (b / "frames" / name, b / name):
        if cand.is_file() and cand.suffix.lower() == ".png":
            return cand
    return None


def load_frame_cut(bundle: str | Path, file: str) -> dict | None:
    """读一帧已抠好的 RGBA，裁到内容 bbox —— 和 cut_cell 的返回同构。

    裁 bbox 是必须的：compose_frame 按「底边中心」锚定，不裁的话锚点会
    落在整幅画布底边，角色在帧里的位置全乱。alpha>8 避开羽化边缘的浮尘。
    """
    fp = bundle_file_path(bundle, file)
    if fp is None:
        return None
    img = Image.open(fp).convert("RGBA")
    a = np.array(img)[..., 3]
    ys, xs = np.where(a > 8)
    if len(ys) == 0:
        return None
    x0, y0, x1, y1 = int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())
    return {
        "rgba": img.crop((x0, y0, x1 + 1, y1 + 1)),
        "bbox": [x0, y0, x1, y1],
        "w": x1 - x0 + 1,
        "h": y1 - y0 + 1,
        "area": int((a > 8).sum()),
    }


def bundle_order(bundle: str | Path) -> list[tuple[str, str, int]]:
    """(组名, 文件名, hold) 的展开顺序 = 动画播放顺序。

    清单（durations.json）是权威；没有清单就退化成
    「frames/*.png 或根下 PNG 排序、一组、hold=1」。只列真实存在的文件，
    analyze_bundle / render_layout 都用它对齐 srcIndex → 文件。
    """
    b = Path(bundle)
    manifest = bundle_manifest(b)
    order: list[tuple[str, str, int]] = []
    if manifest:
        for gname, g in manifest.items():
            if not isinstance(g, dict) or not g.get("frames"):
                raise ValueError("invalid sequence group")
            for item in (g.get("frames") or []):
                fname = str((item or {}).get("file") or "")
                if not fname or bundle_file_path(b, fname) is None:
                    raise ValueError("missing declared frame: " + fname)
                order.append((str(gname), fname,
                              max(1, int((item or {}).get("hold") or 1))))
    if not order:
        for p in bundle_frames(b):
            order.append((b.name, p.name, 1))
    return order


def analyze_bundle(path: str | Path) -> dict:
    """帧序列目录 → 和 analyze_sheet 同构的结果（kind="bundle"）。

    清单（durations.json）是权威：帧顺序、每帧 hold、组名、loop、fps 都从它来。
    """
    b = Path(path)
    manifest = bundle_manifest(b)
    loops: dict[str, bool] = {}
    fps = 12.0
    if manifest:
        for gname, g in manifest.items():
            if not isinstance(g, dict):
                continue
            loops[str(gname)] = bool(g.get("loop", False))
            if g.get("fps"):
                fps = float(g["fps"])
    order = bundle_order(b)
    if not order:
        gname = b.name
        loops[gname] = True

    frames: list[dict] = []
    cells_by_group: dict[str, list[int]] = {}
    group_names: list[str] = []
    if len(order) > BUNDLE_MAX:
        raise ValueError(f"sequence exceeds {BUNDLE_MAX} frames")
    sizes = set()
    for gname, fname, hold in order:
        with Image.open(bundle_file_path(b, fname)) as raw:
            sizes.add(raw.size)
        cut = load_frame_cut(b, fname)
        if cut is None:
            raise ValueError("empty source frame: " + fname)
        if gname not in cells_by_group:
            cells_by_group[gname] = []
            group_names.append(gname)
        i = len(frames)
        cells_by_group[gname].append(i)
        frames.append({
            "index": i,
            "row": 0,
            "col": i,
            "group": len(group_names) - 1,
            "rect": [cut["bbox"][0], cut["bbox"][1], cut["bbox"][2], cut["bbox"][3]],
            "bbox": cut["bbox"],
            "cutw": cut["w"],
            "cuth": cut["h"],
            "area": cut["area"],
            "hold": hold,
            "file": fname,
            "_rgba": cut["rgba"],
        })
    maxw = max((f["cutw"] for f in frames), default=1)
    maxh = max((f["cuth"] for f in frames), default=1)
    return {
        "kind": "bundle",
        "source_canvas": list(next(iter(sizes))) if len(sizes) == 1 else None,
        "size": [int(maxw), int(maxh)],
        "grid": {"rows": 1, "cols": max(1, len(frames)), "cells": [],
                 "style": "frame-bundle"},
        "groups": [{"name": g, "cells": cells_by_group[g],
                    "loop": loops.get(g, True)} for g in group_names],
        "frames": frames,
        "fps": fps,
    }


# --------------------------------------------------------------------------
# 布局 → 游戏帧
# --------------------------------------------------------------------------
def build_durations(layout: dict) -> dict:
    fps = float(layout.get("fps") or 12)
    out = {}
    for g in layout.get("groups", []):
        items = []
        total = 0
        for i, f in enumerate(g.get("frames", [])):
            hold = max(1, int(f.get("hold", 1)))
            total += hold
            items.append({
                "index": i,
                "file": f"{g['name']}_{i}.png",
                "hold": hold,
                "duration": float(hold),     # Godot SpriteFrames: duration 是 speed 的倍数
                "ms": round(1000.0 * hold / fps, 1),
            })
        out[g["name"]] = {
            "fps": fps,
            "speed": fps,
            "loop": bool(g.get("loop", False)),
            "frames": items,
            "total_ticks": total,
            "total_ms": round(1000.0 * total / fps, 1),
        }
    return out


def original_frame(bundle, name, size, scale=1, x=0, y=0):
    """Keep the source canvas registration and full RGBA, including transparent edges."""
    path = bundle_file_path(bundle, name)
    if not path:
        raise ValueError("missing source frame: " + str(name))
    with Image.open(path) as image:
        rgba = image.convert("RGBA")
    if rgba.size != size:
        raise ValueError("source texture dimensions changed; choose a new batch/canvas")
    if scale == 1 and not (x or y):
        return rgba
    resized = rgba.resize((max(1, round(size[0]*scale)), max(1, round(size[1]*scale))),
                          Image.Resampling.NEAREST)
    canvas = Image.new("RGBA", size)
    canvas.paste(resized, ((size[0]-resized.width)//2+x, size[1]-resized.height+y))
    return canvas


def render_layout(layout: dict, sheet_path: str | Path, out_dir: str | Path,
                  dry: bool = False, contact: bool = True) -> dict:
    """按布局把每一帧抠图 + 缩放 + 偏移，落成 PNG 和 durations.json。

    画布尺寸来自 target.grid / target.grid_h；动画帧测试用大画布，
    接游戏用 80×80。

    sheet_path 可以是**帧序列目录**（K 帧导出 / 本台导出）：那种输入已经是
    抠好的 RGBA 帧，直接按 file 载入，不再走 cut_cell 的背景泛洪 ——
    对透明帧再抠一次是二次破坏。
    """
    sheet_path = Path(sheet_path)
    out_dir = Path(out_dir)
    is_bun = is_bundle(sheet_path)
    rgb = None if is_bun else load_rgb(sheet_path)
    # bundle：srcIndex -> 文件名（layout 里带 file 就直接用 file，兜底才查表）
    bun_order = bundle_order(sheet_path) if is_bun else []
    target = layout.get("target") or {}
    base = float(target.get("base_scale") or 1.0)
    grid = int(target.get("grid") or FRAME_GRID)
    grid_h = int(target.get("grid_h") or grid)
    cx = int(target.get("cx") or FRAME_CX)
    foot = int(target.get("foot") or FRAME_FOOT)
    edge = target.get("edge") if target.get("edge") in EDGE_MODES else DEFAULT_EDGE
    down = target.get("downsample") if target.get("downsample") in DOWNSAMPLE_MODES \
        else DEFAULT_DOWNSAMPLE
    pal_k = int(target.get("palette_k") or 0)

    cut_cache: dict[tuple, dict] = {}
    result = {"ok": True, "sheet": str(sheet_path), "out_dir": str(out_dir),
              "dry_run": bool(dry), "edge": edge, "downsample": down,
              "palette_k": pal_k, "groups": {}, "frames": []}
    contact_imgs: list[tuple[str, Image.Image]] = []

    def cut_of(f: dict) -> dict | None:
        """一帧的抠图：bundle 直接读 RGBA 文件，规格表按 rect 抠。"""
        if is_bun:
            fname = f.get("file")
            if not fname:
                si = int(f.get("srcIndex", -1))
                if 0 <= si < len(bun_order):
                    fname = bun_order[si][1]
            if not fname:
                return None
            ck = ("file", fname)
            if ck not in cut_cache:
                cut_cache[ck] = load_frame_cut(sheet_path, fname)
            return cut_cache[ck]
        rect = tuple(int(v) for v in f.get("rect") or [])
        if len(rect) != 4:
            return None
        if rect not in cut_cache:
            cut_cache[rect] = cut_cell(rgb, list(rect))
        return cut_cache[rect]

    # 先抠一遍全部格子，才能算出「同批共享」的调色板
    all_cuts: list[Image.Image] = []
    for g in layout.get("groups", []):
        for f in g.get("frames", []):
            got = cut_of(f)
            if got is not None:
                all_cuts.append(got["rgba"])
    palette = build_palette(all_cuts, pal_k) if pal_k > 0 else None

    for g in layout.get("groups", []):
        gname = g.get("name") or "anim"
        ginfo = {"frames": [], "total_ticks": 0}
        for i, f in enumerate(g.get("frames", [])):
            got = cut_of(f)
            if got is None:
                result["frames"].append({"group": gname, "index": i,
                                         "error": "取帧失败（rect 内没有前景 / 帧文件缺失）"})
                continue
            scale = base * float(f.get("scale", 1.0))
            ox = int(f.get("offsetX", 0))
            oy = int(f.get("offsetY", 0))
            if is_bun and target.get("size_mode") == "source":
                frame = original_frame(sheet_path, f["file"], (grid, grid_h), scale, ox, oy)
            else:
                frame = compose_frame(got["rgba"], scale, ox, oy, grid, cx, foot, edge,
                                      downsample=down, palette=palette, grid_h=grid_h)
            name = f"{gname}_{i}.png"
            if not dry:
                out_dir.mkdir(parents=True, exist_ok=True)
                frame.save(out_dir / name)
            rep = bbox_report(frame)
            rep.update({"group": gname, "index": i, "file": name,
                        "hold": max(1, int(f.get("hold", 1))),
                        "scale": round(scale, 4), "offset": [ox, oy]})
            result["frames"].append(rep)
            ginfo["frames"].append(rep)
            ginfo["total_ticks"] += max(1, int(f.get("hold", 1)))
            contact_imgs.append((name, frame))
        result["groups"][gname] = ginfo

    result["durations"] = build_durations(layout)

    if contact and contact_imgs:
        cols = min(6, len(contact_imgs))
        rows = (len(contact_imgs) + cols - 1) // cols
        pad = 4
        # 动画帧测试的画布不是正方形，缩略图按比例缩，别拉变形
        fw, fh = contact_imgs[0][1].size
        tile_h = 160
        tile_w = max(1, int(round(tile_h * fw / fh)))
        cs = Image.new("RGBA", (cols * (tile_w + pad) + pad,
                                rows * (tile_h + pad) + pad), (22, 24, 30, 255))
        for i, (_name, im) in enumerate(contact_imgs):
            big = im.resize((tile_w, tile_h), Image.LANCZOS)
            x = pad + (i % cols) * (tile_w + pad)
            y = pad + (i // cols) * (tile_h + pad)
            cs.alpha_composite(big, (x, y))
        if not dry:
            out_dir.mkdir(parents=True, exist_ok=True)
            cs.save(out_dir / "_contact.png")
        result["contact_sheet"] = str(out_dir / "_contact.png")

    if not dry:
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / "durations.json").write_text(
            json.dumps(result["durations"], ensure_ascii=False, indent=2),
            encoding="utf-8")
    return result


# --------------------------------------------------------------------------
# 自检
# --------------------------------------------------------------------------
def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--sheet", default="docs/refs/ai/gen/20261201-170411-437871/raw.png")
    ap.add_argument("--debug-dir", default="art/screenshots/_studio")
    ap.add_argument("--target-h", type=float, default=50.0)
    args = ap.parse_args()

    sheet = ROOT / args.sheet
    out = ROOT / args.debug_dir
    out.mkdir(parents=True, exist_ok=True)

    res = analyze_sheet(sheet)
    g = res["grid"]
    print(f"grid: {g['rows']} 行 × {g['cols']} 列")
    print("groups:", [(x["name"], x["cells"]) for x in res["groups"]])
    print(f"cells: {len(g['cells'])}  cut: {len(res['frames'])}")
    scale = suggest_scale(res["frames"], args.target_h)
    print(f"同批统一缩放 = {scale}")

    base = Image.open(sheet).convert("RGB")
    d = ImageDraw.Draw(base)
    for c in g["cells"]:
        d.rectangle(c["rect"], outline=(255, 0, 128), width=3)
    for ginfo in res["groups"]:
        cell = g["cells"][ginfo["cells"][0]]
        d.text((cell["rect"][0] + 8, cell["rect"][1] + 8), ginfo["name"],
               fill=(255, 0, 128))
    base.save(out / "01_grid.png")

    tile_w, tile_h = 160, 160
    sheet_img = Image.new("RGBA", (tile_w * 6, tile_h * 2), (24, 22, 34, 255))
    for n, f in enumerate(res["frames"]):
        f["_rgba"].save(out / f"cut_{f['index']:02d}.png")
        fr = compose_frame(f["_rgba"], scale, 0, 0)
        print(f"  #{f['index']:02d} r{f['row']}c{f['col']} g{f['group']} "
              f"cut {f['cutw']}x{f['cuth']} -> {bbox_report(fr)}")
        big = fr.resize((tile_w, tile_h), Image.NEAREST)
        sheet_img.alpha_composite(big, (tile_w * (n % 6), tile_h * (n // 6)))
    sheet_img.save(out / "02_frames_80.png")

    strip_w = 240
    strip = Image.new("RGBA", (strip_w * len(res["frames"]), 400), (24, 22, 34, 255))
    for i, f in enumerate(res["frames"]):
        im = f["_rgba"]
        k = min(1.0, (strip_w - 8) / im.width, (400 - 8) / im.height)
        im = im.resize((max(1, int(im.width * k)), max(1, int(im.height * k))),
                       Image.LANCZOS)
        strip.alpha_composite(im, (strip_w * i + (strip_w - im.width) // 2,
                                   400 - im.height - 4))
    strip.save(out / "03_cutouts.png")
    print("debug ->", out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
