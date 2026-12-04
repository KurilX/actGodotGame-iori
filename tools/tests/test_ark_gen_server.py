"""Ark 生图工作台的离线测试：不发任何真实请求，不消耗 plan 额度。

覆盖：参考图归一化与压缩、尺寸校验、请求体构造、fake 生图落盘、台账聚合、
HTTP 路由与错误路径。
"""
import base64
import io
import json
import sys
import threading
import urllib.error
import urllib.request
from pathlib import Path

import pytest
from PIL import Image

TOOLS = Path(__file__).resolve().parent.parent
ROOT = TOOLS.parent
sys.path.insert(0, str(TOOLS))
sys.path.insert(0, str(ROOT / "artqa"))

import ark_gen_server as app  # noqa: E402


# ------------------------------------------------------------------ fixtures

@pytest.fixture(autouse=True)
def sandbox(tmp_path, monkeypatch):
    out = tmp_path / "gen"
    out.mkdir(parents=True)
    # create_server 会按模式选 OUT_LIVE / OUT_FAKE，两个都指到临时目录
    monkeypatch.setattr(app, "OUT", out)
    monkeypatch.setattr(app, "OUT_LIVE", out)
    monkeypatch.setattr(app, "OUT_FAKE", out)
    monkeypatch.setattr(app, "LEDGER", out / "ledger.json")
    monkeypatch.setattr(app, "SETTINGS", out / "settings.json")
    monkeypatch.setattr(app, "ALLOWED_ROOTS", [out, ROOT / "docs" / "refs" / "ai", ROOT / "art/characters/ori/frames"])
    yield tmp_path


@pytest.fixture
def client_factory():
    servers = []

    def start(fake=True):
        srv = app.create_server(0, "127.0.0.1", fake)
        thread = threading.Thread(target=srv.serve_forever, daemon=True)
        thread.start()
        servers.append(srv)
        return f"http://127.0.0.1:{srv.server_address[1]}"

    yield start
    for srv in servers:
        srv.shutdown()
        srv.server_close()


def png_bytes(w=40, h=30, color=(200, 60, 90)):
    buf = io.BytesIO()
    Image.new("RGB", (w, h), color).save(buf, format="PNG")
    return buf.getvalue()


def data_uri(raw, mime="image/png"):
    return f"data:{mime};base64," + base64.b64encode(raw).decode()


# ------------------------------------------------------------------ 参考图

def test_reference_image_is_sent_byte_identical():
    """参考图必须原图直传：字节一致、格式不变、不缩放。"""
    buf = io.BytesIO()
    Image.new("RGBA", (2400, 1200), (12, 200, 90, 128)).save(buf, format="PNG")
    raw = buf.getvalue()

    uri, meta = app.image_to_data_uri(raw)
    head, b64 = uri.split(",", 1)

    assert head == "data:image/png;base64"        # 不转 JPEG
    assert base64.b64decode(b64) == raw            # 字节完全一致
    assert (meta["width"], meta["height"]) == (2400, 1200)   # 不缩到 1024
    assert meta["bytes"] == len(raw)


def test_reference_image_keeps_alpha_channel():
    buf = io.BytesIO()
    Image.new("RGBA", (300, 300), (0, 0, 0, 0)).save(buf, format="PNG")
    raw = buf.getvalue()
    uri, _meta = app.image_to_data_uri(raw)
    decoded = Image.open(io.BytesIO(base64.b64decode(uri.split(",", 1)[1])))
    assert decoded.mode == "RGBA"
    assert decoded.getpixel((10, 10))[3] == 0


def test_sniff_image_rejects_non_image_bytes():
    with pytest.raises(ValueError, match="不是受支持的图片格式"):
        app.inspect_image(b"not an image at all", "x.png")


def test_inspect_image_rejects_tiny_and_oversized():
    tiny = io.BytesIO()
    Image.new("RGB", (10, 10), (0, 0, 0)).save(tiny, format="PNG")
    with pytest.raises(ValueError, match="太小"):
        app.inspect_image(tiny.getvalue(), "tiny.png")

    huge = io.BytesIO()
    Image.new("RGB", (8000, 5000), (0, 0, 0)).save(huge, format="PNG")
    with pytest.raises(ValueError, match="总像素"):
        app.inspect_image(huge.getvalue(), "huge.png")


