"""Ark AgentPlan 生图工作台本地服务。

把项目里已有的「参考图 + 提示词 → 火山方舟 AgentPlan 生图」逻辑收成一个可交互的
本地工作台，并把每次调用的 API 用量（usage）写进本地台账，形成 plan 消耗视图。

  GET  /                       工作台页面（tools/ark_gen_workbench.html）
  GET  /api/config             模型、尺寸、关键状态、目录
  GET  /api/refs               可复用的项目素材（docs/refs/ai、art/characters/ori/frames）
  GET  /api/asset?path=...     读取白名单目录内的图片（缩略图/原图）
  GET  /api/thumb?path=...     记录回看用的缩略图（按路径+mtime 缓存，PIL 失败回退原图）
  GET  /api/ledger             台账条目 + 今日/本月/累计聚合 + 额度设置
  GET  /api/ledger.csv         台账 CSV 导出
  GET  /api/batch?id=...       同一批次的所有版本（多张对比回看）
  POST /api/generate           传参考图 + 提示词生图（真实调用 plan 接口）
  POST /api/settings           设置套餐额度与手工基线
  POST /api/preview            只返回将要发送的请求体（不调用 API、不消耗额度）
  POST /api/promote            把某张结果加入素材库；传 undo 取消入库
  GET  /api/health             健康检查

用量口径：接口响应里的 usage 是本次调用的权威计量；台账只做本地累计，不查询
余额（AgentPlan 没有公开的余额接口，已用 /api/plan/v3/usage 验证返回 404）。

用法：
    python tools/ark_gen_server.py [--port 8791] [--fake]

  --fake 用本地合成图代替真实调用，用于联调与自动化测试，不消耗额度。
"""
import argparse
import base64
import hashlib
import io
import json
import os
import re
import sys
import threading
import time
import urllib.error
import urllib.request
import uuid
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, unquote, urlparse

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bench_auth  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
KEY_FILE = ROOT / "tools" / "ark_key.txt"
API = "https://ark.cn-beijing.volces.com/api/plan/v3/images/generations"
MODEL_REGISTRY = (
    ROOT / ".agents" / "skills" / "byted-ark-seedream-skill"
    / "references" / "model-registry.builtin.json"
)
PAGE = ROOT / "tools" / "ark_gen_workbench.html"
OUT_LIVE = ROOT / "docs" / "refs" / "ai" / "gen"
OUT_FAKE = ROOT / "docs" / "refs" / "ai" / "gen_fake"
UPLOADS = OUT_LIVE / "_uploads"
THUMBS = OUT_LIVE / "_thumbs"
OUT = OUT_LIVE
LEDGER = OUT / "ledger.json"
SETTINGS = OUT / "settings.json"
ALLOWED_ROOTS = [
    OUT,
    ROOT / "docs" / "refs" / "ai",
    ROOT / "art" / "characters" / "ori" / "frames",
]

# 记录回看时参考图不在白名单里的兜底目录：只读，用来找回已被挪走的旧参考图
LEGACY_REF_ROOTS = [ROOT / "docs" / "refs", ROOT / "art"]
# 记录详情里参考图缩略图的最长边，够看清是哪张图，又不至于一次拖几十 MB
REF_THUMB_MAX = 512

MAX_REFS = 10
# 参考图按原图直传，不做缩放/重编码；限额对齐 AgentPlan 官方输入限制。
MAX_REF_BYTES = 30 * 1024 * 1024
MAX_REF_TOTAL_BYTES = 96 * 1024 * 1024
MAX_BODY_BYTES = 160 * 1024 * 1024
REF_FORMATS = {"JPEG": "image/jpeg", "PNG": "image/png", "WEBP": "image/webp",
               "BMP": "image/bmp", "TIFF": "image/tiff", "GIF": "image/gif"}
IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff", ".gif",
                  ".heic"}
SIZE_PRESETS = ["1K", "1.5K", "2K"]
CUSTOM_SIZE_MIN_PX = 921600
CUSTOM_SIZE_MAX_PX = 4624220
SIZE_RE = re.compile(r"^(\d{2,5})[xX×](\d{2,5})$")
# 批次号由页面生成（b-年月日-时分秒-随机），只做格式校验，避免写进台账的键不可控
BATCH_RE = re.compile(r"^[0-9A-Za-z_-]{1,48}$")
MAX_BATCH = 8

FALLBACK_MODELS = [
    {"id": "doubao-seedream-5-5-flash", "label": "Seedream 5.5 Flash",
     "aliases": ["5.5", "flash"], "note": "项目现用（v4 全帧管线）"},
    {"id": "doubao-seedream-5-0-flash", "label": "Seedream 5.0 Flash",
     "aliases": ["5.0"], "note": "AgentPlan 发布配置默认"},
    {"id": "doubao-seedream-5-0-flash-260915", "label": "Seedream 5.0 Flash (260915)",
     "aliases": [], "note": "兼容旧脚本固定 ID"},
    {"id": "doubao-seedream-5.0-pro", "label": "Seedream 5.0 Pro",
     "aliases": ["pro"], "note": "高精度 / 印刷排版"},
]

WRITE_LOCK = threading.Lock()


# ---------------------------------------------------------------- 基础工具

def now_iso():
    return datetime.now().astimezone().isoformat(timespec="seconds")


def read_key():
    env = (os.environ.get("ARK_API_KEY") or "").strip()
    if env:
        return env
    if KEY_FILE.exists():
        return KEY_FILE.read_text(encoding="utf-8").strip()
    return ""


def read_json(path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)


def load_models():
    """优先用项目实际在用的模型 ID 排在前面，其余补充发布配置里的模型。"""
    registry = read_json(MODEL_REGISTRY, {})
    published = {}
    for model in registry.get("models", []):
        if model.get("status") != "active" or model.get("modality") != "image":
            continue
        published[model["model_id"]] = {
            "id": model["model_id"],
            "label": model.get("display_name") or model["model_id"],
            "aliases": [a for a in (model.get("aliases") or []) if a != model["model_id"]],
            "note": "AgentPlan 发布配置",
        }
    out, seen = [], set()
    for pref in FALLBACK_MODELS:
        item = dict(pref)
        if item["id"] in published:
            item["aliases"] = published[item["id"]]["aliases"]
        out.append(item)
        seen.add(item["id"])
    for mid, item in published.items():
        if mid not in seen:
            out.append(item)
    return out


