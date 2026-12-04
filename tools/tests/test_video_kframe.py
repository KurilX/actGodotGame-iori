"""视频 K 帧工作台的离线测试：抽帧、抠图、暂存草稿、导出。不联网。"""
import io
import json
import sys
import threading
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

TOOLS = Path(__file__).resolve().parent.parent
ROOT = TOOLS.parent
sys.path.insert(0, str(TOOLS))

import video_kframe_server as app  # noqa: E402
import video_matte as vm  # noqa: E402


# ------------------------------------------------------------------ fixtures

def white_frame(w=320, h=480, body=(200, 60, 60)):
    """合成一张「白底 + 中间一块主体 + 底部一块投影」的图，两边界都留白边。"""
    a = np.full((h, w, 3), 249, np.uint8)
    a[100:380, 110:210] = body
    a[380:400, 90:230] = (140, 100, 80)         # 暖棕投影
    return a


@pytest.fixture(autouse=True)
def sandbox(tmp_path, monkeypatch):
    ai = tmp_path / "ai"
    ai.mkdir(parents=True)
    out = ai / "gen"
    out.mkdir()
    monkeypatch.setattr(app, "AI_DIR", ai)
    monkeypatch.setattr(app, "CACHE_ROOT", ai / "_kframe_cache")
    monkeypatch.setattr(app, "EXPORT_ROOT", ai / "kframes")
    monkeypatch.setattr(app, "DRAFT_PATH", ai / "kframe_draft.json")
    app._FRAME_CACHE.clear()
    app._THUMB_CACHE.clear()
    yield ai


# ------------------------------------------------------------------ 抠图

def test_flood_removes_white_border_keeps_body():
    rgb = white_frame()
    alpha = vm.flood_alpha(rgb)
    assert alpha[0, 0] == 0, "外圈白底必须透明"
    assert alpha[200, 160] == 1, "主体必须保留"


def test_flood_keeps_inner_white_enclosed_by_outline():
    """衣服里的白被描边包着，不该被抠掉（这是泛洪相对阈值法的唯一优势）。"""
    rgb = white_frame()
    rgb[200:240, 130:190] = 250          # 主体内部一块白（模拟衬衫）
    rgb[196:200, 130:190] = 20           # 上下描边
    rgb[240:244, 130:190] = 20
    rgb[200:240, 126:130] = 20
    rgb[200:240, 190:194] = 20
    alpha = vm.flood_alpha(rgb)
    assert alpha[220, 160] == 1, "被描边围住的白必须保住"


def test_flood_restores_foot_shadow():
    rgb = white_frame()
    alpha = vm.flood_alpha(rgb)
    assert alpha[390, 160] == 1, "落地影要补回来"


def test_alpha_for_falls_back_when_model_missing(monkeypatch):
    monkeypatch.setattr(vm, "model_available", lambda which="anime": False)
    rgb = white_frame()
    a = vm.alpha_for(rgb, engine="model")
    assert a[0, 0] == 0, "模型缺失应自动降级为泛洪"


def test_alpha_for_flood_returns_uint8():
    a = vm.alpha_for(white_frame(), engine="flood")
    assert a.dtype == np.uint8 and a.shape == (480, 320)
    assert a.max() == 255, "alpha 必须是 0..255（0/1 会让整张图变透明）"
    assert a.min() == 0


def test_trimmed_bbox_finds_subject():
    a = vm.alpha_for(white_frame(), engine="flood")
    assert a.max() == 255, "alpha 必须是 0..255，不能是 0/1"
    x0, y0, x1, y1 = vm.trimmed_bbox(a)
    assert x0 < 110 and x1 > 210 and y0 <= 100 and y1 >= 380


# ------------------------------------------------------------------ 去白边

def test_bg_color_samples_corners_not_clothes():
    """背景色取四角中位数：中间一大块白衣服不能把它带偏。"""
    rgb = white_frame(w=400, h=600)
    rgb[150:450, 150:250] = 252        # 一大块白（模拟衣服）
    bg = vm.bg_color(rgb)
    assert abs(float(bg.mean()) - 249) < 3, bg