def test_inspect_image_rejects_extreme_aspect():
    buf = io.BytesIO()
    Image.new("RGB", (2000, 100), (0, 0, 0)).save(buf, format="PNG")
    with pytest.raises(ValueError, match="宽高比"):
        app.inspect_image(buf.getvalue(), "wide.png")


def test_normalize_ref_rejects_non_image_data_uri():
    with pytest.raises(ValueError, match="不是图片"):
        app.normalize_ref({"dataUri": "data:text/plain;base64,aGk=", "name": "x.txt"})


def test_normalize_ref_rejects_outside_path():
    with pytest.raises(ValueError, match="白名单"):
        app.normalize_ref({"path": "C:/Windows/win.ini"})


def test_normalize_ref_accepts_whitelisted_path():
    target = app.OUT / "ref.png"
    raw = png_bytes(120, 90)
    target.write_bytes(raw)
    uri, meta = app.normalize_ref({"path": str(target)})
    assert uri.startswith("data:image/png;base64,")
    assert base64.b64decode(uri.split(",", 1)[1]) == raw
    assert meta["source"] == "path" and meta["name"] == "ref.png"


def test_normalize_ref_upload_keeps_original_bytes():
    raw = png_bytes(640, 480)
    uri, meta = app.normalize_ref({"dataUri": data_uri(raw), "name": "paste.png"})
    assert base64.b64decode(uri.split(",", 1)[1]) == raw
    assert meta["source"] == "upload" and meta["bytes"] == len(raw)


# ------------------------------------------------------------------ 参数

@pytest.mark.parametrize("size", ["1K", "1.5K", "2K", "2048x2048", "1536×1024"])
def test_normalize_size_accepts(size):
    assert app.normalize_size(size)


@pytest.mark.parametrize("size", ["4K", "256x256", "1024*1024", ""])
def test_normalize_size_rejects(size):
    with pytest.raises(ValueError):
        app.normalize_size(size)


def test_normalize_size_rejects_extreme_aspect():
    with pytest.raises(ValueError, match="宽高比"):
        app.normalize_size("4000x240")


def test_build_request_requires_prompt():
    with pytest.raises(ValueError, match="提示词"):
        app.build_request({"model": "m", "size": "2K", "prompt": "  "})


def test_build_request_requires_model():
    with pytest.raises(ValueError, match="模型"):
        app.build_request({"model": "", "size": "2K", "prompt": "cat"})


def test_build_request_caps_reference_images():
    refs = [{"dataUri": data_uri(png_bytes()), "name": f"{i}.png"} for i in range(11)]
    with pytest.raises(ValueError, match="最多 10 张"):
        app.build_request({"model": "m", "size": "2K", "prompt": "cat", "refs": refs})


def test_build_request_text_to_image_has_no_image_field():
    body, meta = app.build_request({"model": "m", "size": "2K", "prompt": "cat"})
    assert "image" not in body
    assert body["response_format"] == "url" and body["stream"] is False
    assert body["watermark"] is False
    assert meta["refs"] == []


def test_build_request_with_refs_matches_project_payload_shape():
    raw = png_bytes(640, 480)
    body, meta = app.build_request({
        "model": "doubao-seedream-5-5-flash", "size": "2K", "prompt": "按参考图改",
        "watermark": True, "seed": "20261127", "refs": [{"dataUri": data_uri(raw), "name": "a.png"}],
    })
    assert body["image"][0].startswith("data:image/png;base64,")
    assert base64.b64decode(body["image"][0].split(",", 1)[1]) == raw
    assert body["seed"] == 20261127
    assert body["watermark"] is True
    assert len(meta["refs"]) == 1
    assert meta["refs"][0]["mime"] == "image/png"


