"""素材复用与历史提示词的测试：不联网、不消耗额度。"""
import io
import json
import sys
import urllib.error
import urllib.request
from pathlib import Path

import pytest
from PIL import Image

TOOLS = Path(__file__).resolve().parent.parent
ROOT = TOOLS.parent
sys.path.insert(0, str(TOOLS))

import ark_gen_server as app  # noqa: E402


@pytest.fixture(autouse=True)
def sandbox(tmp_path, monkeypatch):
    out = tmp_path / "gen"
    out.mkdir(parents=True)
    monkeypatch.setattr(app, "OUT", out)
    monkeypatch.setattr(app, "OUT_LIVE", out)
    monkeypatch.setattr(app, "OUT_FAKE", out)
    monkeypatch.setattr(app, "LEDGER", out / "ledger.json")
    monkeypatch.setattr(app, "SETTINGS", out / "settings.json")
    monkeypatch.setattr(app, "UPLOADS", out / "_uploads")
    monkeypatch.setattr(app, "ALLOWED_ROOTS",
                        [out, ROOT / "docs/refs/ai", ROOT / "art/characters/ori/frames"])
    yield out


@pytest.fixture
def client(sandbox):
    srv = app.create_server(0, "127.0.0.1", True)
    import threading
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_address[1]}"
    srv.shutdown()
    srv.server_close()


def png(w=64, h=64, color=(120, 60, 200)):
    buf = io.BytesIO()
    Image.new("RGB", (w, h), color).save(buf, format="PNG")
    return buf.getvalue()


def make_entry(sandbox, entry_id="20261201-120000-abcdef", prompt="像素风立绘", ok=True):
    folder = sandbox / entry_id
    folder.mkdir(parents=True)
    (folder / "raw.png").write_bytes(png(200, 200))
    (folder / "thumb.jpg").write_bytes(png(60, 60))
    entry = {
        "id": entry_id, "ts": "2026-12-01T12:00:00+08:00", "ok": ok,
        "model": "doubao-seedream-5-5-flash", "size": "2K", "watermark": False,
        "seed": None, "prompt": prompt, "note": "测试",
        "refs": [{"name": "a.png", "bytes": 100, "path": "docs/refs/ai/参考风格.png"}],
        "usage": {"input_images": 1, "generated_images": 1,
                  "output_tokens": 100, "total_tokens": 100},
        "elapsed_ms": 1200, "fake": True,
        "image": {"path": f"docs/refs/ai/gen/{entry_id}/raw.png",
                  "thumb": f"docs/refs/ai/gen/{entry_id}/thumb.jpg",
                  "remote_url": None, "size": "2048x2048", "output_format": "png"},
        "error": None,
    }
    app.write_json(app.LEDGER, {"entries": [entry]})
    (folder / "meta.json").write_text(json.dumps(entry, ensure_ascii=False), encoding="utf-8")
    return entry


# ---------------------------------------------------------------- 历史提示词

def test_prompt_history_dedupes_keeps_newest_first(sandbox):
    entries = [
        {"id": "a", "ts": "2026-11-01T10:00:00+08:00", "ok": True, "prompt": "老提示词",
         "model": "m1", "size": "2K", "refs": []},
        {"id": "b", "ts": "2026-12-01T10:00:00+08:00", "ok": True, "prompt": "新提示词",
         "model": "m2", "size": "1K", "refs": [{}]},
        {"id": "c", "ts": "2026-12-01T11:00:00+08:00", "ok": True, "prompt": "老提示词",
         "model": "m3", "size": "2K", "refs": []},
        {"id": "d", "ts": "2026-12-01T12:00:00+08:00", "ok": False, "prompt": "失败的提示词",
         "model": "m4", "size": "2K", "refs": []},
    ]
    app.write_json(app.LEDGER, {"entries": entries})
    hist = app.prompt_history(entries)

    assert [h["prompt"] for h in hist] == ["老提示词", "新提示词"]   # 旧的重复项被折叠
    assert hist[0]["id"] == "c"                                    # 取最近一次
    assert hist[0]["refs"] == 0
    # 失败记录不进历史，避免把打不开的提示词推给用户
    assert "失败的提示词" not in [h["prompt"] for h in hist]


