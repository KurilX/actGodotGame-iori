"""tools/sheet_studio_server.py 的单元测试（纯本地，不起服务、不联网）。

    D:/Program Files/Python312/python.exe -m pytest tools/tests/test_sheet_studio_server.py -q

重点守两件曾经真实翻过车的事：

1. 冷缓存并发 analyze 惊群。页面一打开就并发打 25 个 /api/frame，每个 handler
   都先调 analyze()。没有单飞锁时 25 个线程各跑一遍 analyze_sheet：
   实测 25 并发 35 秒、烧 182 秒 CPU，页面一直停在「分析中…」。
2. analyze 的缓存要用 mtime 失效，换图/改图之后不能拿旧结果。

第 2 条用「同一路径换内容」验证；第 1 条用「并发调用只应触发一次真正的
analyze_sheet」验证。
"""
from __future__ import annotations

import json
import sys
import threading
import time
from pathlib import Path

import numpy as np
import pytest
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import sheet_cutter as sc  # noqa: E402
import sheet_studio_server as srv  # noqa: E402


# ---------------------------------------------------------------- 合成素材
def _make_sheet(tmp_path: Path, tag: int = 0, name: str = "sheet.png") -> Path:
    """造一张 1 行 × 2 列的小规格表：米黄格底 + 白色格线 + 两个色块。"""
    W, H = 600, 300
    img = Image.new("RGB", (W, H), (237, 224, 209))     # 米黄格底
    d = ImageDraw.Draw(img)
    d.line([(298, 0), (298, H)], fill=(255, 255, 255), width=6)   # 中缝白线
    # 格边白线
    d.rectangle([0, 0, W - 1, H - 1], outline=(255, 255, 255), width=6)
    # 两个内容块（颜色随 tag 变，用来测 mtime 失效）
    c1 = (90, 70, 150 + tag % 40)
    c2 = (60, 120, 90 + tag % 40)
    d.rectangle([90, 90, 220, 240], fill=c1)
    d.rectangle([380, 100, 520, 235], fill=c2)
    p = tmp_path / name
    img.save(p)
    return p


def _reset_caches():
    srv._ANALYZE_CACHE.clear()
    srv._CUT_CACHE.clear()
    srv._PALETTE_CACHE.clear()
    srv._ANALYZE_LOCKS.clear()


@pytest.fixture(autouse=True)
def _allow_outside_root(monkeypatch):
    """合成素材放在 pytest 的 tmp 目录里（不在仓库内），而 analyze() 会调 rel()
    把路径转成仓库相对路径 —— 直接用会抛 ValueError。这里让 rel 只回文件名，
    这样这里测的是缓存/并发逻辑，而不是路径约束（路径越界另有 resolve_image 管）。
    """
    monkeypatch.setattr(srv, "rel", lambda p: Path(p).name)
    _reset_caches()
    yield
    _reset_caches()


# ---------------------------------------------------------------- 单飞锁
def test_cold_concurrent_analyze_runs_sheet_cutter_once(tmp_path, monkeypatch):
    """冷缓存下 N 个线程同时 analyze 同一张表 —— analyze_sheet 只能真跑一次。

    这正是「页面一直卡在分析中」的根因：没有单飞锁时 25 个 handler 各跑一遍。
    """
    p = _make_sheet(tmp_path)
    _reset_caches()

    calls = []
    real = srv.sheet_cutter.analyze_sheet

    def counting(path):
        calls.append(path)
        time.sleep(0.25)          # 放大竞争窗口，让没锁的实现必然重复进
        return real(path)

    monkeypatch.setattr(srv.sheet_cutter, "analyze_sheet", counting)

    N = 12
    results: list[dict] = []
    errors: list[BaseException] = []
    barrier = threading.Barrier(N)

    def worker():
        try:
            barrier.wait(timeout=10)      # 尽量同时开跑
            results.append(srv.analyze(p))
        except BaseException as exc:      # noqa: BLE001 - 测试要收集全部异常
            errors.append(exc)

    threads = [threading.Thread(target=worker) for _ in range(N)]
    t0 = time.time()
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=60)
    elapsed = time.time() - t0

    assert not errors, f"并发调用抛异常：{errors!r}"
    assert len(results) == N
    assert len(calls) == 1, f"analyze_sheet 被跑了 {len(calls)} 次，单飞锁失效"
    # 一次真分析 + 其余等锁，不该比「跑 N 次」快才算对，但应以单次量级为准
    assert elapsed < 0.25 * N, f"并发耗时 {elapsed:.2f}s，看起来没走单飞"

    # 所有调用者拿到的是同一份结果
    ids = {id(r) for r in results}
    assert len(ids) == 1, "并发调用没有共享同一份分析结果"