def test_build_request_rejects_when_total_ref_bytes_too_large():
    big = png_bytes(1000, 1000) * 1  # 小图，先确认合计上限会生效
    refs = [{"dataUri": data_uri(big), "name": f"{i}.png"} for i in range(2)]
    body, meta = app.build_request({"model": "m", "size": "2K", "prompt": "cat", "refs": refs})
    assert len(body["image"]) == 2

    original = app.MAX_REF_TOTAL_BYTES
    app.MAX_REF_TOTAL_BYTES = len(big) * 2 - 1
    try:
        with pytest.raises(ValueError, match="合计"):
            app.build_request({"model": "m", "size": "2K", "prompt": "cat", "refs": refs})
    finally:
        app.MAX_REF_TOTAL_BYTES = original


# ------------------------------------------------------------------ 批次

def test_build_request_accepts_batch_and_variant():
    body, meta = app.build_request({
        "model": "m", "size": "2K", "prompt": "cat",
        "batch": "b-20261203-140102-a1b2", "variant": 3,
    })
    assert "image" not in body                      # 批次只是台账字段，不进请求体
    assert meta["batch"] == "b-20261203-140102-a1b2"
    assert meta["variant"] == 3


def test_build_request_without_batch_stays_single():
    _body, meta = app.build_request({"model": "m", "size": "2K", "prompt": "cat"})
    assert meta["batch"] is None and meta["variant"] is None


@pytest.mark.parametrize("batch,variant,match", [
    ("含中文的批次", 1, "批次号"),
    ("b_ok", 0, "序号"),
    ("b_ok", 99, "序号"),
    ("b_ok", "abc", "序号"),
])
def test_build_request_rejects_bad_batch(batch, variant, match):
    with pytest.raises(ValueError, match=match):
        app.build_request({"model": "m", "size": "2K", "prompt": "cat",
                           "batch": batch, "variant": variant})


def test_generate_records_batch_on_entry_and_meta():
    entry = app.generate({"model": "m", "size": "2K", "prompt": "cat",
                          "batch": "b-1", "variant": 2}, fake=True)
    assert entry["batch"] == "b-1" and entry["variant"] == 2
    stored = json.loads((app.OUT / entry["id"] / "meta.json").read_text(encoding="utf-8"))
    assert stored["batch"] == "b-1"


def test_batch_view_lists_versions_in_order_including_failures(monkeypatch):
    good = [app.generate({"model": "m", "size": "2K", "prompt": "cat",
                          "batch": "b-x", "variant": i}, fake=True) for i in (1, 3)]

    def boom(body, timeout=240):
        raise RuntimeError("HTTP 500: nope")

    monkeypatch.setattr(app, "call_plan", boom)
    bad = app.generate({"model": "m", "size": "2K", "prompt": "cat",
                        "batch": "b-x", "variant": 2}, fake=False)
    assert bad["ok"] is False

    view = app.batch_view("b-x")
    assert view["batch"] == "b-x"
    assert [e["variant"] for e in view["entries"]] == [1, 2, 3]
    assert view["ok_count"] == 2
    assert view["entries"][1]["error"]
    assert view["entries"][0]["thumb_url"].startswith("/api/asset?path=")
    assert view["prompt"] == "cat"


def test_batch_view_unknown_or_bad_id():
    with pytest.raises(ValueError, match="找不到"):
        app.batch_view("b-nope")
    with pytest.raises(ValueError, match="格式"):
        app.batch_view("中文批次")


# ------------------------------------------------------------------ 台账分组
# 一把尺子：calls = 点了几次生成（批次算 1），api_requests = 真实计费请求数

def make_entry(sandbox, entry_id, ts="2026-12-03T10:00:00+08:00", ok=True,
               batch=None, variant=None, tokens=100):
    entry = {
        "id": entry_id, "ts": ts, "ok": ok, "model": "m", "size": "2K",
        "watermark": False, "seed": None, "prompt": "p", "note": "",
        "refs": [], "batch": batch, "variant": variant,
        "usage": {"input_images": 1, "generated_images": 1 if ok else 0,
                  "output_tokens": tokens, "total_tokens": tokens},
        "elapsed_ms": 1000, "fake": True, "image": None, "error": None if ok else "boom",
    }
    return entry