def test_repaint_ring_replaces_outer_ring_keeps_shape():
    rgb = np.full((40, 40, 3), 250, np.uint8)
    mask = np.zeros((40, 40), bool)
    mask[10:30, 10:30] = True          # 中间一块主体
    rgb[10:30, 10:30] = (30, 30, 90)   # 主体是深色
    out = vm._repaint_ring(rgb, mask, 2)
    # 形状（mask）不变，但最外圈颜色被换成内芯的深色了
    assert out[10:30, 10:30].mean() < 60, "外圈应被回填成内芯色"
    assert out[0, 0].mean() > 240, "主体外的像素不该动"


def test_despill_does_not_punch_holes_in_white_clothes():
    """白衣服和纸白同色，去白边不能在上面挖洞。"""
    rgb = white_frame(w=400, h=600)
    rgb[150:450, 150:250] = 250        # 白衣服（无描边，模拟最坏情况）
    alpha = np.ones((600, 400), np.float32)   # 全不透明
    a2, rgb2 = vm.despill(rgb, alpha)
    # 边界收缩只会切掉最外 1px，内部大块必须全部保留
    inner = a2[160:440, 160:240]
    assert float(inner.min()) > 0.5, "衣服内部不应该被挖洞"


def test_edge_extend_kills_white_bleed_on_downscale():
    """透明区的 RGB 必须换成角色色，否则缩小显示时白边会渗出来。"""
    rgb = white_frame(w=400, h=600)
    rgb[150:450, 150:250] = (40, 40, 110)      # 深色主体
    alpha = np.zeros((600, 400), np.float32)
    alpha[150:450, 150:250] = 1.0
    a8 = (alpha * 255).astype(np.uint8)

    raw = rgb.copy()                            # 透明区还是纸白 249
    fixed = vm.edge_extend(raw, a8)
    # 透明区被填成了主体色（深），而不是背景白
    assert fixed[10, 10].mean() < 120, f"透明区仍是亮色：{fixed[10, 10]}"
    assert fixed[300, 200].mean() < 120, "主体本身不该被改"

    # 缩小后：不透明区里不该出现大片亮色
    from PIL import Image as _I
    small = _I.fromarray(np.dstack([fixed, a8]), "RGBA").resize((200, 300), _I.LANCZOS)
    sa = np.array(small)
    op = sa[..., 3] > 0
    lum = sa[..., :3].mean(axis=2)
    ratio = (op & (lum > 200)).sum() / max(1, op.sum())
    assert ratio < 0.1, f"缩小后仍有 {ratio * 100:.1f}% 亮白像素"


def test_despill_lowers_edge_contamination():
    """边缘污染度：最外圈颜色到内芯颜色的距离，去白边后要明显变小。"""
    from scipy import ndimage

    def contamination(rgb, a):
        mask = a > 0.5
        inner = ndimage.binary_erosion(mask, iterations=2)
        ring = mask & ~ndimage.binary_erosion(mask, iterations=1)
        if not ring.any() or not inner.any():
            return 0.0
        idx = ndimage.distance_transform_edt(
            ~inner, return_distances=False, return_indices=True)
        ref = rgb[idx[0], idx[1]].astype(np.float32)
        return float(np.abs(rgb.astype(np.float32)[ring] - ref[ring]).mean())

    rgb = white_frame(w=400, h=600)
    rgb[150:450, 150:250] = (40, 40, 110)
    # 人为把主体最外圈涂成纸白（模拟视频压缩糊进来的白边）
    rgb[148:152, 148:252] = 250
    rgb[448:452, 148:252] = 250
    alpha = np.zeros((600, 400), np.float32)
    alpha[150:450, 150:250] = 1.0

    before = contamination(rgb, alpha)
    a2, rgb2 = vm.despill(rgb, alpha)
    after = contamination(rgb2, a2)
    assert after < before * 0.35, f"白边没修掉：{before:.1f} -> {after:.1f}"


def test_render_rgba_returns_clean_rgba():
    rgb = white_frame()
    im = vm.render_rgba(rgb, engine="flood")
    assert im.mode == "RGBA" and im.size == (320, 480)
    arr = np.array(im)
    assert arr[0, 0, 3] == 0, "背景必须透明"
    assert arr[200, 160, 3] > 0, "主体必须保留"


# ------------------------------------------------------------------ 多引擎

def test_engines_include_rmbg_and_default_is_rmbg():
    assert "rmbg" in vm.ENGINES and "model" in vm.ENGINES and "flood" in vm.ENGINES
    assert vm.DEFAULT_ENGINE == "rmbg"