def summarize_usage(usage):
    usage = usage or {}
    return {
        "input_images": int(usage.get("input_images") or 0),
        "generated_images": int(usage.get("generated_images") or 0),
        "output_tokens": int(usage.get("output_tokens") or 0),
        "total_tokens": int(usage.get("total_tokens") or 0),
    }


def asset_path(rel):
    """把路径解析到白名单目录内；越界返回 None。"""
    if not rel:
        return None
    raw = Path(rel)
    p = (raw if raw.is_absolute() else ROOT / raw).resolve()
    for root in ALLOWED_ROOTS:
        try:
            inside = p.is_relative_to(root.resolve())
        except ValueError:
            inside = False
        if inside and p.is_file():
            return p
    return None


def rel_to_root(p: Path) -> str:
    try:
        return p.resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return str(p)


# ---------------------------------------------------------------- 参考图回看

def ref_file(rel):
    """回看用的参考图解析：先走白名单，再退回只读的旧目录兜底。

    老台账里的参考图可能被挪过位置（比如整目录搬家）；那也要能看到当时用的是哪张，
    否则「回看」就只有提示词没有图。越界路径与非图片后缀一律拒绝。
    """
    if not rel:
        return None
    if Path(rel).suffix.lower() not in IMAGE_SUFFIXES:
        return None
    p = asset_path(rel)
    if p:
        return p
    raw = Path(rel)
    if raw.is_absolute():
        return None                      # 绝对路径只允许落在白名单里
    cand = (ROOT / raw).resolve()
    for root in LEGACY_REF_ROOTS:
        try:
            inside = cand.is_relative_to(root.resolve())
        except ValueError:
            inside = False
        if inside and cand.is_file():
            return cand
    return None


def thumb_cache_path(p: Path) -> Path:
    """缩略图缓存按「路径 + 大小 + mtime」命名，原图换了自然换缓存。"""
    st = p.stat()
    key = f"{p.resolve().as_posix()}|{st.st_size}|{int(st.st_mtime)}"
    digest = hashlib.sha1(key.encode("utf-8")).hexdigest()[:16]
    return THUMBS / f"{digest}.jpg"


def make_ref_thumb(p: Path) -> Path:
    """参考图缩略图：一次生成后续复用，失败就退回原图（不阻断回看）。"""
    cache = thumb_cache_path(p)
    if cache.exists():
        return cache
    from PIL import Image

    THUMBS.mkdir(parents=True, exist_ok=True)
    with Image.open(p) as im:
        im.seek(0)                       # 动图只取第一帧
        thumb = im.convert("RGB")
        thumb.thumbnail((REF_THUMB_MAX, REF_THUMB_MAX), Image.LANCZOS)
        tmp = cache.with_suffix(".tmp.jpg")
        thumb.save(tmp, format="JPEG", quality=86)
    tmp.replace(cache)
    return cache


# ---------------------------------------------------------------- 参考图

def sniff_image(raw: bytes):
    """按文件头判断真实格式，避免只信扩展名。返回 (mime, pil_format)。"""
    head = raw[:16]
    if head[:3] == b"\xff\xd8\xff":
        return "image/jpeg", "JPEG"
    if head[:8] == b"\x89PNG\r\n\x1a\n":
        return "image/png", "PNG"
    if head[:4] == b"RIFF" and raw[8:12] == b"WEBP":
        return "image/webp", "WEBP"
    if head[:2] == b"BM":
        return "image/bmp", "BMP"
    if head[:4] in (b"II*\x00", b"MM\x00*"):
        return "image/tiff", "TIFF"
    if head[:6] in (b"GIF87a", b"GIF89a"):
        return "image/gif", "GIF"
    if raw[4:12] in (b"ftypheic", b"ftypheix", b"ftyphevc", b"ftypmif1", b"ftypavif"):
        return "image/heic", "HEIF"
    return None, None


def inspect_image(raw: bytes, name="image"):
    """校验一张参考图能否直传，返回元信息。不解码重建，原字节原样上行。"""
    size = len(raw)
    if not size:
        raise ValueError(f"参考图 {name} 是空文件")
    if size > MAX_REF_BYTES:
        raise ValueError(
            f"参考图 {name} 有 {size / 1024 / 1024:.1f}MB，"
            f"超过单张 {MAX_REF_BYTES // 1024 // 1024}MB 上限"
        )
    mime, pil_format = sniff_image(raw)
    if not mime:
        raise ValueError(f"参考图 {name} 不是受支持的图片格式"
                         f"（JPEG/PNG/WebP/BMP/TIFF/GIF/HEIC）")
    meta = {"mime": mime, "format": pil_format, "bytes": size}
    try:
        from PIL import Image

        with Image.open(io.BytesIO(raw)) as im:
            w, h = im.size
            frames = getattr(im, "n_frames", 1)
    except Exception as exc:  # noqa: BLE001
        if pil_format != "HEIF":
            raise ValueError(f"参考图 {name} 无法解析：{exc}") from exc
        # HEIC 需要额外插件；只做体积检查，尺寸交由服务端判断
        return {**meta, "width": None, "height": None,
                "warning": "HEIC 未在本机解码，未做尺寸校验"}
    px = w * h
    if w <= 14 or h <= 14:
        raise ValueError(f"参考图 {name} 尺寸 {w}x{h} 太小（宽高需大于 14）")
    if not (196 <= px <= 36000000):
        raise ValueError(f"参考图 {name} 总像素 {px} 超出 196–36000000 范围")
    if not (1 / 16 <= w / h <= 16):
        raise ValueError(f"参考图 {name} 宽高比 {w / h:.2f} 超出 1/16–16 范围")
    return {**meta, "width": w, "height": h, "frames": frames}