def test_group_entries_merges_batch_into_one_group():
    entries = [
        make_entry(None, "a1", batch="b-1", variant=1),
        make_entry(None, "a2", batch="b-1", variant=2),
        make_entry(None, "s1"),
    ]
    app.write_json(app.LEDGER, {"entries": entries})

    groups = app.group_entries(entries)
    assert len(groups) == 2, [g["key"] for g in groups]
    b = next(g for g in groups if g["batch"] == "b-1")
    assert b["variant_count"] == 2 and b["ok_count"] == 2
    assert [e["id"] for e in b["entries"]] == ["a1", "a2"]   # 按 variant 排好
    assert b["tokens"] == 200                                # 组内汇总
    assert sum(1 for g in groups if g["batch"] is None) == 1


def test_group_entries_orders_by_variant_not_arrival():
    """并发返回顺序不固定，分组后必须按 variant 排。"""
    entries = [
        make_entry(None, "v2", batch="b-2", variant=2),
        make_entry(None, "v1", batch="b-2", variant=1),
        make_entry(None, "v3", batch="b-2", variant=3),
    ]
    app.write_json(app.LEDGER, {"entries": entries})
    g = app.group_entries(entries)[0]
    assert [e["variant"] for e in g["entries"]] == [1, 2, 3]


def test_group_entries_keeps_failed_slot_in_group(monkeypatch):
    ok1 = make_entry(None, "f1", batch="b-3", variant=1)
    ok3 = make_entry(None, "f3", batch="b-3", variant=3)
    bad = make_entry(None, "f2", batch="b-3", variant=2, ok=False)
    app.write_json(app.LEDGER, {"entries": [ok1, bad, ok3]})

    g = app.group_entries([ok1, bad, ok3])[0]
    assert g["variant_count"] == 3 and g["ok_count"] == 2 and g["fail_count"] == 1
    assert [e["id"] for e in g["entries"]] == ["f1", "f2", "f3"]


def test_aggregate_counts_batch_as_one_generation():
    """这就是用户报的那个 bug：2 张图不该算成 2 次调用。"""
    entries = [
        make_entry(None, "g1", batch="b-9", variant=1),
        make_entry(None, "g2", batch="b-9", variant=2),
        make_entry(None, "s1"),
    ]
    app.write_json(app.LEDGER, {"entries": entries})
    agg = app.aggregate(entries, "month", "")
    assert agg["calls"] == 2, "一次批量 + 一次单张 = 2 次生成"
    assert agg["api_requests"] == 3, "真实请求仍是 3 次"
    assert agg["images"] == 3


def test_aggregate_single_generations_unchanged():
    entries = [make_entry(None, f"s{i}") for i in range(3)]
    app.write_json(app.LEDGER, {"entries": entries})
    agg = app.aggregate(entries, "month", "")
    assert agg["calls"] == 3 and agg["api_requests"] == 3 and agg["images"] == 3


def test_ledger_view_exposes_groups_and_counts():
    entries = [
        make_entry(None, "g1", batch="b-9", variant=1),
        make_entry(None, "g2", batch="b-9", variant=2),
        make_entry(None, "s1"),
    ]
    app.write_json(app.LEDGER, {"entries": entries})
    view = app.ledger_view()
    assert view["total"] == 3 and view["total_groups"] == 2
    assert len(view["groups"]) == 2
    assert len(view["entries"]) == 3, "原始条目仍要全给，记录详情/CSV 依赖它"


def test_ledger_view_groups_survive_limit():
    """limit 只截列表，分组必须用全量算，否则一批会被拆成两半。"""
    entries = [make_entry(None, f"x{i}", batch="b-limit", variant=i) for i in range(1, 6)]
    app.write_json(app.LEDGER, {"entries": entries})
    view = app.ledger_view(limit=2)
    assert len(view["entries"]) == 2
    b = next(g for g in view["groups"] if g["batch"] == "b-limit")
    assert b["variant_count"] == 5, "分组不能被 limit 截断"