def test_prompt_history_caps_length(sandbox):
    entries = [{"id": str(i), "ts": "2026-12-01T10:00:00+08:00", "ok": True,
                "prompt": f"p{i}", "model": "m", "size": "2K", "refs": []}
               for i in range(60)]
    assert len(app.prompt_history(entries, limit=5)) == 5


def test_ledger_view_exposes_prompt_history_and_promoted(sandbox):
    make_entry(sandbox)
    view = app.ledger_view()
    assert view["prompts"][0]["prompt"] == "像素风立绘"
    assert view["entries"][0]["promoted"] is None


# ---------------------------------------------------------------- 生成产物

def test_generation_outputs_scan_disk_without_ledger(sandbox):
    make_entry(sandbox)
    app.LEDGER.unlink()          # 台账丢了也要能从磁盘捞回来

    outs = app.generation_outputs()
    assert len(outs) == 1
    assert outs[0]["id"] == "20261201-120000-abcdef"
    assert outs[0]["prompt"] == "像素风立绘"
    assert outs[0]["kb"] > 0


def test_generation_outputs_skip_folder_without_raw(sandbox):
    empty = sandbox / "20261201-130000-empty"
    empty.mkdir()
    (empty / "meta.json").write_text("{}", encoding="utf-8")
    assert app.generation_outputs() == []


def test_all_reusable_assets_includes_generated(sandbox):
    make_entry(sandbox)
    groups = {a["group"] for a in app.all_reusable_assets()}
    assert "生成结果" in groups


# ---------------------------------------------------------------- 入库

def test_promote_marks_entry_and_lists_it(sandbox):
    entry = make_entry(sandbox)
    info = app.promote_output(entry["id"])

    assert info["path"].endswith("raw.png")
    assert info["prompt"] == "像素风立绘"

    stored = json.loads(app.LEDGER.read_text(encoding="utf-8"))
    assert stored["entries"][0]["promoted"]["path"] == info["path"]

    collected = app.promoted_assets()
    assert len(collected) == 1
    assert collected[0]["group"] == "已收藏"
    assert collected[0]["id"] == entry["id"]


def test_promoted_asset_not_duplicated_in_generated(sandbox):
    entry = make_entry(sandbox)
    app.promote_output(entry["id"])
    assets = app.all_reusable_assets()
    paths = [a["path"] for a in assets if a["group"] in ("已收藏", "生成结果")]
    assert len(paths) == len(set(paths)) == 1


def test_promote_rejects_unknown_id(sandbox):
    make_entry(sandbox)
    with pytest.raises(ValueError, match="找不到"):
        app.promote_output("20260101-000000-nope")


def test_promote_rejects_entry_without_file(sandbox):
    entry = make_entry(sandbox)
    (sandbox / entry["id"] / "raw.png").unlink()
    with pytest.raises(ValueError, match="没有原图"):
        app.promote_output(entry["id"])


def test_promote_undo_clears_flag_but_keeps_file(sandbox):
    entry = make_entry(sandbox)
    app.promote_output(entry["id"])
    assert app.promoted_assets()

    assert app.promote_output(entry["id"], undo=True) is None

    stored = json.loads(app.LEDGER.read_text(encoding="utf-8"))["entries"][0]
    assert "promoted" not in stored
    assert (sandbox / entry["id"] / "raw.png").exists()
    # 取消收藏后回到「生成结果」，图还在素材库里能捞到
    groups = {a["group"] for a in app.all_reusable_assets()}
    assert "已收藏" not in groups and "生成结果" in groups


def test_promote_undo_rejects_when_not_promoted(sandbox):
    entry = make_entry(sandbox)
    with pytest.raises(ValueError, match="还没有加入"):
        app.promote_output(entry["id"], undo=True)


# ---------------------------------------------------------------- HTTP 端到端

def post(url, payload):
    req = urllib.request.Request(url, data=json.dumps(payload).encode(), method="POST",
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req) as resp:
            return resp.status, json.loads(resp.read())
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read())


def test_http_promote_then_visible_in_refs(client, sandbox):
    entry = make_entry(sandbox)

    status, data = post(client + "/api/promote", {"id": entry["id"]})
    assert status == 200 and data["ok"], data

    refs = json.loads(urllib.request.urlopen(client + "/api/refs").read())["refs"]
    collected = [r for r in refs if r["group"] == "已收藏"]
    assert len(collected) == 1
    assert collected[0]["path"].endswith("raw.png")

    # 素材必须真的能取到（否则素材库里是个死链接）
    blob = urllib.request.urlopen(
        client + "/api/asset?path=" + urllib.parse.quote(collected[0]["path"])).read()
    assert blob[:8] == b"\x89PNG\r\n\x1a\n"