def test_warm_cache_skips_analyze_entirely(tmp_path, monkeypatch):
    """热缓存下再调 analyze 不应再碰 analyze_sheet。"""
    p = _make_sheet(tmp_path)
    _reset_caches()
    first = srv.analyze(p)

    def boom(path):
        raise AssertionError("热缓存不该再跑 analyze_sheet")

    monkeypatch.setattr(srv.sheet_cutter, "analyze_sheet", boom)
    again = srv.analyze(p)
    assert again is first


def test_cache_invalidated_by_mtime(tmp_path):
    """同一路径换内容（mtime 变）必须重新分析，不能拿旧结果。"""
    p = _make_sheet(tmp_path, tag=0)
    _reset_caches()
    a = srv.analyze(p)

    time.sleep(0.05)                      # 让 mtime 确实变一下
    _make_sheet(tmp_path, tag=7)          # 覆盖同一个文件
    b = srv.analyze(p)

    assert a is not b, "mtime 变了却命中了旧缓存"
    assert b["_mtime"] != a["_mtime"]


# ---------------------------------------------------------------- 返回值形状
def test_analyze_payload_shape(tmp_path):
    """前端依赖这些字段，改了要连着前端一起改。"""
    p = _make_sheet(tmp_path)
    _reset_caches()
    data = srv.analyze(p)

    for key in ("sheet", "id", "_mtime", "size", "grid", "groups",
                "frames", "base_scale", "canvas"):
        assert key in data, f"analyze 结果缺字段 {key}"

    assert data["frames"], "合成表应该切出帧"
    for f in data["frames"]:
        assert not any(k.startswith("_") for k in f), \
            f"私有字段（_rgba 等）泄漏到 JSON 里了：{f.keys()}"
        assert {"index", "rect", "cutw", "cuth"} <= set(f)

    canvas = data["canvas"]
    assert canvas["grid_w"] > 0 and canvas["grid_h"] > 0
    # 默认原分辨率：动画帧测试要 1:1，不能被压成游戏规格 80×80
    assert data["base_scale"] == 1.0


def test_analyze_caches_cut_results_for_frame_endpoint(tmp_path):
    """/api/frame 靠 analyze 顺手塞的 _CUT_CACHE；不塞就要重抠（每帧几百毫秒）。"""
    p = _make_sheet(tmp_path)
    _reset_caches()
    data = srv.analyze(p)
    key = str(p.resolve())
    for f in data["frames"]:
        rect = tuple(int(v) for v in f["rect"])
        assert (key, rect) in srv._CUT_CACHE, f"帧 {f['index']} 的抠图没进缓存"