def test_ledger_csv_has_generation_columns():
    entries = [
        make_entry(None, "c1", batch="b-c", variant=1),
        make_entry(None, "c2", batch="b-c", variant=2),
    ]
    app.write_json(app.LEDGER, {"entries": entries})
    lines = app.ledger_csv().lstrip("\ufeff").splitlines()
    header = lines[0]
    assert "生成" in header and "批次张数" in header
    assert len(lines) == 3
    # 同批两行共享同一个「生成」键，批次张数都是 2（CSV 单元格带引号）
    rows = [[c.strip('"') for c in ln.split(",")] for ln in lines[1:]]
    assert rows[0][10] == rows[1][10] == "b-c"
    assert rows[0][11] == rows[1][11] == "2"


def test_ledger_csv_carries_batch_columns():
    app.generate({"model": "m", "size": "2K", "prompt": "cat",
                  "batch": "b-csv", "variant": 2}, fake=True)
    csv = app.ledger_csv().lstrip("\ufeff").splitlines()
    assert "批次" in csv[0] and "入库" in csv[0]
    assert "b-csv" in csv[1]


# ------------------------------------------------------------------ 生图（fake）

def test_generate_fake_writes_image_and_ledger():
    entry = app.generate({"model": "m", "size": "2K", "prompt": "一只猫",
                          "refs": [{"dataUri": data_uri(png_bytes()), "name": "a.png"}]}, fake=True)

    assert entry["ok"] is True, entry["error"]
    assert entry["usage"] == {"input_images": 1, "generated_images": 1,
                              "output_tokens": 16384, "total_tokens": 16384}
    raw = ROOT / entry["image"]["path"]
    assert raw.exists() and raw.stat().st_size > 0
    assert (app.OUT / entry["id"] / "meta.json").exists()

    ledger = json.loads(app.LEDGER.read_text(encoding="utf-8"))
    assert ledger["entries"][0]["id"] == entry["id"]
    # 台账里的 data URI 不被写成明文素材
    assert "base64" not in json.dumps(ledger)


def test_generate_records_failure_without_image(tmp_path, monkeypatch):
    def boom(body, timeout=240):
        raise RuntimeError("HTTP 400: bad request")

    monkeypatch.setattr(app, "call_plan", boom)
    entry = app.generate({"model": "m", "size": "2K", "prompt": "cat"}, fake=False)

    assert entry["ok"] is False
    assert "HTTP 400" in entry["error"]
    assert entry["image"] is None
    ledger = json.loads(app.LEDGER.read_text(encoding="utf-8"))
    assert ledger["entries"][0]["ok"] is False


def test_generate_ledger_accumulates():
    for _ in range(3):
        app.generate({"model": "m", "size": "2K", "prompt": "cat"}, fake=True)
    view = app.ledger_view()
    assert view["total"] == 3
    assert view["summary"]["month"]["images"] == 3
    assert view["summary"]["month"]["calls"] == 3


# ------------------------------------------------------------------ 聚合 / 设置

def test_summary_separates_today_month_and_all(monkeypatch):
    entries = [
        {"ok": True, "ts": "2026-12-01T10:00:00+08:00", "usage": {"total_tokens": 5, "generated_images": 1}},
        {"ok": True, "ts": "2026-11-20T10:00:00+08:00", "usage": {"total_tokens": 7, "generated_images": 1}},
        {"ok": False, "ts": "2026-12-01T11:00:00+08:00"},
    ]
    monkeypatch.setattr(app, "read_json", lambda path, default: (
        {"entries": entries} if path == app.LEDGER else default))

    class FixedDate(app.datetime):
        @classmethod
        def now(cls, tz=None):
            return cls(2026, 12, 1, 12, 0, 0)

    monkeypatch.setattr(app, "datetime", FixedDate)
    view = app.ledger_view()
    assert view["summary"]["today"] == {"calls": 1, "api_requests": 1, "images": 1,
                                        "input_images": 0, "tokens": 5, "failures": 1}
    assert view["summary"]["month"]["calls"] == 1
    assert view["summary"]["all"] == {"calls": 2, "api_requests": 2, "images": 2,
                                      "input_images": 0, "tokens": 12, "failures": 1}