def test_engine_ready_reports_missing_model(monkeypatch, tmp_path):
    monkeypatch.setattr(vm, "RMBG_PATH", tmp_path / "nope.onnx")
    assert vm.engine_ready("rmbg") is False
    assert vm.engine_ready("flood") is True


def test_alpha_for_falls_back_when_rmbg_missing(monkeypatch):
    """RMBG 文件缺失时要自动退到能用的引擎，不能让页面直接挂掉。"""
    monkeypatch.setattr(vm, "RMBG_PATH", Path("does/not/exist.onnx"))
    monkeypatch.setattr(vm, "MODEL_PATH", Path("does/not/exist2.onnx"))
    a = vm.alpha_for(white_frame(), engine="rmbg")
    assert a.dtype == np.uint8 and a[0, 0] == 0, "应降级到泛洪并正确出图"


# ------------------------------------------------------------------ 手动修补

def test_paint_disc_erases_and_restores():
    alpha = np.full((100, 100), 255, np.float32)
    app._paint_disc(alpha, 50, 50, 10, 0.0)
    assert alpha[50, 50] == 0, "圆心必须被擦掉"
    assert alpha[50, 65] == 255, "半径外不该动"

    app._paint_disc(alpha, 50, 50, 10, 255.0)
    assert alpha[50, 50] == 255, "恢复模式要能涂回来"


def test_paint_disc_clips_at_border():
    alpha = np.full((50, 50), 255, np.float32)
    app._paint_disc(alpha, 0, 0, 8, 0.0)      # 越界不该崩
    assert alpha[0, 0] == 0


def test_render_matting_applies_edits(video):
    """同一帧，带 erase 笔画后不透明像素必须变少。"""
    opts = app.parse_opts({"engine": ["flood"], "preview": ["0"]})
    base = app.render_matting(video, 1, opts, "flood")
    plain = Image.open(io.BytesIO(base)).convert("RGBA")
    n0 = int((np.array(plain)[..., 3] > 127).sum())

    with_edit = dict(opts, edits=[{"frame": 1, "mode": "erase", "brush": 20,
                                   "pts": [[160, 240], [170, 250]]}])
    edited = app.render_matting(video, 1, with_edit, "flood")
    n1 = int((np.array(Image.open(io.BytesIO(edited)).convert("RGBA"))[..., 3] > 127).sum())
    assert n1 < n0, f"erase 没生效：{n0} -> {n1}"


def test_render_matting_edits_only_affect_their_frame(video):
    """第 1 帧的笔画不能影响第 2 帧。"""
    opts = app.parse_opts({"engine": ["flood"], "preview": ["0"]})
    with_edit = dict(opts, edits=[{"frame": 1, "mode": "erase", "brush": 20,
                                   "pts": [[160, 240]]}])
    d2 = app.render_matting(video, 2, with_edit, "flood")
    d2_clean = app.render_matting(video, 2, opts, "flood")
    assert d2 == d2_clean, "别的帧的笔画串到了这一帧"


def test_edits_change_cache_signature(video):
    base = app.parse_opts({"engine": ["flood"]})
    edited = dict(base, edits=[{"frame": 1, "mode": "erase", "brush": 5,
                                "pts": [[10, 10]]}])
    assert app.params_sig(base) != app.params_sig(edited), \
        "加笔画后签名必须变，否则会命中旧缓存"


def test_http_frame_render_endpoint(video, client):
    req = urllib.request.Request(
        client + "/api/frame-render",
        data=json.dumps({"video": app.rel(video), "frame": 1,
                         "opts": {"engine": "flood"},
                         "edits": [{"frame": 1, "mode": "erase", "brush": 20,
                                    "pts": [[160, 240]]}]}).encode(),
        headers={"Content-Type": "application/json"}, method="POST")
    r = urllib.request.urlopen(req, timeout=120)
    assert r.status == 200 and r.headers["Content-Type"] == "image/png"
    im = Image.open(io.BytesIO(r.read())).convert("RGBA")
    assert im.size == (320, 480)


def test_draft_persists_edits(sandbox):
    edits = [{"frame": 1, "mode": "erase", "brush": 12, "pts": [[1, 2], [3, 4]]}]
    app.save_draft({"keep": [1], "edits": edits})
    d = app.load_draft()
    assert d["edits"] == edits, "修补笔画要进草稿，关页面不能丢"