# ---------------------------------------------------------------- 帧序列目录（bundle）
def _make_bundle(tmp_path: Path, n: int = 3, with_manifest: bool = True,
                 subdir: bool = True) -> Path:
    """造一个帧序列目录：n 张 RGBA 帧（每张一个实心方块），可选 durations.json。

    subdir=True 模拟 K 帧导出（frames/ 子目录）；False 模拟本台导出（根下 PNG）。
    """
    b = tmp_path / "bundle"
    fr = b / "frames" if subdir else b
    fr.mkdir(parents=True, exist_ok=True)
    for i in range(n):
        img = Image.new("RGBA", (40, 50), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        # 每帧不同颜色/位置，验证「按文件取帧」没串
        d.rectangle([2 + i, 2, 20 + i, 30], fill=(40 + i * 50, 80, 200, 255))
        img.save(fr / f"g_{i:03d}.png")
    if with_manifest:
        items = [{"index": i, "file": f"g_{i:03d}.png", "hold": 1 + i}
                 for i in range(n)]
        (b / "durations.json").write_text(json.dumps(
            {"atk": {"fps": 24, "loop": True, "frames": items}}, ensure_ascii=False),
            encoding="utf-8")
    return b


def test_is_bundle_rejects_plain_dirs(tmp_path):
    """只有 PNG 不算帧序列（kframes/_ui/ 那种截图堆不能被误认）。"""
    plain = tmp_path / "shots"
    plain.mkdir()
    Image.new("RGBA", (10, 10)).save(plain / "a.png")
    assert not sc.is_bundle(plain)
    assert not sc.is_bundle(tmp_path / "nope")
    assert not sc.is_bundle(_make_sheet(tmp_path))   # 规格表图不是


def test_analyze_bundle_reads_manifest(tmp_path):
    """durations.json 是权威：顺序、hold、fps、loop 都要带出来。"""
    b = _make_bundle(tmp_path, n=3)
    _reset_caches()
    data = srv.analyze(b)
    assert data["kind"] == "bundle"
    assert data["fps"] == 24
    assert len(data["frames"]) == 3
    assert [f["file"] for f in data["frames"]] == ["g_000.png", "g_001.png", "g_002.png"]
    assert [f["hold"] for f in data["frames"]] == [1, 2, 3]
    assert data["groups"][0]["name"] == "atk"
    assert data["groups"][0]["cells"] == [0, 1, 2]
    assert data["groups"][0]["loop"] is True
    # 私有字段不外泄
    for f in data["frames"]:
        assert not any(k.startswith("_") for k in f)


def test_analyze_bundle_without_manifest(tmp_path):
    """没有清单就退化：全部帧一组、hold=1。"""
    b = _make_bundle(tmp_path, n=2, with_manifest=False)
    _reset_caches()
    data = srv.analyze(b)
    assert len(data["frames"]) == 2
    assert data["groups"][0]["cells"] == [0, 1]
    assert all(f["hold"] == 1 for f in data["frames"])


def test_bundle_frames_stay_separate(tmp_path):
    """「按文件取帧」不能串：两帧内容不同，取出来就得不同。"""
    b = _make_bundle(tmp_path, n=2)
    _reset_caches()
    data = srv.analyze(b)
    f0 = srv.get_cut(b, data["frames"][0])
    f1 = srv.get_cut(b, data["frames"][1])
    assert f0 is not None and f1 is not None
    import numpy as np
    a0 = np.array(f0["rgba"])
    a1 = np.array(f1["rgba"])
    assert not (a0 == a1).all(), "两帧像素一模一样，缓存串了"


def test_bundle_rect_is_bbox_not_canvas(tmp_path):
    """rect 是内容 bbox（compose_frame 按底边中心锚定），不是整幅画布。"""
    b = _make_bundle(tmp_path, n=1)
    _reset_caches()
    data = srv.analyze(b)
    f = data["frames"][0]
    # 40×50 的画布里画了 2..20 × 2..30 的方块
    assert f["rect"] == [2, 2, 20, 30], f["rect"]
    assert f["cutw"] == 19 and f["cuth"] == 29


def test_render_layout_from_bundle(tmp_path):
    """帧序列导出：file 字段要能把每帧送到正确的 PNG。"""
    b = _make_bundle(tmp_path, n=2)
    _reset_caches()
    data = srv.analyze(b)
    layout = srv.default_layout(data)
    out = tmp_path / "out"
    res = sc.render_layout(layout, b, out, dry=False)
    assert res["ok"] and not res.get("frames")[0].get("error"), res["frames"]
    files = sorted(p.name for p in out.glob("*.png"))
    assert files == ["_contact.png", "atk_0.png", "atk_1.png"], files
    assert (out / "durations.json").is_file()


def test_list_sheets_includes_bundles(tmp_path, monkeypatch):
    """导入入口 = 帧序列出现在 /api/sheets 里，带 kind/frames 标记。"""
    monkeypatch.setattr(srv, "ROOT", tmp_path)
    _reset_caches()
    kb = tmp_path / "docs/refs/ai/kframes/exp1"
    _make_bundle(kb.parent, n=2)          # 造出 kframes/bundle
    (kb.parent / "bundle").rename(kb)
    sheet = _make_sheet(tmp_path / "docs/refs/ai")
    items = {it["path"]: it for it in srv.list_sheets()}
    hit = [v for k, v in items.items() if "exp1" in k]
    assert hit, f"帧序列没进列表：{list(items)}"
    assert hit[0]["kind"] == "bundle"
    assert hit[0]["frames"] == 2
    assert any(v["kind"] == "sheet" for v in items.values()), "规格表不能被挤掉"


# ---------------------------------------------------------------- 边界
def test_analyze_real_sheet_if_present():
    """真实素材（不在本机就跳过）：默认那张表要能切出 25 帧 / 4 组。"""
    sheet = ROOT / "docs/refs/ai/gen/20261202-171754-d6c27d/raw.png"
    if not sheet.exists():
        pytest.skip("素材库原图不在本机")
    _reset_caches()
    data = srv.analyze(sheet)
    assert data["grid"]["rows"] == 4
    assert data["grid"]["cols"] == 8
    assert len(data["frames"]) == 25
    assert len(data["groups"]) == 4
    # 动画帧测试默认原分辨率，画布按内容算（实测 290×287）
    assert data["base_scale"] == 1.0
    assert data["canvas"]["grid_w"] < 1000, "不该被压成游戏规格"