def test_settings_roundtrip_applies_baseline():
    app.write_json(app.SETTINGS, {"images_quota": 100, "baseline": {
        "month": app.datetime.now().strftime("%Y-%m"), "images": 10, "tokens": 0}})
    settings = app.ledger_view()["settings"]
    assert settings["images_quota"] == 100
    assert settings["baseline_images"] == 10


def test_settings_baseline_from_other_month_is_ignored():
    app.write_json(app.SETTINGS, {"baseline": {"month": "1999-01", "images": 99}})
    assert app.ledger_view()["settings"]["baseline_images"] == 0


def test_ledger_csv_has_bom_and_header():
    app.generate({"model": "m", "size": "2K", "prompt": "cat, dog\nsecond"}, fake=True)
    csv = app.ledger_csv()
    assert csv.startswith("\ufeff")
    assert csv.lstrip("\ufeff").splitlines()[0].startswith("时间,结果,模型")
    assert "cat， dog" in csv


# ------------------------------------------------------------------ HTTP

def test_http_health_and_config(client_factory):
    base = client_factory()
    health = json.loads(urllib.request.urlopen(base + "/api/health").read())
    assert health["ok"] is True and health["fake"] is True
    cfg = json.loads(urllib.request.urlopen(base + "/api/config").read())
    assert cfg["max_refs"] == 10
    assert cfg["sizes"] == ["1K", "1.5K", "2K"]
    ids = [m["id"] for m in cfg["models"]]
    assert any(i.startswith("doubao-seedream") for i in ids)
    # 项目实际在用的 5.5 排第一，默认选中的就是它
    assert ids[0] == "doubao-seedream-5-5-flash"
    assert cfg["defaults"]["model"] == ids[0]
    assert cfg["defaults"]["size"] == "2K"


def test_http_page_served(client_factory):
    base = client_factory()
    html = urllib.request.urlopen(base + "/").read().decode("utf-8")
    assert "Ark 生图" in html
    # 大输入区：点一下就能粘贴，而不是一张张选
    assert 'id="pastePad"' in html
    assert "Ctrl+V" in html
    assert "不缩放不重编码" in html


def test_http_upload_keeps_original_bytes(client_factory):
    base = client_factory()
    raw = png_bytes(800, 600)
    req = urllib.request.Request(
        base + "/api/upload", data=raw, method="POST",
        headers={"Content-Type": "application/octet-stream",
                 "X-Filename": urllib.parse.quote("粘贴图.png")})
    with urllib.request.urlopen(req) as resp:
        data = json.loads(resp.read())

    assert data["ok"], data
    assert data["meta"]["bytes"] == len(raw)
    assert (data["meta"]["width"], data["meta"]["height"]) == (800, 600)
    assert data["meta"]["mime"] == "image/png"
    stored = ROOT / data["ref"]["path"]
    assert stored.read_bytes() == raw          # 落盘字节与上传一致


def test_http_upload_rejects_non_image(client_factory):
    base = client_factory()
    req = urllib.request.Request(
        base + "/api/upload", data=b"definitely not a png", method="POST",
        headers={"Content-Type": "application/octet-stream", "X-Filename": "x.png"})
    with pytest.raises(urllib.error.HTTPError) as exc:
        urllib.request.urlopen(req)
    assert exc.value.code == 400