def test_http_promote_unknown_returns_400(client, sandbox):
    make_entry(sandbox)
    status, data = post(client + "/api/promote", {"id": "nope"})
    assert status == 400 and "找不到" in data["error"]


def test_http_promote_undo_removes_from_collected(client, sandbox):
    entry = make_entry(sandbox)
    assert post(client + "/api/promote", {"id": entry["id"]})[0] == 200
    status, data = post(client + "/api/promote", {"id": entry["id"], "undo": True})
    assert status == 200 and data["ok"] and data["promoted"] is None

    refs = json.loads(urllib.request.urlopen(client + "/api/refs").read())["refs"]
    assert not [r for r in refs if r["group"] == "已收藏"]
    assert [r for r in refs if r["group"] == "生成结果"]


def test_http_ledger_carries_prompts_and_promoted_flag(client, sandbox):
    entry = make_entry(sandbox)
    post(client + "/api/promote", {"id": entry["id"]})

    ledger = json.loads(urllib.request.urlopen(client + "/api/ledger").read())
    assert ledger["prompts"][0]["prompt"] == "像素风立绘"
    assert ledger["entries"][0]["promoted"]["path"].endswith("raw.png")


def test_http_gallery_lists_outputs(client, sandbox):
    make_entry(sandbox)
    data = json.loads(urllib.request.urlopen(client + "/api/gallery").read())
    assert len(data["outputs"]) == 1
    assert data["promoted"] == []


def test_http_batch_endpoint_returns_versions(client, sandbox):
    entries = []
    for i in (1, 2):
        e = make_entry(sandbox, entry_id=f"20261201-12000{i}-aaaaaa")
        e.update({"batch": "b-http", "variant": i, "promoted": None})
        entries.append(e)
    app.write_json(app.LEDGER, {"entries": entries})

    data = json.loads(urllib.request.urlopen(client + "/api/batch?id=b-http").read())
    assert data["ok"] and data["batch"] == "b-http"
    assert [e["variant"] for e in data["entries"]] == [1, 2]
    assert data["ok_count"] == 2
    assert data["entries"][0]["image_url"].startswith("/api/asset?path=")


def test_http_batch_endpoint_unknown_returns_400(client, sandbox):
    make_entry(sandbox)
    with pytest.raises(urllib.error.HTTPError) as exc:
        urllib.request.urlopen(client + "/api/batch?id=b-missing")
    assert exc.value.code == 400


# ---------------------------------------------------------------- 参考图回看

def make_ref_entry(sandbox, refs, entry_id="20261202-120000-ref001"):
    """一条带指定 refs 的记录；refs 原样写进台账，模拟历史上存下来的数据。"""
    folder = sandbox / entry_id
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "raw.png").write_bytes(png(200, 200))
    entry = {
        "id": entry_id, "ts": "2026-12-02T12:00:00+08:00", "ok": True,
        "model": "doubao-seedream-5-5-flash", "size": "2K", "watermark": False,
        "seed": None, "prompt": "参考图回看", "note": "",
        "refs": refs,
        "usage": {"input_images": len(refs), "generated_images": 1,
                  "output_tokens": 100, "total_tokens": 100},
        "elapsed_ms": 1000, "fake": True,
        "image": {"path": f"docs/refs/ai/gen/{entry_id}/raw.png",
                  "thumb": f"docs/refs/ai/gen/{entry_id}/raw.png",
                  "remote_url": None, "size": "2048x2048", "output_format": "png"},
        "error": None,
    }
    app.write_json(app.LEDGER, {"entries": [entry]})
    return entry