# ------------------------------------------------------------------ 精修台账

def test_refine_index_records_engine(video, monkeypatch):
    monkeypatch.setattr(app, "CACHE_ROOT", video.parent / "_cache")
    monkeypatch.setattr(app, "AI_DIR", video.parent)
    app._record_refine(video, 5, "rmbg")
    app._record_refine(video, 7, "model")
    data = app.load_refine_index(video)
    assert data["5"]["engine"] == "rmbg"
    assert data["7"]["engine"] == "model"


def test_refine_status_requires_file_on_disk(video, monkeypatch):
    """台账记了但磁盘缓存被删，必须报「未精修」——否则页面以为能直接命中。"""
    monkeypatch.setattr(app, "CACHE_ROOT", video.parent / "_cache")
    monkeypatch.setattr(app, "AI_DIR", video.parent)
    app._record_refine(video, 5, "rmbg")
    status = app.refine_status(video)
    # 没跑过 render_matting，磁盘上没有那个文件
    assert status["frames"]["5"]["cached"] is False
    assert status["count"] == 0, "count 只统计真的还在磁盘上的"


def test_model_worker_uses_selected_engine(video, monkeypatch):
    """后台队列必须算「用户选的那个引擎」，不能硬编码成 model。

    早期版本硬编码 model，页面默认请求 rmbg，两边缓存签名对不上 →
    队列算完的图用户永远命中不到，每次打开工作台都要重跑精修。
    """
    monkeypatch.setattr(app, "CACHE_ROOT", video.parent / "_cache")
    monkeypatch.setattr(app, "AI_DIR", video.parent)
    monkeypatch.setattr(app.video_matte, "engine_ready", lambda e: True)
    seen = []

    def fake_render(p, idx, opts, engine):
        seen.append(engine)
        from PIL import Image
        import io as _io
        buf = _io.BytesIO()
        Image.new("RGBA", (32, 48), (0, 0, 0, 255)).save(buf, "PNG")
        return buf.getvalue()

    monkeypatch.setattr(app, "render_matting", fake_render)
    opts = app.parse_opts({"engine": ["rmbg"], "preview": ["0"]})
    app.queue_model_job(video, [1], opts)
    for _ in range(120):
        if not app.model_job_status()["running"]:
            break
        import time as _t
        _t.sleep(0.1)
    assert seen == ["rmbg"], f"队列用错引擎：{seen}"


# ------------------------------------------------------------------ 画笔安全

def test_brush_radius_is_clamped(video):
    """超大/非法笔刷半径不能一次把整张图擦光（人物消失）。"""
    opts = app.parse_opts({"engine": ["flood"], "preview": ["0"]})
    base = app.render_matting(video, 1, opts, "flood")
    n0 = int((np.array(Image.open(io.BytesIO(base)).convert("RGBA"))[..., 3] > 127).sum())

    huge = dict(opts, edits=[{"frame": 1, "mode": "erase", "brush": 9999,
                              "pts": [[160, 240]]}])
    d = app.render_matting(video, 1, huge, "flood")
    n1 = int((np.array(Image.open(io.BytesIO(d)).convert("RGBA"))[..., 3] > 127).sum())
    assert n1 > n0 * 0.5, f"笔刷没夹紧，整张图被擦没了：{n0} -> {n1}"

    weird = dict(opts, edits=[{"frame": 1, "mode": "erase", "brush": "abc",
                               "pts": [[160, 240]]}])
    d2 = app.render_matting(video, 1, weird, "flood")
    n2 = int((np.array(Image.open(io.BytesIO(d2)).convert("RGBA"))[..., 3] > 127).sum())
    assert n2 > n0 * 0.5, f"非法笔刷值没兜住：{n0} -> {n2}"


def test_http_refine_status_endpoint(video, client):
    data = json.loads(urllib.request.urlopen(
        client + "/api/refine-status?" + urllib.parse.urlencode(
            {"path": app.rel(video)}), timeout=30).read())
    assert data["ok"] is True
    assert "frames" in data and "by_engine" in data


