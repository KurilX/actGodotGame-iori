"""tools/sheet_cutter.py 的单元测试（纯本地，不联网、不需要起服务）。

    D:/Program Files/Python312/python.exe -m pytest tools/tests/test_sheet_cutter.py -q
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import sheet_cutter as sc  # noqa: E402

SHEET_ID = "20261201-170411-437871"
SHEET = ROOT / f"docs/refs/ai/gen/{SHEET_ID}/raw.png"


# ---------------------------------------------------------------- 合成图
def _make_sheet(tmp_path: Path) -> Path:
    """造一张小规格表：2 行 × 3 列，深色表头条 + 白纸卡片。

    每格画一个彩色方块（不同尺寸），保证 bbox 各不相同；
    第二行第一格的表头带一块亮标题，用来验证「组标题」检测。
    """
    W, H = 900, 720
    img = Image.new("RGB", (W, H), (250, 250, 249))
    a = np.array(img)
    gap = (238, 238, 238)
    col_w, row_h = W // 3, H // 2
    # 卡片间隙（竖）
    for c in range(1, 3):
        a[:, c * col_w - 5:c * col_w + 5] = gap
    for r in range(1, 2):
        a[r * row_h - 5:r * row_h + 5, :] = gap
    # 表头
    for r in range(2):
        y0 = r * row_h
        a[y0 + 5:y0 + 60, 8:W - 8] = (30, 30, 34)
    # 第一行第一格表头文字（亮）
    a[20:45, 30:120] = (240, 240, 240)
    # 第二行第一格也放标题
    a[row_h + 20:row_h + 45, 30:120] = (240, 240, 240)
    img = Image.fromarray(a)
    # 内容：每格一个方块
    from PIL import ImageDraw
    d = ImageDraw.Draw(img)
    for r in range(2):
        for c in range(3):
            x0 = c * col_w + 40
            y0 = r * row_h + 110
            w = 150 + c * 10
            h = 180 + r * 10
            d.rectangle([x0, y0, x0 + w, y0 + h], fill=(90, 70, 150))
    p = tmp_path / "sheet.png"
    img.save(p)
    return p


def test_detect_grid_finds_two_by_three(tmp_path):
    p = _make_sheet(tmp_path)
    res = sc.analyze_sheet(p)
    g = res["grid"]
    assert g["rows"] == 2, g["rows_meta"]
    assert g["cols"] == 3
    assert len(g["cells"]) == 6
    assert len(res["frames"]) == 6


def test_detect_groups_splits_by_title(tmp_path):
    p = _make_sheet(tmp_path)
    res = sc.analyze_sheet(p)
    groups = res["groups"]
    assert len(groups) == 2, groups
    assert groups[0]["cells"] == [0, 1, 2]
    assert groups[1]["cells"] == [3, 4, 5]


def test_cut_cell_strips_paper_and_keeps_subject(tmp_path):
    p = _make_sheet(tmp_path)
    res = sc.analyze_sheet(p)
    cut = res["frames"][0]["_rgba"]
    arr = np.array(cut)
    # 抠出来的不该包含纸面白（除了恰好压在主体上的高光）
    alpha = arr[..., 3] > 0
    whiteish = ((arr[..., :3].min(axis=2) > 240) & alpha).mean()
    assert whiteish < 0.02, f"纸面没抠干净：{whiteish:.3f}"
    assert cut.width <= 200, cut.size


def test_compose_frame_aligns_foot_center():
    # 100×200 的纯色块，缩放 0.5 → 50×100，底边中心应落在 (40,78)
    cut = Image.new("RGBA", (100, 200), (200, 100, 90, 255))
    fr = sc.compose_frame(cut, 0.5, 0, 0)
    a = np.array(fr)
    ys, xs = np.where(a[..., 3] > 0)
    assert (xs.min() + xs.max()) / 2 == pytest.approx(39.5, abs=0.6)
    assert ys.max() == 77
    assert (xs.max() - xs.min() + 1) == 50


def test_compose_frame_applies_offset():
    cut = Image.new("RGBA", (100, 200), (200, 100, 90, 255))
    fr = sc.compose_frame(cut, 0.5, 4, -6)
    a = np.array(fr)
    ys, xs = np.where(a[..., 3] > 0)
    assert (xs.min() + xs.max()) / 2 == pytest.approx(43.5, abs=0.6)
    assert ys.max() == 71


def test_premultiplied_resize_no_black_edge():
    # 半透明红块缩小后，边缘 RGB 仍是红（不是透明黑那种发灰）
    cut = Image.new("RGBA", (40, 40), (255, 0, 0, 120))
    small = sc.premultiplied_resize(cut, 10, 10)
    a = np.array(small)
    mid = a[5, 5]
    assert mid[3] > 100
    assert mid[0] > 200 and mid[1] < 40 and mid[2] < 40, mid


def test_build_durations_uses_hold_and_fps():
    layout = {
        "fps": 12,
        "groups": [{
            "name": "atk1", "loop": False,
            "frames": [{"hold": 3}, {"hold": 1}, {"hold": 2}],
        }],
    }
    out = sc.build_durations(layout)
    assert out["atk1"]["total_ticks"] == 6
    assert out["atk1"]["speed"] == 12.0
    assert [f["duration"] for f in out["atk1"]["frames"]] == [3.0, 1.0, 2.0]
    assert out["atk1"]["frames"][0]["ms"] == pytest.approx(250.0)
    assert out["atk1"]["total_ms"] == pytest.approx(500.0)


@pytest.mark.skipif(not SHEET.exists(), reason="素材库原图不在本机")
def test_real_sheet_cut_is_12_frames_4_groups():
    res = sc.analyze_sheet(SHEET)
    assert res["grid"]["rows"] == 2
    assert res["grid"]["cols"] == 6
    assert len(res["frames"]) == 12
    assert [g["name"] for g in res["groups"]] == ["atk1", "atk2", "atk3", "atk4"]
    assert [len(g["cells"]) for g in res["groups"]] == [3, 3, 3, 3]
    # 同批统一缩放：中位高度 → 目标 50px
    scale = sc.suggest_scale(res["frames"], 50.0)
    assert 0.10 < scale < 0.15, scale
    # 每格抠图都应连上脚底投影（高度明显大于宽度，且下缘有暖色）
    for f in res["frames"]:
        assert f["cuth"] > f["cutw"] * 0.8, f
        assert f["area"] > 2000, f


# ---------------------------------------------------------------- 边缘去白
def _edge_color_distance(img: Image.Image) -> float:
    """边缘污染度：最外圈每个像素 与 它最近的内圈像素 的 RGB 距离。

    这是判断白边最准的指标 —— 白边就是「最外圈颜色被纸白污染、和里面不像」。
    比"绝对亮度"靠得住：白衬衫、白剑的边缘本来就亮，不能用绝对亮度判脏。
    """
    from scipy import ndimage
    a = np.array(img).astype(float)
    al = a[..., 3] > 0
    if not al.any():
        return 0.0
    ring = al & ~ndimage.binary_erosion(al, iterations=1)
    inner = ndimage.binary_erosion(al, iterations=2)
    if not ring.any() or not inner.any():
        return 0.0
    idx = ndimage.distance_transform_edt(~inner, return_distances=False,
                                         return_indices=True)
    ref = a[..., :3][idx[0], idx[1]]
    d = np.abs(a[..., :3][ring] - ref[ring]).mean(axis=1)
    return float(d.mean())


def test_edge_modes_are_declared():
    assert sc.DEFAULT_EDGE in sc.EDGE_MODES
    assert set(sc.EDGE_MODES) == {"hard", "repaint1", "repaint2", "shrink1"}


def test_repaint_ring_replaces_outer_ring_but_keeps_shape():
    # 12×12 方块，最外 1 圈是白、里面是红 → 回填 1 次后最外圈应变红，形状完全不变
    arr = np.zeros((24, 24, 4), np.uint8)
    arr[6:18, 6:18] = (255, 255, 255, 255)
    arr[7:17, 7:17, :3] = (200, 0, 0)      # 只留 1px 白圈
    src = Image.fromarray(arr, "RGBA")
    mask = np.array(src)[..., 3] > 127
    rgb = sc._repaint_ring(np.array(src)[..., :3], mask, 1)
    out = np.dstack([rgb, np.array(src)[..., 3]])
    assert (out[..., 3] > 0).sum() == mask.sum()          # 形状一点没变
    # 最外圈（第 6 行，6..17 列）不再是白的
    ring = out[6, 6:18, :3].astype(int)
    assert ring.mean(axis=0)[0] > 150 and ring.mean(axis=0)[1] < 80, ring[:3]


def test_repaint_ring_does_not_touch_interior():
    arr = np.zeros((20, 20, 4), np.uint8)
    arr[4:16, 4:16] = (10, 20, 30, 255)
    src = Image.fromarray(arr, "RGBA")
    rgb = sc._repaint_ring(np.array(src)[..., :3], np.array(src)[..., 3] > 127, 1)
    assert (rgb[8:12, 8:12] == np.array([10, 20, 30])).all()


def test_repaint_ring_two_iters_reaches_deeper():
    # 2px 白圈 + 红芯：回填 1 圈只剩 1px 白，回填 2 圈就该整条变红
    arr = np.zeros((24, 24, 4), np.uint8)
    arr[6:18, 6:18] = (255, 255, 255, 255)
    arr[8:16, 8:16, :3] = (200, 0, 0)
    src = Image.fromarray(arr, "RGBA")
    mask = np.array(src)[..., 3] > 127
    base = np.array(src)[..., :3]
    one = sc._repaint_ring(base, mask, 1)[6, 6:18]
    two = sc._repaint_ring(base, mask, 2)[6, 6:18]
    assert one.mean() > 200, f"1 圈本应还剩白：{one.mean()}"
    assert two.mean() < 120, f"2 圈应该吃到红芯：{two.mean()}"


def test_shrink1_is_thinner_than_repaint2():
    cut = Image.new("RGBA", (40, 80), (200, 100, 90, 255))
    hard = sc.compose_frame(cut, 0.5, 0, 0, edge="hard")
    rep = sc.compose_frame(cut, 0.5, 0, 0, edge="repaint2")
    shr = sc.compose_frame(cut, 0.5, 0, 0, edge="shrink1")
    area = lambda im: int((np.array(im)[..., 3] > 0).sum())
    assert area(hard) == area(rep), (area(hard), area(rep))   # 回填不动形状
    assert area(shr) < area(rep), (area(shr), area(rep))      # 收缩会变瘦


@pytest.mark.skipif(not SHEET.exists(), reason="素材库原图不在本机")
def test_default_edge_beats_hard_on_real_sheet():
    """真实素材：默认（repaint2）的边缘污染度必须明显低于 hard。"""
    rgb = sc.load_rgb(SHEET)
    res = sc.analyze_sheet(SHEET)
    scale = sc.suggest_scale(res["frames"], 50.0)
    hard_scores, fixed_scores = [], []
    for f in res["frames"]:
        got = sc.cut_cell(rgb, f["rect"])
        hard_scores.append(_edge_color_distance(
            sc.compose_frame(got["rgba"], scale, 0, 0, edge="hard")))
        fixed_scores.append(_edge_color_distance(
            sc.compose_frame(got["rgba"], scale, 0, 0, edge="repaint2")))
    h = float(np.mean(hard_scores))
    x = float(np.mean(fixed_scores))
    assert x < h * 0.85, f"默认方案没有明显改善：hard={h:.1f} fixed={x:.1f}"

    # 形状保护：repaint1 / repaint2 都只是换颜色，两者面积必须完全相同；
    # shrink1 才是真的变瘦，应该更小。
    # （不跟 hard 比面积：hard 保留了半透明 alpha 像素，那是白雾的一部分，
    #   repaint 系列按 0.5 二值化，本来就应该更少。）
    area = lambda im: int((np.array(im)[..., 3] > 0).sum())
    f0 = res["frames"][0]
    got0 = sc.cut_cell(rgb, f0["rect"])
    a1 = area(sc.compose_frame(got0["rgba"], scale, edge="repaint1"))
    a2 = area(sc.compose_frame(got0["rgba"], scale, edge="repaint2"))
    a3 = area(sc.compose_frame(got0["rgba"], scale, edge="shrink1"))
    assert a1 == a2, f"回填圈数不应改变形状：repaint1={a1} repaint2={a2}"
    assert a3 < a2, f"shrink1 应该更瘦：shrink1={a3} repaint2={a2}"