def test_upload_then_generate_uses_stored_original(client_factory, monkeypatch):
    """端到端：上传原图 → 以路径引用生成，请求体里的字节必须与上传一致。"""
    seen = {}

    def fake_call(body, timeout=240):
        seen["image"] = body.get("image")
        raise RuntimeError("stop-before-network")

    base = client_factory(fake=False)   # 走真实分支，但 call_plan 已被替换，不会联网
    raw = png_bytes(700, 500)
    up = urllib.request.Request(
        base + "/api/upload", data=raw, method="POST",
        headers={"Content-Type": "application/octet-stream", "X-Filename": "a.png"})
    info = json.loads(urllib.request.urlopen(up).read())

    monkeypatch.setattr(app, "call_plan", fake_call)
    status, data = post(base + "/api/generate", {
        "model": "m", "size": "2K", "prompt": "cat",
        "refs": [{"path": info["ref"]["path"]}],
    })
    # 用的是假 call_plan，接口本身会失败，但请求体已经构造出来
    assert status == 200 and data["ok"] is False
    assert "stop-before-network" in data["error"]
    assert base64.b64decode(seen["image"][0].split(",", 1)[1]) == raw


def post(url, payload):
    req = urllib.request.Request(url, data=json.dumps(payload).encode(), method="POST",
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req) as resp:
            return resp.status, json.loads(resp.read())
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read())


def test_http_preview_returns_body_without_calling_api(client_factory, monkeypatch):
    def boom(*a, **k):
        raise AssertionError("preview 不应调用生图接口")

    monkeypatch.setattr(app, "call_plan", boom)
    base = client_factory()
    status, data = post(base + "/api/preview", {
        "model": "m", "size": "2K", "prompt": "cat",
        "refs": [{"dataUri": data_uri(png_bytes()), "name": "a.png"}],
    })
    assert status == 200 and data["ok"]
    assert data["request"]["image"][0].startswith("<data-uri")
    assert data["meta"]["prompt"] == "cat"


def test_http_preview_rejects_bad_size(client_factory):
    base = client_factory()
    status, data = post(base + "/api/preview", {"model": "m", "size": "4K", "prompt": "cat"})
    assert status == 400 and "尺寸" in data["error"]


def test_http_generate_live_then_asset_and_ledger(client_factory):
    base = client_factory(fake=True)
    status, data = post(base + "/api/generate", {"model": "m", "size": "2K", "prompt": "猫"})
    assert status == 200 and data["ok"], data
    assert data["entry"]["usage"]["generated_images"] == 1

    image = urllib.request.urlopen(base + data["image_url"]).read()
    assert image[:2] == b"\xff\xd8"  # JPEG

    ledger = json.loads(urllib.request.urlopen(base + "/api/ledger").read())
    assert ledger["total"] == 1
    assert ledger["summary"]["today"]["images"] == 1


def test_http_asset_blocks_path_traversal(client_factory):
    base = client_factory()
    with pytest.raises(urllib.error.HTTPError) as exc:
        urllib.request.urlopen(base + "/api/asset?path=" + urllib.parse.quote("C:/Windows/win.ini"))
    assert exc.value.code == 404


def test_http_settings_updates_quota(client_factory):
    base = client_factory()
    status, data = post(base + "/api/settings", {"images_quota": 500, "baseline_images": 3})
    assert status == 200 and data["ok"]
    ledger = json.loads(urllib.request.urlopen(base + "/api/ledger").read())
    assert ledger["settings"]["images_quota"] == 500
    assert ledger["settings"]["baseline_images"] == 3


def test_http_refs_lists_project_assets(client_factory):
    base = client_factory()
    data = json.loads(urllib.request.urlopen(base + "/api/refs").read())
    assert any(r["name"] == "参考风格.png" for r in data["refs"])


def test_fake_mode_uses_separate_output_dir(tmp_path, monkeypatch):
    live, fake = tmp_path / "live", tmp_path / "fake"
    monkeypatch.setattr(app, "OUT_LIVE", live)
    monkeypatch.setattr(app, "OUT_FAKE", fake)
    try:
        srv = app.create_server(0, "127.0.0.1", True)
        assert app.OUT == fake and app.LEDGER == fake / "ledger.json"
        srv.server_close()
        srv = app.create_server(0, "127.0.0.1", False)
        assert app.OUT == live and app.LEDGER == live / "ledger.json"
        srv.server_close()
    finally:
        app.FAKE = False
        app.OUT = app.OUT_LIVE
        app.LEDGER = app.OUT_LIVE / "ledger.json"
        app.SETTINGS = app.OUT_LIVE / "settings.json"