def test_refine_status_accepts_engine_param(video, monkeypatch):
    """台账要能按「当前选的引擎」推算缓存文件名，返回的 engine 字段也要对应。"""
    monkeypatch.setattr(app, "CACHE_ROOT", video.parent / "_cache")
    monkeypatch.setattr(app, "AI_DIR", video.parent)
    opts = app.parse_opts({"engine": ["model"]})
    st = app.refine_status(video, opts)
    assert st["engine"] == "model"
    opts2 = app.parse_opts({"engine": ["rmbg"]})
    assert app.refine_status(video, opts2)["engine"] == "rmbg"


def test_model_status_exposes_job_engine(video, monkeypatch):
    """进度里要带上是哪个引擎在跑 —— 否则用户切了引擎看不出差异。"""
    monkeypatch.setattr(app, "CACHE_ROOT", video.parent / "_cache")
    monkeypatch.setattr(app, "AI_DIR", video.parent)
    monkeypatch.setattr(app.video_matte, "engine_ready", lambda e: True)

    def fake_render(p, idx, opts, engine):
        from PIL import Image
        import io as _io
        buf = _io.BytesIO()
        Image.new("RGBA", (16, 24), (0, 0, 0, 255)).save(buf, "PNG")
        return buf.getvalue()

    monkeypatch.setattr(app, "render_matting", fake_render)
    opts = app.parse_opts({"engine": ["rmbg"]})
    app.queue_model_job(video, [1], opts)
    st = app.model_job_status()
    assert st["engine"] in ("rmbg", "model", "flood")
    for _ in range(100):
        if not app.model_job_status()["running"]:
            break
        import time as _t
        _t.sleep(0.05)
    assert app.model_job_status()["engine"] == "rmbg"


# ------------------------------------------------------------------ 视频 / 帧

@pytest.fixture
def video(sandbox):
    """直接写一组合成帧 + info.json，跳过 ffmpeg（测试不依赖外部二进制）。"""
    p = sandbox / "clip.mp4"
    p.write_bytes(b"fake mp4")
    key = app.video_key(p)
    d = app.cache_dir(p)
    (d / "src").mkdir(parents=True, exist_ok=True)
    for i in range(1, 6):
        img = white_frame(body=(200 - i * 10, 60, 60))
        Image.fromarray(img).save(d / "src" / f"f_{i:04d}.png")
    (d / "info.json").write_text(json.dumps({
        "path": app.rel(p), "seconds": 0.2, "fps": 24.0,
        "size": {"w": 320, "h": 480}, "key": key, "frames": 5, "has_audio": False,
    }), encoding="utf-8")
    return p


def test_video_info_reads_cache(video):
    info = app.video_info(video)
    assert info["frames"] == 5 and info["fps"] == 24.0


def test_source_frame_bounds(video):
    assert app.source_frame(video, 1).name == "f_0001.png"
    with pytest.raises(ValueError, match="越界"):
        app.source_frame(video, 99)


def test_matted_frame_is_cached(video):
    opts = app.parse_opts({"preview": ["1"]})
    t1 = app.matted_frame(video, 2, opts)
    t2 = app.matted_frame(video, 2, opts)
    assert t1 == t2
    with Image.open(io.BytesIO(t1)) as im:
        assert im.mode == "RGBA"


def test_preview_opts_do_not_downgrade_main_frame():
    """preview 只影响缩略图，主画面必须按用户选的引擎走。

    早期版本让 preview 偷偷降级成泛洪，结果页面在模型算好的几秒里显示带白边的
    快速版——用户截图看到的正是这个中间态。
    """
    opts = app.parse_opts({"preview": ["1"], "engine": ["model"]})
    assert app.effective_engine(opts) == "model"
    opts2 = app.parse_opts({"engine": ["flood"]})
    assert app.effective_engine(opts2) == "flood"


def test_resolve_video_rejects_outside(sandbox, tmp_path):
    with pytest.raises(ValueError, match="docs/refs/ai"):
        app.resolve_video("C:/Windows/notepad.exe")
    with pytest.raises(ValueError, match="不存在|docs/refs/ai"):
        app.resolve_video("docs/refs/ai/nope.mp4")


# ------------------------------------------------------------------ 草稿

def test_draft_roundtrip(sandbox):
    r = app.save_draft({"video": "docs/refs/ai/a.mp4", "keep": [3, 1, 2],
                        "opts": {"engine": "flood"}, "fps": 12})
    assert r["keep"] == 3
    d = app.load_draft()
    assert d["keep"] == [3, 1, 2] and d["opts"]["engine"] == "flood"