def test_ledger_view_gives_each_ref_a_display_url(sandbox):
    # 沙箱 OUT 是临时目录，台账里记绝对路径（asset_path 允许白名单内的绝对路径）；
    # 真实台账里记的是相对仓库根的 docs/refs/ai/gen/_uploads/xxx，两条都能解析
    uploads = sandbox / "_uploads"
    uploads.mkdir(parents=True, exist_ok=True)
    (uploads / "a.png").write_bytes(png(64, 48))
    (uploads / "b.png").write_bytes(png(48, 64))
    make_ref_entry(sandbox, [
        {"name": "a.png", "path": str(uploads / "a.png"),
         "bytes": 100, "width": 64, "height": 48, "source": "path"},
        {"name": "b.png", "path": str(uploads / "b.png"),
         "bytes": 90, "width": 48, "height": 64, "source": "upload"},
    ])

    refs = app.ledger_view()["entries"][0]["refs"]
    assert [r["reason"] for r in refs] == ["ok", "ok"]
    for r in refs:
        assert r["url"].startswith("/api/thumb?path=")
        assert r["full_url"].endswith("&raw=1")
    # 台账里原有的元信息不能被改写丢弃
    assert refs[0]["width"] == 64 and refs[0]["bytes"] == 100
    assert refs[1]["source"] == "upload"


def test_ledger_view_marks_deleted_ref_instead_of_hiding_it(sandbox):
    make_ref_entry(sandbox, [
        {"name": "gone.png", "path": str(sandbox / "_uploads" / "gone.png"), "bytes": 10},
    ])
    refs = app.ledger_view()["entries"][0]["refs"]
    assert refs[0]["reason"] == "gone"
    assert refs[0]["url"] is None
    # 文件名/体积仍在，界面能说清「当时用的是哪张、现在已经丢了」
    assert refs[0]["name"] == "gone.png" and refs[0]["bytes"] == 10


def test_ledger_view_marks_legacy_ref_without_path(sandbox):
    make_ref_entry(sandbox, [{"name": "old.png", "bytes": 10, "mime": "image/png"}])
    refs = app.ledger_view()["entries"][0]["refs"]
    assert refs[0]["reason"] == "unrecorded"
    assert refs[0]["url"] is None


def test_batch_view_also_annotates_refs(sandbox):
    entry = make_ref_entry(sandbox, [
        {"name": "a.png", "path": str(sandbox / "_uploads" / "a.png"), "bytes": 10},
    ])
    entry.update({"batch": "b-refs", "variant": 1})
    app.write_json(app.LEDGER, {"entries": [entry]})
    data = app.batch_view("b-refs")
    assert data["entries"][0]["refs"][0]["reason"] == "gone"


def test_http_thumb_serves_jpeg_and_raw(sandbox, client):
    uploads = sandbox / "_uploads"
    uploads.mkdir(parents=True, exist_ok=True)
    raw = png(600, 400)
    ref_path = uploads / "a.png"
    ref_path.write_bytes(raw)
    make_ref_entry(sandbox, [
        {"name": "a.png", "path": str(ref_path), "bytes": len(raw)},
    ])
    rel = str(ref_path)

    thumb = urllib.request.urlopen(client + "/api/thumb?path=" + urllib.parse.quote(rel))
    blob = thumb.read()
    assert thumb.headers["Content-Type"] == "image/jpeg"
    assert blob[:2] == b"\xff\xd8"                   # JPEG 头
    # 缩略图真的缩小了（按尺寸判，纯色 PNG 的字节数比 JPEG 还小，不能拿体积比）
    with Image.open(io.BytesIO(blob)) as im:
        assert max(im.size) == app.REF_THUMB_MAX, im.size

    full = urllib.request.urlopen(
        client + "/api/thumb?path=" + urllib.parse.quote(rel) + "&raw=1").read()
    assert full == raw


def test_http_thumb_rejects_outside_and_missing(client, sandbox):
    for rel in ("C:/Windows/win.ini", "docs/refs/ai/gen/_uploads/nope.png",
                "docs/refs/ai/gen/ledger.json"):
        with pytest.raises(urllib.error.HTTPError) as exc:
            urllib.request.urlopen(client + "/api/thumb?path=" + urllib.parse.quote(rel))
        assert exc.value.code == 404, rel


def test_thumb_cache_reuses_and_invalidates(sandbox):
    uploads = sandbox / "_uploads"
    uploads.mkdir(parents=True, exist_ok=True)
    target = uploads / "a.png"
    target.write_bytes(png(300, 300, (10, 20, 30)))
    first = app.make_ref_thumb(target)
    second = app.make_ref_thumb(target)
    assert first == second and first.exists()          # 同一份文件命中缓存

    import os
    import time
    time.sleep(0.01)
    target.write_bytes(png(300, 300, (200, 30, 30)))
    os.utime(target, (time.time() + 5, time.time() + 5))
    third = app.make_ref_thumb(target)
    assert third != first                              # 原图变了换缓存文件