def image_to_data_uri(raw: bytes, name="image"):
    """原图直传：不做缩放与重编码，字节完全一致，只补 mime 头。"""
    meta = inspect_image(raw, name)
    return "data:" + meta["mime"] + ";base64," + base64.b64encode(raw).decode("ascii"), meta


def normalize_ref(item):
    """{path} 或 {dataUri, name} → (data_uri, meta)；字节保持原样。"""
    if item.get("dataUri"):
        uri = item["dataUri"]
        name = item.get("name") or "upload"
        if not isinstance(uri, str) or not uri.startswith("data:image/"):
            raise ValueError(f"参考图 {name} 不是图片 data URI")
        try:
            _head, b64 = uri.split(",", 1)
            raw = base64.b64decode(b64, validate=True)
        except Exception as exc:  # noqa: BLE001
            raise ValueError(f"参考图 {name} 解码失败：{exc}") from exc
        data_uri, meta = image_to_data_uri(raw, name)
        return data_uri, {**meta, "name": name, "source": "upload"}
    path = asset_path(item.get("path"))
    if not path:
        raise ValueError(f"参考图路径不在白名单目录内：{item.get('path')}")
    data_uri, meta = image_to_data_uri(path.read_bytes(), path.name)
    return data_uri, {**meta, "name": path.name, "source": "path",
                      "path": rel_to_root(path)}


# ---------------------------------------------------------------- 参数校验

def normalize_size(size=None):
    if size is None:
        size = "2K"
    if not isinstance(size, str):
        raise ValueError("尺寸需为 1K / 1.5K / 2K 或「宽x高」像素")
    size = size.strip()
    if size in SIZE_PRESETS:
        return size
    m = SIZE_RE.match(size)
    if not m:
        raise ValueError("尺寸需为 1K / 1.5K / 2K 或「宽x高」像素")
    w, h = int(m.group(1)), int(m.group(2))
    px = w * h
    if not (CUSTOM_SIZE_MIN_PX <= px <= CUSTOM_SIZE_MAX_PX):
        raise ValueError(
            f"自定义尺寸总像素需在 {CUSTOM_SIZE_MIN_PX}–{CUSTOM_SIZE_MAX_PX} 之间，当前 {px}"
        )
    ratio = w / h
    if not (1 / 16 <= ratio <= 16):
        raise ValueError("自定义尺寸宽高比需在 1/16–16 之间")
    return f"{w}x{h}"


def normalize_batch(payload):
    """批次号：同一批多张版本共用一个 id，用于回看对比；缺省表示单张老流程。"""
    batch = payload.get("batch")
    if batch in (None, ""):
        return {"batch": None, "variant": None}
    if not isinstance(batch, str) or not BATCH_RE.match(batch):
        raise ValueError("批次号格式不合法（1–48 位字母数字-_）")
    try:
        variant = int(payload.get("variant") or 0)
    except (TypeError, ValueError) as exc:
        raise ValueError("批次序号需为整数") from exc
    if not (1 <= variant <= MAX_BATCH):
        raise ValueError(f"批次序号需在 1–{MAX_BATCH} 之间")
    return {"batch": batch, "variant": variant}


def build_request(payload):
    prompt = (payload.get("prompt") or "").strip()
    if not prompt:
        raise ValueError("提示词不能为空")
    refs_in = payload.get("refs") or []
    if len(refs_in) > MAX_REFS:
        raise ValueError(f"参考图最多 {MAX_REFS} 张，当前 {len(refs_in)}")
    batch = normalize_batch(payload)
    ref_uris, ref_meta = [], []
    for item in refs_in:
        uri, meta = normalize_ref(item)
        ref_uris.append(uri)
        ref_meta.append(meta)
    total_bytes = sum(m["bytes"] for m in ref_meta)
    if total_bytes > MAX_REF_TOTAL_BYTES:
        raise ValueError(
            f"参考图合计 {total_bytes / 1024 / 1024:.1f}MB，"
            f"超过 {MAX_REF_TOTAL_BYTES // 1024 // 1024}MB 上限"
        )
    model = (payload.get("model") or "").strip()
    if not model:
        raise ValueError("请选择模型")
    body = {
        "model": model,
        "prompt": prompt,
        "response_format": "url",
        "size": normalize_size(payload.get("size")),
        "watermark": bool(payload.get("watermark", False)),
        "stream": False,
    }
    if ref_uris:
        body["image"] = ref_uris
    seed = payload.get("seed")
    if seed not in (None, "", 0, "0"):
        body["seed"] = int(seed)
    meta = {
        "prompt": prompt,
        "model": model,
        "size": body["size"],
        "watermark": body["watermark"],
        "seed": body.get("seed"),
        "refs": ref_meta,
        "note": (payload.get("note") or "").strip(),
        "batch": batch["batch"],
        "variant": batch["variant"],
    }
    return body, meta


# ---------------------------------------------------------------- 生图