def test_draft_clear(sandbox):
    app.save_draft({"keep": [1]})
    app.clear_draft()
    assert app.load_draft() == {}


def test_draft_caps_keep_length(sandbox):
    with pytest.raises(ValueError, match="最多"):
        app.save_draft({"keep": list(range(1, app.MAX_KEEP + 2))})


# ------------------------------------------------------------------ 导出

def test_export_writes_frames_durations_and_preview(video):
    out = app.export_keep({
        "video": app.rel(video), "keep": [{"frame": 1}, {"frame": 3}, {"frame": 4}],
        "name": "probe", "group": "atk", "fps": 12, "loop": True,
        "opts": {"engine": "flood", "preview": 0},
    })
    folder = ROOT / out["out"]
    assert folder.is_dir()
    files = sorted(p.name for p in (folder / "frames").glob("*.png"))
    assert files == ["atk_000.png", "atk_001.png", "atk_002.png"]
    assert (folder / "preview.png").is_file()
    assert (folder / "meta.json").is_file()

    dur = json.loads((folder / "durations.json").read_text(encoding="utf-8"))
    assert "atk" in dur
    assert dur["atk"]["fps"] == 12 and dur["atk"]["loop"] is True
    assert [f["file"] for f in dur["atk"]["frames"]] == files
    assert dur["atk"]["total_ticks"] == 3


def test_export_rejects_empty_keep(video):
    with pytest.raises(ValueError, match="空"):
        app.export_keep({"video": app.rel(video), "keep": []})


def test_export_skips_bad_frame_numbers(video):
    out = app.export_keep({
        "video": app.rel(video), "keep": [{"frame": 2}, {"frame": 999}],
        "name": "probe2", "opts": {"engine": "flood", "preview": 0},
    })
    assert len(out["frames"]) == 1
    assert out["missing"] == [999]


def test_export_names_are_sanitized(video):
    out = app.export_keep({
        "video": app.rel(video), "keep": [{"frame": 1}],
        "name": "../../evil name", "opts": {"engine": "flood", "preview": 0},
    })
    folder = ROOT / out["out"]
    assert folder.parent == app.EXPORT_ROOT, "导出必须落在 kframes 目录里"
    assert ".." not in folder.name
    assert "/" not in folder.name and "\\" not in folder.name


# ------------------------------------------------------------------ HTTP

@pytest.fixture
def client(sandbox, monkeypatch):
    app.EXPORT_ROOT.mkdir(parents=True, exist_ok=True)
    srv = app.create_server(0, "127.0.0.1")
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_address[1]}"
    srv.shutdown()
    srv.server_close()


def test_http_config_lists_videos(client, sandbox):
    (sandbox / "clip.mp4").write_bytes(b"x")
    d = json.loads(urllib.request.urlopen(client + "/api/config").read())
    assert any(v["name"] == "clip.mp4" for v in d["videos"])
    assert d["default_engine"] in d["engines"]
    assert "model" in d


def test_http_frame_requires_path(client):
    with pytest.raises(urllib.error.HTTPError) as exc:
        urllib.request.urlopen(client + "/api/frame?i=1")
    assert exc.value.code == 400


def test_http_draft_roundtrip(client, sandbox):
    req = urllib.request.Request(
        client + "/api/draft", data=json.dumps({"keep": [2, 4]}).encode(),
        headers={"Content-Type": "application/json"}, method="POST")
    assert json.loads(urllib.request.urlopen(req).read())["keep"] == 2

    d = json.loads(urllib.request.urlopen(client + "/api/draft").read())
    assert d["keep"] == [2, 4]

    urllib.request.urlopen(urllib.request.Request(
        client + "/api/draft/clear", data=b"{}", method="POST")).read()
    assert json.loads(urllib.request.urlopen(client + "/api/draft").read()).get("keep") in (None, [])


def test_http_export_endpoint(video, client):
    req = urllib.request.Request(
        client + "/api/export",
        data=json.dumps({"video": app.rel(video), "keep": [{"frame": 1}, {"frame": 2}],
                         "name": "http_probe", "opts": {"engine": "flood"}}).encode(),
        headers={"Content-Type": "application/json"}, method="POST")
    d = json.loads(urllib.request.urlopen(req, timeout=120).read())
    assert d["ok"] and len(d["frames"]) == 2
    assert (ROOT / d["out"] / "durations.json").is_file()