def call_plan(body, timeout=240):
    key = read_key()
    if not key:
        raise RuntimeError("未找到 AgentPlan Key：请写入 tools/ark_key.txt 或设置 ARK_API_KEY")
    req = urllib.request.Request(
        API,
        data=json.dumps(body).encode("utf-8"),
        method="POST",
        headers={"Content-Type": "application/json", "Authorization": "Bearer " + key},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace")[:600]
        raise RuntimeError(f"HTTP {exc.code}: {detail}") from exc


def download_image(url, timeout=180):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read(), resp.headers.get("Content-Type", "")


def fake_image(body, index):
    """联调用的合成图：不联网、不消耗额度。"""
    from PIL import Image, ImageDraw

    w = h = 1024
    im = Image.new("RGB", (w, h), (24, 20, 38))
    d = ImageDraw.Draw(im)
    for y in range(h):
        t = y / h
        d.line([(0, y), (w, y)], fill=(int(28 + 60 * t), int(22 + 30 * t), int(52 + 90 * t)))
    for x in range(0, w, 64):
        d.line([(x, 0), (x, h)], fill=(40, 34, 62))
    for y in range(0, h, 64):
        d.line([(0, y), (w, y)], fill=(40, 34, 62))
    d.rectangle([80, 80, w - 80, h - 80], outline=(143, 134, 255), width=4)
    d.text((110, 120), "FAKE GENERATION", fill=(233, 231, 246))
    d.text((110, 150), f"model: {body.get('model')}", fill=(154, 149, 192))
    d.text((110, 176), f"size: {body.get('size')}", fill=(154, 149, 192))
    d.text((110, 202), f"refs: {len(body.get('image') or [])}", fill=(154, 149, 192))
    d.text((110, 228), f"#{index}", fill=(255, 204, 85))
    buf = io.BytesIO()
    im.save(buf, format="JPEG", quality=90)
    fake_url = "file://fake/" + hashlib.sha1(buf.getvalue()).hexdigest()[:12] + ".jpg"
    return {
        "data": [{"url": fake_url, "size": "1024x1024", "output_format": "jpeg"}],
        "usage": {"input_images": len(body.get("image") or []),
                  "generated_images": 1, "output_tokens": 16384, "total_tokens": 16384},
        "_fake_bytes": buf.getvalue(),
        "_fake_ext": "jpeg",
    }


def generate(payload, fake=False):
    body, meta = build_request(payload)
    started = time.time()
    entry_id = datetime.now().strftime("%Y%m%d-%H%M%S") + "-" + uuid.uuid4().hex[:6]
    entry = {
        "id": entry_id,
        "ts": now_iso(),
        "ok": False,
        "model": meta["model"],
        "size": meta["size"],
        "watermark": meta["watermark"],
        "seed": meta.get("seed"),
        "prompt": meta["prompt"],
        "note": meta["note"],
        "refs": meta["refs"],
        "batch": meta["batch"],
        "variant": meta["variant"],
        "usage": summarize_usage(None),
        "elapsed_ms": 0,
        "fake": bool(fake),
        "image": None,
        "error": None,
    }
    try:
        if fake:
            result = fake_image(body, meta.get("variant") or 1)
        else:
            result = call_plan(body)
        items = result.get("data") or []
        if not items or not items[0].get("url"):
            raise RuntimeError("接口未返回图片：" + json.dumps(result, ensure_ascii=False)[:400])
        item = items[0]
        if result.get("_fake_bytes"):
            raw, ext = result["_fake_bytes"], result["_fake_ext"]
        else:
            raw, ctype = download_image(item["url"])
            ext = "png" if "png" in (ctype or item.get("output_format", "")) else "jpeg"

        target = OUT / entry_id
        target.mkdir(parents=True, exist_ok=True)
        raw_path = target / f"raw.{ext}"
        raw_path.write_bytes(raw)
        thumb_path = target / "thumb.jpg"
        try:
            from PIL import Image

            with Image.open(io.BytesIO(raw)) as im:
                thumb = im.convert("RGB")
                thumb.thumbnail((560, 560), Image.LANCZOS)
                thumb.save(thumb_path, format="JPEG", quality=88)
        except Exception:  # noqa: BLE001 - 缩略图失败不影响生图结果
            thumb_path = None

        entry.update({
            "ok": True,
            "usage": summarize_usage(result.get("usage")),
            "image": {
                "path": rel_to_root(raw_path),
                "thumb": rel_to_root(thumb_path) if thumb_path else rel_to_root(raw_path),
                "remote_url": item.get("url"),
                "size": item.get("size"),
                "output_format": item.get("output_format"),
            },
        })
        (target / "meta.json").write_text(
            json.dumps({**entry, "request": {**body, "image": [
                "<data-uri>" for _ in (body.get("image") or [])]}},
                ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
    except Exception as exc:  # noqa: BLE001
        entry["error"] = str(exc)[:800]
    finally:
        entry["elapsed_ms"] = int((time.time() - started) * 1000)
        with WRITE_LOCK:
            ledger = read_json(LEDGER, {"entries": []})
            ledger.setdefault("entries", []).append(entry)
            write_json(LEDGER, ledger)
    return entry


# ---------------------------------------------------------------- 台账聚合

def bucket_key(ts, granularity):
    """按日或按月取台账条目的分组键；解析失败返回空串（不会命中任何区间）。"""
    try:
        dt = datetime.fromisoformat(ts)
    except Exception:  # noqa: BLE001
        return ""
    return dt.strftime("%Y-%m-%d") if granularity == "day" else dt.strftime("%Y-%m")


def group_key(e, index=0):
    """台账分组键：同一次「点生成」出的多张算一组。

    带 batch 的用批次号归组（一次点生成 → 一个批次 → N 条记录）；
    不带 batch 的是单张老流程，自己独立成组。没有 id 的脏数据用下标兜底，
    避免几条不同的记录被误并成一组。
    """
    batch = e.get("batch")
    if batch:
        return ("batch", batch)
    return ("single", e.get("id") or f"#{index}")


def group_entries(entries):
    """把台账条目按「一次点生成」归组，批次内的条目挂到 entries 上。

    返回顺序按每组最新一条的时间倒序（和原来列表一致）。
    组内条目按 variant 排序，失败的也在里面（带 error），这样页面上
    「这一批 3 张，2 张成功 1 张失败」能一眼看出来。
    """
    groups, order = {}, []
    for idx, e in enumerate(entries):
        key = group_key(e, idx)
        g = groups.get(key)
        if g is None:
            g = groups[key] = {
                "key": key[1] if key[0] == "batch" else str(key[1]),
                "batch": e.get("batch"),
                "entries": [],
            }
            order.append(key)
        g["entries"].append(e)

    out = []
    for key in order:
        g = groups[key]
        items = sorted(g["entries"],
                       key=lambda e: (e.get("variant") or 0, e.get("ts") or ""))
        ok = [e for e in items if e.get("ok")]
        usage = [summarize_usage(e.get("usage")) for e in ok]
        head = ok[0] if ok else items[0]
        out.append({
            "key": g["key"],
            "batch": g["batch"],
            "variant_count": len(items),
            "ok_count": len(ok),
            "fail_count": len(items) - len(ok),
            "ts": head.get("ts"),
            "prompt": head.get("prompt") or "",
            "model": head.get("model") or "",
            "size": head.get("size") or "",
            "note": head.get("note") or "",
            # 组内汇总：这次一共出/要出几张、花了多少
            "images": sum(u["generated_images"] for u in usage),
            "input_images": sum(u["input_images"] for u in usage),
            "tokens": sum(u["total_tokens"] for u in usage),
            "elapsed_ms": max((e.get("elapsed_ms") or 0) for e in items),
            "promoted_count": sum(1 for e in items if isinstance(e.get("promoted"), dict)),
            "refs": len(head.get("refs") or []),
            "image": head.get("image"),
            "error": None if ok else (items[0].get("error") or "失败"),
            "entries": items,
        })
    out.sort(key=lambda g: (g.get("ts") or ""), reverse=True)
    return out


def aggregate(entries, granularity, prefix):
    """按日/月聚合。calls 是「点了几次生成」，api_requests 才是真实请求数。

    这两件事必须分开：批量出 N 张是 1 次生成、N 次计费。
    只看 calls 会低估账单，只看 images 又不知道点了几次。
    """
    hits = [e for e in entries if bucket_key(e.get("ts", ""), granularity).startswith(prefix)]
    usage = [summarize_usage(e.get("usage")) for e in hits if e.get("ok")]
    groups = group_entries(hits)
    return {
        "calls": sum(1 for g in groups if g["ok_count"]),      # 生成次数（批次算 1）
        "api_requests": sum(1 for e in hits if e.get("ok")),   # 真实请求数（=计费次数）
        "images": sum(u["generated_images"] for u in usage),
        "input_images": sum(u["input_images"] for u in usage),
        "tokens": sum(u["total_tokens"] for u in usage),
        "failures": sum(1 for e in hits if not e.get("ok")),
    }


def annotate_refs(entries):
    """给每条记录的参考图补上「现在还能不能打开」，页面直接按 url 显示。

    只做标记、不改台账：台账是历史事实，缺图就是缺图，但界面要能一眼看出来，
    而不是默默挂一个破图。reason 分三种：
      ok         文件在，能显示
      gone       台账里记了路径，但文件已经不在了（被删/被移走）
      unrecorded 老记录只留了元信息、没记路径（早期直接走 data URI 上传的），无从找回
    """
    for e in entries:
        refs = e.get("refs") or []
        out = []
        for r in refs:
            if not isinstance(r, dict):
                out.append({"name": str(r), "url": None, "reason": "unrecorded"})
                continue
            rel = r.get("path")
            if not rel:
                out.append({**r, "url": None, "full_url": None, "reason": "unrecorded"})
                continue
            if ref_file(rel) is None:
                out.append({**r, "url": None, "full_url": None, "reason": "gone"})
                continue
            out.append({**r,
                        "url": "/api/thumb?path=" + quote(rel),
                        "full_url": "/api/thumb?path=" + quote(rel) + "&raw=1",
                        "reason": "ok"})
        e["refs"] = out
    return entries


def ledger_view(limit=200):
    ledger = read_json(LEDGER, {"entries": []})
    entries = ledger.get("entries", [])
    settings = read_json(SETTINGS, {})
    today = datetime.now().strftime("%Y-%m-%d")
    month = datetime.now().strftime("%Y-%m")
    baseline = settings.get("baseline") or {}
    baseline_ok = baseline.get("month") == month
    promoted = {e.get("id"): e.get("promoted") for e in entries
                if e.get("id") and isinstance(e.get("promoted"), dict)}
    rows = []
    for e in reversed(entries[-limit:]):
        row = dict(e)
        row["promoted"] = promoted.get(e.get("id"))
        row.setdefault("batch", None)
        row.setdefault("variant", None)
        rows.append(row)
    annotate_refs(rows)
    # 分组用全量台账算，避免 limit 把某一批截断成两半
    groups = group_entries(entries)
    for g in groups:
        annotate_refs(g["entries"])
        g["promoted"] = any(isinstance(e.get("promoted"), dict) for e in g["entries"])
    return {
        "entries": rows,
        "groups": groups,
        "total": len(entries),
        "total_groups": len(groups),
        "summary": {
            "today": aggregate(entries, "day", today),
            "month": aggregate(entries, "month", month),
            "all": aggregate(entries, "month", ""),
        },
        "settings": {
            "images_quota": settings.get("images_quota"),
            "tokens_quota": settings.get("tokens_quota"),
            "baseline_images": baseline.get("images", 0) if baseline_ok else 0,
            "baseline_tokens": baseline.get("tokens", 0) if baseline_ok else 0,
            "baseline_month": baseline.get("month"),
        },
        "models": load_models(),
        "prompts": prompt_history(entries),
    }


def prompt_history(entries, limit=40):
    """按最近使用顺序去重，给页面做「历史提示词」下拉。"""
    seen, out = set(), []
    for e in reversed(entries):
        text = (e.get("prompt") or "").strip()
        if not text or text in seen or not e.get("ok"):
            continue
        seen.add(text)
        out.append({
            "prompt": text,
            "id": e.get("id"),
            "ts": e.get("ts"),
            "model": e.get("model"),
            "size": e.get("size"),
            "refs": len(e.get("refs") or []),
        })
        if len(out) >= limit:
            break
    return out


def ledger_csv():
    """导出 CSV：一行一条 API 请求（真实计费口径），另加「生成」「批次张数」两列。

    想按「点了几次生成」看，把同批的「生成」列相同的行合并即可；
    想按账单核对，一行 = 一次请求，不用再心算。
    """
    entries = read_json(LEDGER, {"entries": []}).get("entries", [])
    seq = {}
    for g in group_entries(entries):
        for e in g["entries"]:
            seq[e.get("id")] = (g["key"], g["variant_count"])
    lines = ["时间,结果,模型,尺寸,水印,参考图数,生成张数,输入图数,tokens,耗时ms,"
             "生成,批次张数,批次,序号,入库,文件,提示词,错误"]
    for e in entries:
        u = summarize_usage(e.get("usage"))
        gkey, gcount = seq.get(e.get("id"), ("", 1))
        cells = [
            e.get("ts", ""), "成功" if e.get("ok") else "失败", e.get("model", ""),
            e.get("size", ""), "是" if e.get("watermark") else "否",
            str(len(e.get("refs") or [])), str(u["generated_images"]),
            str(u["input_images"]), str(u["total_tokens"]), str(e.get("elapsed_ms", "")),
            gkey, str(gcount),
            e.get("batch") or "", str(e.get("variant") or ""),
            "是" if isinstance(e.get("promoted"), dict) else "否",
            (e.get("image") or {}).get("path", ""),
            (e.get("prompt") or "").replace(",", "，").replace("\n", " "),
            (e.get("error") or "").replace(",", "，").replace("\n", " "),
        ]
        lines.append(",".join('"' + c.replace('"', '""') + '"' for c in cells))
    return "\ufeff" + "\n".join(lines)


# ---------------------------------------------------------------- HTTP

class Handler(BaseHTTPRequestHandler):
    server_version = "ArkGenWorkbench/1.0"

    def log_message(self, fmt, *args):  # noqa: A003
        pass

    # ---- helpers ----
    def _send(self, code, body=b"", ctype="text/plain; charset=utf-8", extra=None):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            # 浏览器刷新/关页/取消下载都会把连接掐掉，不是服务端错误
            pass

    def _json(self, code, data):
        self._send(code, json.dumps(data, ensure_ascii=False).encode("utf-8"),
                   "application/json; charset=utf-8")

    def _body(self):
        length = int(self.headers.get("Content-Length") or 0)
        if length <= 0:
            return {}
        if length > MAX_BODY_BYTES:
            raise ValueError(f"请求体 {length / 1024 / 1024:.0f}MB 超过上限")
        raw = self.rfile.read(length)
        return json.loads(raw.decode("utf-8"))

    def _raw_body(self):
        length = int(self.headers.get("Content-Length") or 0)
        if length <= 0:
            raise ValueError("空请求体")
        if length > MAX_REF_BYTES:
            raise ValueError(f"文件 {length / 1024 / 1024:.1f}MB 超过单张上限")
        return self.rfile.read(length)

    # ---- GET ----
    def do_OPTIONS(self):  # noqa: N802
        # 浏览器跨域预检（GitHub Pages 版页面要打到服务器）。gate 内部答 204。
        if not bench_auth.gate(self, GUARD):
            return
        self.send_response(204)
        self.send_header("Content-Length", "0")
        self.end_headers()


    def do_GET(self):  # noqa: N802
        if not bench_auth.gate(self, GUARD):
            return
        parsed = urlparse(self.path)
        path = unquote(parsed.path)
        query = parse_qs(parsed.query)
        if path in ("/", "/index.html"):
            if not PAGE.exists():
                return self._send(500, b"workbench page missing")
            return self._send(200, PAGE.read_bytes(), "text/html; charset=utf-8")
        if path == "/api/health":
            return self._json(200, {"ok": True, "fake": FAKE, "key": bool(read_key())})
        if path == "/api/config":
            return self._json(200, {
                "models": load_models(),
                "sizes": SIZE_PRESETS,
                "max_refs": MAX_REFS,
                "max_batch": MAX_BATCH,
                "max_ref_mb": MAX_REF_BYTES // 1024 // 1024,
                "max_ref_total_mb": MAX_REF_TOTAL_BYTES // 1024 // 1024,
                "defaults": {"model": (load_models()[0]["id"]), "size": "2K",
                             "watermark": False},
                "key_present": bool(read_key()),
                "fake": FAKE,
                "api": API,
                "out_dir": rel_to_root(OUT),
            })
        if path == "/api/refs":
            return self._json(200, {"refs": all_reusable_assets()})
        if path == "/api/gallery":
            return self._json(200, {"outputs": generation_outputs(),
                                    "promoted": promoted_assets()})
        if path == "/api/ledger":
            limit = int((query.get("limit") or ["200"])[0])
            return self._json(200, ledger_view(limit))
        if path == "/api/batch":
            try:
                data = batch_view((query.get("id") or [""])[0].strip())
            except ValueError as exc:
                return self._json(400, {"ok": False, "error": str(exc)})
            return self._json(200, {"ok": True, **data})
        if path == "/api/ledger.csv":
            csv = ledger_csv()
            return self._send(200, csv.encode("utf-8"), "text/csv; charset=utf-8",
                              {"Content-Disposition":
                               'attachment; filename="ark_gen_ledger.csv"'})
        if path == "/api/asset":
            p = asset_path((query.get("path") or [""])[0])
            if not p:
                return self._send(404, b"not found")
            return self._send(200, p.read_bytes(), content_type(p))
        if path == "/api/thumb":
            rel = (query.get("path") or [""])[0]
            p = ref_file(rel)
            if not p:
                return self._send(404, b"not found")
            # raw=1：点缩略图看原图。走同一个解析器，老路径也能打开
            if (query.get("raw") or [""])[0] in ("1", "true", "yes"):
                return self._send(200, p.read_bytes(), content_type(p))
            try:
                thumb = make_ref_thumb(p)
                return self._send(200, thumb.read_bytes(), "image/jpeg")
            except Exception:  # noqa: BLE001 - 缩略图失败就发原图，别让回看缺图
                return self._send(200, p.read_bytes(), content_type(p))
        return self._send(404, b"not found")

    # ---- POST ----
    def do_POST(self):  # noqa: N802
        if not bench_auth.gate(self, GUARD):
            return
        path = unquote(urlparse(self.path).path)
        if path == "/api/upload":
            # 前端直接把原图字节 POST 上来，避免 data URI 撑大 33% 再塞进 JSON
            return self._upload()
        try:
            payload = self._body()
        except Exception as exc:  # noqa: BLE001
            return self._json(400, {"ok": False, "error": f"请求体解析失败：{exc}"})
        if path == "/api/preview":
            try:
                body, meta = build_request(payload)
            except ValueError as exc:
                return self._json(400, {"ok": False, "error": str(exc)})
            preview = {**body, "image": ["<data-uri %d KB>" % (len(u) * 3 // 4 // 1024)
                                         for u in (body.get("image") or [])]}
            return self._json(200, {"ok": True, "request": preview, "meta": meta})
        if path == "/api/generate":
            try:
                entry = generate(payload, fake=FAKE)
            except ValueError as exc:
                return self._json(400, {"ok": False, "error": str(exc)})
            if entry.get("ok"):
                return self._json(200, {"ok": True, "entry": entry,
                                        "image_url": "/api/asset?path=" + quote(entry["image"]["path"]),
                                        "thumb_url": "/api/asset?path=" + quote(entry["image"]["thumb"])})
            return self._json(200, {"ok": False, "error": entry.get("error"), "entry": entry})
        if path == "/api/settings":
            return self._save_settings(payload)
        if path == "/api/promote":
            entry_id = (payload.get("id") or "").strip()
            try:
                info = promote_output(entry_id, undo=bool(payload.get("undo")))
            except ValueError as exc:
                return self._json(400, {"ok": False, "error": str(exc)})
            return self._json(200, {"ok": True, "promoted": info})
        return self._send(404, b"not found")

    def _upload(self):
        """收原图落盘到会话暂存区，返回引用；字节原样保留，不缩放不重编码。"""
        name = unquote(self.headers.get("X-Filename") or "paste")
        try:
            raw = self._raw_body()
            meta = inspect_image(raw, name)
        except ValueError as exc:
            return self._json(400, {"ok": False, "error": str(exc)})
        token = uuid.uuid4().hex[:12]
        ext = {"image/jpeg": "jpg", "image/png": "png", "image/webp": "webp",
               "image/bmp": "bmp", "image/tiff": "tif", "image/gif": "gif",
               "image/heic": "heic"}.get(meta["mime"], "bin")
        UPLOADS.mkdir(parents=True, exist_ok=True)
        (UPLOADS / f"{token}.{ext}").write_bytes(raw)
        return self._json(200, {
            "ok": True,
            "ref": {"path": rel_to_root(UPLOADS / f"{token}.{ext}"), "name": name},
            "meta": {**meta, "name": name},
        })

    def _save_settings(self, payload):
        settings = read_json(SETTINGS, {})
        for key in ("images_quota", "tokens_quota"):
            if key in payload:
                value = payload[key]
                settings[key] = None if value in (None, "", 0, "0") else int(value)
        if "baseline_images" in payload or "baseline_tokens" in payload:
            settings["baseline"] = {
                "month": datetime.now().strftime("%Y-%m"),
                "images": int(payload.get("baseline_images") or 0),
                "tokens": int(payload.get("baseline_tokens") or 0),
            }
        write_json(SETTINGS, settings)
        return self._json(200, {"ok": True, "settings": ledger_view(1)["settings"]})


def content_type(p: Path):
    suffix = p.suffix.lower()
    return {
        ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
        ".webp": "image/webp", ".gif": "image/gif",
        ".json": "application/json; charset=utf-8",
        ".html": "text/html; charset=utf-8",
    }.get(suffix, "application/octet-stream")


def list_refs():
    items = []
    for root, label in ((ROOT / "docs/refs/ai", "docs/refs/ai"),
                        (ROOT / "art/characters/ori/frames", "游戏帧")):
        if not root.exists():
            continue
        for p in sorted(root.glob("*")):
            if p.suffix.lower() not in (".png", ".jpg", ".jpeg", ".webp"):
                continue
            if p.name.startswith("_"):
                continue
            try:
                stat = p.stat()
            except OSError:
                continue
            items.append({
                "path": rel_to_root(p),
                "name": p.name,
                "group": label,
                "kb": round(stat.st_size / 1024, 1),
                "mtime": datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M"),
            })
    items.sort(key=lambda it: it["mtime"], reverse=True)
    return items


def all_reusable_assets():
    """素材库全集：项目素材 + 已收藏 + 生成产物，统一成一种结构。"""
    promoted = promoted_assets()
    promoted_paths = {a["path"] for a in promoted}
    generated = [g for g in generation_outputs() if g["path"] not in promoted_paths]
    for g in generated:
        g["group"] = "生成结果"
    return promoted + list_refs() + generated


def generation_outputs():
    """扫描 gen/<id>/ 下真实生成的原图，供「素材库」直接复用。

    不依赖台账：即使台账丢了/换机，磁盘上的产物照样能被捞回来用。
    """
    out = []
    if not OUT.exists():
        return out
    for folder in sorted(OUT.glob("2026*")):
        if not folder.is_dir():
            continue
        meta = read_json(folder / "meta.json", {})
        raw = _raw_of(folder)
        if raw is None:
            continue
        stat = raw.stat()
        out.append({
            "id": folder.name,
            "path": rel_to_root(raw),
            "thumb": rel_to_root(folder / "thumb.jpg") if (folder / "thumb.jpg").exists()
                     else rel_to_root(raw),
            "name": folder.name,
            "kb": round(stat.st_size / 1024, 1),
            "mtime": datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M"),
            "prompt": meta.get("prompt") or "",
            "model": meta.get("model") or "",
            "size": meta.get("size") or "",
            "refs": len(meta.get("refs") or []),
            "note": meta.get("note") or "",
            "batch": meta.get("batch"),
            "variant": meta.get("variant"),
        })
    out.sort(key=lambda it: it["mtime"], reverse=True)
    return out


def _raw_of(folder: Path):
    for ext in (".png", ".jpeg", ".jpg", ".webp"):
        cand = folder / ("raw" + ext)
        if cand.exists():
            return cand
    return None


def promote_output(entry_id, undo=False):
    """把某次生成结果登记为可复用素材（写进 promoted 表，素材库可见）。

    undo=True 取消登记：只清 promoted 标记，原图与台账记录都保留，
    素材库的「生成结果」分类仍然能捞到这张图。
    """
    folder = OUT / entry_id
    if not entry_id or not folder.is_dir():
        raise ValueError("找不到这次生成记录")
    meta = read_json(folder / "meta.json", {})
    with WRITE_LOCK:
        ledger = read_json(LEDGER, {"entries": []})
        hit = next((e for e in ledger.get("entries", []) if e.get("id") == entry_id), None)
        if hit is None:
            raise ValueError("台账里没有这条记录")
        if undo:
            if not isinstance(hit.get("promoted"), dict):
                raise ValueError("这张还没有加入素材库")
            hit.pop("promoted", None)
            write_json(LEDGER, ledger)
            return None
        raw = _raw_of(folder)
        if raw is None:
            raise ValueError("这次记录没有原图文件")
        hit["promoted"] = {
            "at": now_iso(),
            "path": rel_to_root(raw),
            "prompt": meta.get("prompt") or hit.get("prompt") or "",
        }
        write_json(LEDGER, ledger)
    return hit["promoted"]


def batch_view(batch_id):
    """同一批次的所有版本：按 variant 排序，失败的也列出来（带 error）。"""
    if not batch_id or not BATCH_RE.match(batch_id):
        raise ValueError("批次号格式不合法")
    entries = read_json(LEDGER, {"entries": []}).get("entries", [])
    hits = [e for e in entries if e.get("batch") == batch_id]
    if not hits:
        raise ValueError("找不到这个批次")
    hits.sort(key=lambda e: (e.get("variant") or 0, e.get("ts") or ""))
    out = []
    for e in hits:
        row = dict(e)
        row["thumb_url"] = ("/api/asset?path=" + quote(e["image"]["thumb"])) if e.get("image") else None
        row["image_url"] = ("/api/asset?path=" + quote(e["image"]["path"])) if e.get("image") else None
        out.append(row)
    annotate_refs(out)
    return {
        "batch": batch_id,
        "entries": out,
        "ok_count": sum(1 for e in hits if e.get("ok")),
        "promoted_count": sum(1 for e in hits if isinstance(e.get("promoted"), dict)),
        "prompt": hits[0].get("prompt") or "",
        "model": hits[0].get("model") or "",
        "size": hits[0].get("size") or "",
        "ts": hits[0].get("ts") or "",
    }


def promoted_assets():
    """已登记为素材的生成结果，按登记时间倒序。"""
    entries = read_json(LEDGER, {"entries": []}).get("entries", [])
    out = []
    for e in entries:
        pr = e.get("promoted")
        if not isinstance(pr, dict):
            continue
        p = asset_path(pr.get("path"))
        if not p:
            continue
        out.append({
            "id": e["id"],
            "path": rel_to_root(p),
            "name": f"{e['id']}.{p.suffix.lstrip('.')}",
            "group": "已收藏",
            "kb": round(p.stat().st_size / 1024, 1),
            "mtime": pr.get("at", "")[:16].replace("T", " "),
            "prompt": pr.get("prompt") or e.get("prompt") or "",
        })
    out.sort(key=lambda it: it["mtime"], reverse=True)
    return out


FAKE = False
# 访问门卫：本机默认全开；服务器上用 WORKBENCH_KEY / WORKBENCH_ALLOW_IPS 打开
GUARD = bench_auth.from_env(required=True)


def create_server(port=8791, host="127.0.0.1", fake=False):
    """fake 模式走独立输出目录与台账，避免联调数据污染真实 plan 消耗统计。"""
    global FAKE, OUT, LEDGER, SETTINGS, ALLOWED_ROOTS, UPLOADS, THUMBS
    FAKE = fake
    OUT = OUT_FAKE if fake else OUT_LIVE
    LEDGER = OUT / "ledger.json"
    SETTINGS = OUT / "settings.json"
    UPLOADS = OUT / "_uploads"
    THUMBS = OUT / "_thumbs"
    ALLOWED_ROOTS = [OUT, ROOT / "docs" / "refs" / "ai",
                     ROOT / "art" / "characters" / "ori" / "frames"]
    OUT.mkdir(parents=True, exist_ok=True)
    # Windows 上关掉 SO_REUSEADDR（否则两个进程可绑同端口、请求随机分发、
    # 静默跑旧代码）；Linux 上必须保持开启 —— 它的 SO_REUSEADDR 只作用于
    # TIME_WAIT，不会造成双进程，关掉反而让 systemd 重启卡在
    # "Address already in use" 无限循环（实测）。按平台区分。
    ThreadingHTTPServer.allow_reuse_address = (os.name != "nt")
    ThreadingHTTPServer.allow_reuse_port = False
    return ThreadingHTTPServer((host, port), Handler)


def main():
    global GUARD
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8791)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--fake", action="store_true")
    parser.add_argument("--access-key", default="")
    parser.add_argument("--allow-ip", default="")
    args = parser.parse_args()
    GUARD = bench_auth.from_env(args.access_key,
                                [x for x in args.allow_ip.split(",") if x],
                                required=True)
    srv = create_server(args.port, args.host, args.fake)
    port = srv.server_address[1]
    print(f"ark gen workbench: http://{args.host}:{port}/", flush=True)
    print(f"output dir: {OUT}", flush=True)
    print(f"mode: {'FAKE（不调用 API）' if args.fake else 'LIVE（消耗 plan 额度）'}", flush=True)
    print(f"key: {'found' if read_key() else 'MISSING'}", flush=True)
    print(f"access: ip={'locked' if GUARD.ip_locked else 'open'}"
          f" | key={'required' if GUARD.key_locked else 'open'}", flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
