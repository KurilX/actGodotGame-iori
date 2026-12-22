"""帧表工作台本地服务：自动切帧 + 抠图 + 每帧位移/缩放/时长 + 播放预览。

和 tools/layout_server.py（8777 帧对齐工作台）是同一套做法：只绑 127.0.0.1、
单文件 HTML、结果写固定相对路径。区别是这里处理的是「一张规格表里的多格
关键帧」，一次把整张表切成帧，并对每帧分配停留时长（hold ticks）。

    GET  /                      工作台页面（tools/sheet_studio.html）
    GET  /api/sheets            可选的规格表（素材库里的生成原图 + docs/refs/ai 下的图）
    GET  /api/analyze?path=     自动切帧：格子、分组、每格抠图尺寸
    GET  /api/cut?path=&idx=    单帧抠好的 RGBA 整块 PNG（编辑器画布直接画）
    GET  /api/raw?path=         规格表原图
    GET  /api/layout            当前布局（docs/refs/ai/sheet_studio.json）
    POST /api/save              写布局到固定路径
    POST /api/export            按布局出 80×80 帧 + durations.json 到
                                docs/refs/ai/sheet_frames/<sheet-id>/

用法：
    python tools/sheet_studio_server.py [--port 8778]
"""
from __future__ import annotations

import json
import os
import sys
import threading
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import sequence_batch
import sheet_cutter  # noqa: E402
import bench_auth  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

EDITOR = ROOT / "tools/sheet_studio.html"
LAYOUT = ROOT / "docs/refs/ai/sheet_studio.json"
EXPORT_ROOT = ROOT / "docs/refs/ai/sheet_frames"
IMAGE_EXT = (".png", ".jpg", ".jpeg", ".webp")

# 访问门卫：本机默认全开；服务器上用 WORKBENCH_KEY / WORKBENCH_ALLOW_IPS 打开
GUARD = bench_auth.from_env(required=False)

# 已分析过的规格表缓存：path -> analyze_sheet 结果
_ANALYZE_CACHE: dict[str, dict] = {}
# 抠图缓存：(path, rect) -> cut_cell 结果。没有它每次 /api/frame 都要重抠，很慢。
_CUT_CACHE: dict[tuple, dict | None] = {}

# 单飞锁：同一张表的 analyze 只让一个线程真跑，其余线程等它的结果。
# 为什么必须有：analyze_sheet 是 2~3 秒的纯 CPU 活（load_rgb + detect_grid + 逐格抠图），
# 而 ThreadingHTTPServer 是「每个连接一个线程」。页面一打开就并发打 25 个 /api/frame，
# 每个 handler 都先调 analyze()，缓存还是冷的時候 25 个线程各跑一遍 analyze_sheet
# （实测：25 个并发 35 秒、烧掉 182 秒 CPU，GIL 被打满，页面就一直停在「分析中…」）。
# 有了这把锁，冷启动也只会跑一遍，其余线程直接复用结果。
_ANALYZE_LOCKS: dict[str, threading.Lock] = {}
_ANALYZE_LOCKS_GUARD = threading.Lock()


def _lock_for(key: str) -> threading.Lock:
    """取某个 path 的 analyze 锁（懒创建；字典本身用一把小锁保护）。"""
    with _ANALYZE_LOCKS_GUARD:
        lk = _ANALYZE_LOCKS.get(key)
        if lk is None:
            lk = threading.Lock()
            _ANALYZE_LOCKS[key] = lk
        return lk


def _cut_cache_key(path: Path, frame: dict) -> tuple:
    """抠图缓存的键：bundle 按文件名，规格表按 rect。"""
    if sheet_cutter.is_bundle(path):
        return (str(path.resolve()), "file:" + str(frame.get("file") or ""))
    return (str(path.resolve()), tuple(int(v) for v in frame.get("rect") or []))


def get_cut(path: Path, frame: dict) -> dict | None:
    """取一帧抠图。bundle 直接读 RGBA 文件（不能再走背景泛洪），规格表按 rect 抠。"""
    key = _cut_cache_key(path, frame)
    if key not in _CUT_CACHE:
        if sheet_cutter.is_bundle(path):
            _CUT_CACHE[key] = sheet_cutter.load_frame_cut(path, frame.get("file") or "")
        else:
            _CUT_CACHE[key] = sheet_cutter.cut_cell(
                sheet_cutter.load_rgb(path),
                [int(v) for v in frame.get("rect") or []])
    return _CUT_CACHE[key]


# 同批共享调色板：path -> (palette_k, ndarray)。切一次很贵（3~4 秒），必须缓存。
_PALETTE_CACHE: dict[tuple, object] = {}


def get_palette(path: Path, frames: list[dict], k: int):
    if k <= 0:
        return None
    key = (str(path.resolve()), k)
    if key not in _PALETTE_CACHE:
        cuts = []
        for f in frames:
            got = get_cut(path, f)
            if got is not None:
                cuts.append(got["rgba"])
        _PALETTE_CACHE[key] = sheet_cutter.build_palette(cuts, k)
    return _PALETTE_CACHE[key]


def render_frame(path: Path, frame: dict, base: float, scale: float,
                 ox: int, oy: int, edge: str, downsample: str,
                 palette=None, grid: int = 80, grid_h: int | None = None,
                 cx: int = 40, foot: int = 78) -> bytes | None:
    """按导出用的同一个 compose_frame 渲染单帧 —— 保证「预览 = 导出」。"""
    got = get_cut(path, frame)
    if got is None:
        return None
    img = sheet_cutter.compose_frame(got["rgba"], base * scale, ox, oy,
                                     grid=grid, cx=cx, foot=foot,
                                     edge=edge, downsample=downsample,
                                     palette=palette, grid_h=grid_h)
    import io
    buf = io.BytesIO()
    img.save(buf, "PNG")
    return buf.getvalue()


def rel(path: Path) -> str:
    return path.resolve().relative_to(ROOT).as_posix()


def resolve_image(raw: str) -> Path:
    """只接受仓库内的图片/帧序列目录，拒绝越界。"""
    if not raw:
        raise ValueError("缺少 path")
    p = (ROOT / raw).resolve()
    if not p.is_relative_to(ROOT.resolve()):
        raise ValueError("路径越界")
    if p.is_dir():
        if not sheet_cutter.is_bundle(p):
            raise ValueError("不是帧序列目录（缺 durations.json 或 frames/*.png）")
        return p
    if p.suffix.lower() not in IMAGE_EXT:
        raise ValueError("不是图片")
    if not p.exists():
        raise ValueError("文件不存在")
    return p


def sheet_id(path: Path) -> str:
    """用父目录名当 id（生成结果是 20261201-...；散图用文件名）。"""
    if path.parent.name and path.name == "raw" + path.suffix.lower():
        return path.parent.name
    return path.stem


def sheet_thumb(path: Path) -> str | None:
    t = path.parent / "thumb.jpg"
    return rel(t) if t.exists() else None


def bundle_preview(p: Path) -> Path | None:
    """帧序列目录里挑一张能看的图：preview.png / _contact.png / 首帧。"""
    for name in ("preview.png", "_contact.png"):
        cand = p / name
        if cand.is_file():
            return cand
    frames = sheet_cutter.bundle_frames(p)
    return frames[0] if frames else None


def list_sheets() -> list[dict]:
    out = []
    seen = set()

    def add(p: Path, group: str, kind: str = "sheet"):
        key = str(p.resolve())
        if key in seen:
            return
        seen.add(key)
        try:
            stat = p.stat()
        except OSError:
            return
        item = {
            "path": rel(p),
            "id": sheet_id(p),
            "name": p.name,
            "group": group,
            "kind": kind,
            "mtime": __import__("datetime").datetime.fromtimestamp(
                stat.st_mtime).strftime("%Y-%m-%d %H:%M"),
            "thumb": sheet_thumb(p),
        }
        if kind == "bundle":
            # 目录没意义算 st_size，报帧数更有用；时间取目录 mtime
            try:
                item["frames"] = len(sheet_cutter.bundle_order(p))
            except ValueError as exc:
                item.update(frames=0, error=str(exc))
        else:
            item["kb"] = round(stat.st_size / 1024, 1)
        out.append(item)

    # 帧序列目录：K 帧工作台的导出 + 本台自己的导出（回炉改对位/时长用）
    for root, group in ((ROOT / "docs/refs/ai/kframes", "K帧导出"),
                        (ROOT / "docs/refs/ai/sheet_frames", "本台导出")):
        if not root.exists():
            continue
        for d in sorted(root.glob("*"), reverse=True):
            if not d.name.startswith(".") and d.is_dir() and sheet_cutter.is_bundle(d):
                add(d, group, kind="bundle")

    gen = ROOT / "docs/refs/ai/gen"
    if gen.exists():
        for folder in sorted(gen.glob("2026*"), reverse=True):
            for ext in IMAGE_EXT:
                cand = folder / ("raw" + ext)
                if cand.exists():
                    add(cand, "生成结果")
                    break
    for d, group in ((ROOT / "docs/refs/ai", "docs/refs/ai"),
                     (ROOT / "docs/refs/ai/poses", "docs/refs/ai/poses")):
        if not d.exists():
            continue
        for p in sorted(d.glob("*")):
            if p.is_file() and p.suffix.lower() in IMAGE_EXT and not p.name.startswith("_"):
                add(p, group)
    out.sort(key=lambda it: it["mtime"], reverse=True)
    return out


def analyze(path: Path) -> dict:
    key = str(path.resolve())
    mtime = path.stat().st_mtime
    cached = _ANALYZE_CACHE.get(key)
    if cached and cached["_mtime"] == mtime:
        return cached
    # 冷缓存：同一条 path 只让一个线程真跑 analyze_sheet，其余在这里排队等结果。
    # 不加锁的话页面刚打开时并发 25 个 /api/frame 会各跑一遍（实测 35 秒 / 182 秒 CPU）。
    with _lock_for(key):
        cached = _ANALYZE_CACHE.get(key)          # 等锁期间别人可能已经算完了
        if cached and cached["_mtime"] == mtime:
            return cached
        return _analyze_uncached(path, key, mtime)


def _analyze_uncached(path: Path, key: str, mtime: float) -> dict:
    if sheet_cutter.is_bundle(path):
        res = sheet_cutter.analyze_bundle(path)
    else:
        res = sheet_cutter.analyze_sheet(path)
    base_scale = sheet_cutter.suggest_scale(res["frames"])
    canvas = sheet_cutter.suggest_canvas(res["frames"], 1.0)
    if res.get("source_canvas"):
        w, h = res["source_canvas"]
        canvas = {"grid_w": w, "grid_h": h, "cx": w // 2, "foot": max(0, h - 2)}
    public_frames = []
    for f in res["frames"]:
        # 顺手把抠图结果塞进缓存：analyze 反正已经抠过一遍了，
        # 不存的话 /api/frame 会再抠一次（12 格 × 每次几百毫秒）。
        _CUT_CACHE[_cut_cache_key(path, f)] = {
            "rgba": f["_rgba"], "bbox": f["bbox"],
            "w": f["cutw"], "h": f["cuth"], "area": f["area"],
        }
        public_frames.append({k: v for k, v in f.items() if not k.startswith("_")})
    payload = {
        "_mtime": mtime,
        "sheet": rel(path),
        "id": sheet_id(path),
        "size": res["size"],
        "grid": res["grid"],
        "groups": res["groups"],
        "frames": public_frames,
        "base_scale": base_scale,
        # 原分辨率下按这批内容算出来的画布（动画帧测试默认用它）
        "canvas": canvas,
        "kind": res.get("kind", "sheet"), "source_canvas": res.get("source_canvas"),
    }
    if "fps" in res:
        payload["fps"] = res["fps"]
    _ANALYZE_CACHE[key] = payload
    return payload


def default_layout(payload: dict) -> dict:
    """按自动分析结果生成一份「每帧 1 tick」的初始布局。

    默认是**原始分辨率**（base_scale=1、画布按内容自动算），因为这是动画帧测试，
    不是接游戏 —— 套 80×80 会把 431px 的角色压到 52px，糊到没法看。
    要出游戏帧时，在工作台把「输出规格」切到 80×80 即可。
    """
    by_index = {f["index"]: f for f in payload["frames"]}
    groups = []
    for g in payload["groups"]:
        frames = []
        for idx in g["cells"]:
            f = by_index.get(idx)
            if not f:
                continue
            item = {
                "rect": f["rect"],
                # bundle 的每帧停留时长来自 durations.json，规格表默认 1
                "hold": max(1, int(f.get("hold", 1))),
                "scale": 1.0,
                "offsetX": 0,
                "offsetY": 0,
                "srcIndex": idx,
            }
            if f.get("file"):
                item["file"] = f["file"]        # bundle 导出要按文件名找帧
            frames.append(item)
        groups.append({"name": g["name"], "loop": bool(g.get("loop", False)),
                       "frames": frames})

    # 原分辨率下按内容算画布
    canvas = payload.get("canvas") or sheet_cutter.suggest_canvas(payload["frames"], 1.0)
    return {
        "version": 1,
        "sheet": payload["sheet"],
        "id": payload["id"],
        "fps": float(payload.get("fps") or 12),
        "target": {"grid": canvas["grid_w"], "grid_h": canvas["grid_h"],
                   "cx": canvas["cx"], "foot": canvas["foot"],
                   "base_scale": 1.0, "size_mode": "source" if payload.get("source_canvas") else "native",
                   "edge": sheet_cutter.DEFAULT_EDGE,
                   "downsample": sheet_cutter.DEFAULT_DOWNSAMPLE,
                   # 原分辨率下量化只会丢细节，默认关
                   "palette_k": 0},
        "groups": groups,
    }


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass

    def _send(self, code, body=b"", ctype="text/plain; charset=utf-8"):
        try:
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionAbortedError, ConnectionResetError):
            # 浏览器在长任务（导出/切帧）期间关掉了页面，响应写不出去——
            # 这不是服务端错误，别在控制台刷一大段 traceback。
            pass

    def _json(self, obj, code=200):
        self._send(code, json.dumps(obj, ensure_ascii=False).encode("utf-8"),
                   "application/json; charset=utf-8")

    def _err(self, exc: Exception, code=400):
        self._json({"ok": False, "error": str(exc),
                    "trace": traceback.format_exc()[-1500:]}, code)

    # ---------- GET ----------
    def do_OPTIONS(self):  # noqa: N802
        # 浏览器跨域预检（GitHub Pages 版页面要打到服务器）。gate 内部答 204。
        if not bench_auth.gate(self, GUARD):
            return
        self.send_response(204)
        self.send_header("Content-Length", "0")
        self.end_headers()


    def do_GET(self):
        if not bench_auth.gate(self, GUARD):
            return
        u = urlparse(unquote(self.path))
        path, q = u.path, parse_qs(u.query)
        try:
            if path in ("/", "/index.html"):
                if not EDITOR.exists():
                    self._send(500, b"editor html missing")
                    return
                self._send(200, EDITOR.read_bytes(), "text/html; charset=utf-8")
                return
            if path == "/api/sheets":
                self._json({"sheets": list_sheets()})
                return
            if path == "/api/analyze":
                p = resolve_image(q.get("path", [""])[0])
                self._json(analyze(p))
                return
            if path == "/api/layout":
                if LAYOUT.exists():
                    self._json(json.loads(LAYOUT.read_text(encoding="utf-8")))
                else:
                    self._json({})
                return
            if path == "/api/cut":
                p = resolve_image(q.get("path", [""])[0])
                idx = int(q.get("idx", ["-1"])[0])
                data = analyze(p)
                frame = next((f for f in data["frames"] if f["index"] == idx), None)
                if frame is None:
                    self._send(404, b"no such frame")
                    return
                got = get_cut(p, frame)
                if got is None:
                    self._send(500, b"cut failed")
                    return
                import io
                buf = io.BytesIO()
                got["rgba"].save(buf, "PNG")
                self._send(200, buf.getvalue(), "image/png")
                return
            if path == "/api/frame":
                # 按导出同一个 compose_frame 渲染 80×80，预览/缩略图都走它
                p = resolve_image(q.get("path", [""])[0])
                idx = int(q.get("idx", ["-1"])[0])
                data = analyze(p)
                frame = next((f for f in data["frames"] if f["index"] == idx), None)
                if frame is None:
                    self._send(404, b"no such frame")
                    return
                base = float(q.get("base", [data["base_scale"]])[0])
                scale = float(q.get("scale", ["1"])[0])
                ox = int(q.get("ox", ["0"])[0])
                oy = int(q.get("oy", ["0"])[0])
                edge = q.get("edge", [sheet_cutter.DEFAULT_EDGE])[0]
                down = q.get("down", [sheet_cutter.DEFAULT_DOWNSAMPLE])[0]
                pk = int(q.get("pk", ["0"])[0])
                # 画布尺寸由前端传（动画帧测试用大画布，接游戏用 80×80）
                gw = int(q.get("gw", ["80"])[0])
                gh = int(q.get("gh", [str(gw)])[0])
                gcx = int(q.get("gcx", [str(gw // 2)])[0])
                gfoot = int(q.get("gfoot", [str(gh - 2)])[0])
                if q.get("mode") == ["source"] and p.is_dir():
                    import io
                    buf = io.BytesIO()
                    sheet_cutter.original_frame(p, frame["file"], (gw, gh), base*scale, ox, oy).save(buf, "PNG")
                    self._send(200, buf.getvalue(), "image/png")
                    return
                palette = get_palette(p, data["frames"], pk) if pk > 0 else None
                png = render_frame(p, frame, base, scale, ox, oy,
                                   edge, down, palette,
                                   grid=gw, grid_h=gh, cx=gcx, foot=gfoot)
                if png is None:
                    self._send(500, b"render failed")
                    return
                self._send(200, png, "image/png")
                return
            if path == "/api/raw":
                p = resolve_image(q.get("path", [""])[0])
                if p.is_dir():
                    use = bundle_preview(p)
                    if use is None:
                        self._send(404, b"empty bundle")
                        return
                    p = use
                ctype = "image/png" if p.suffix.lower() == ".png" else "image/jpeg"
                self._send(200, p.read_bytes(), ctype)
                return
            if path == "/api/thumb":
                p = resolve_image(q.get("path", [""])[0])
                if p.is_dir():
                    use = bundle_preview(p)
                    if use is None:
                        self._send(404, b"empty bundle")
                        return
                else:
                    t = p.parent / "thumb.jpg"
                    use = t if t.exists() else p
                ctype = "image/png" if use.suffix.lower() == ".png" else "image/jpeg"
                self._send(200, use.read_bytes(), ctype)
                return
            if path.startswith("/api/batch/"):
                parts = path.split("/")
                allowed = {"sequence.zip": "application/zip", "manifest.json": "application/json",
                           "_contact.png": "image/png"}
                if (len(parts) == 5 and sequence_batch.ID.fullmatch(parts[3]) and parts[4] in allowed):
                    fp = EXPORT_ROOT / parts[3] / parts[4]
                    if fp.is_file() and fp.resolve().is_relative_to(EXPORT_ROOT.resolve()):
                        self._send(200, fp.read_bytes(), allowed[parts[4]])
                        return
                self._send(404, b"batch not found")
                return
            if path.startswith("/export/"):
                # 导出目录里的帧预览
                target = (EXPORT_ROOT / path[len("/export/"):]).resolve()
                if not target.is_relative_to(EXPORT_ROOT.resolve()) or not target.exists():
                    self._send(404, b"not found")
                    return
                ctype = "image/png" if target.suffix.lower() == ".png" else "application/json"
                self._send(200, target.read_bytes(), ctype)
                return
            self._send(404, b"not found")
        except ValueError as exc:
            self._err(exc, 400)
        except Exception as exc:  # noqa: BLE001
            self._err(exc, 500)

    # ---------- POST ----------
    def do_POST(self):
        if not bench_auth.gate(self, GUARD):
            return
        u = urlparse(unquote(self.path))
        length = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(length) if length else b""
        try:
            if u.path == "/api/save":
                data = json.loads(body.decode("utf-8"))
                LAYOUT.parent.mkdir(parents=True, exist_ok=True)
                LAYOUT.write_text(json.dumps(data, ensure_ascii=False, indent=2),
                                  encoding="utf-8")
                self._json({"ok": True, "path": rel(LAYOUT),
                            "bytes": LAYOUT.stat().st_size})
                return
            if u.path == "/api/export":
                data = json.loads(body.decode("utf-8"))
                sheet = resolve_image(data.get("sheet", ""))
                manifest, durations = sequence_batch.publish(data, sheet, EXPORT_ROOT)
                self._json({"ok": True, "out": rel(EXPORT_ROOT / manifest["batch"]),
                            "frames": manifest["frameCount"], "manifest": manifest, "durations": durations})
                return
            self._send(404, b"not found")
        except ValueError as exc:
            self._err(exc, 400)
        except Exception as exc:  # noqa: BLE001
            self._err(exc, 500)


def main():
    global GUARD
    port = 8778
    if "--port" in sys.argv:
        port = int(sys.argv[sys.argv.index("--port") + 1])
    host = sys.argv[sys.argv.index("--host") + 1] if "--host" in sys.argv else "127.0.0.1"
    key = sys.argv[sys.argv.index("--access-key") + 1] if "--access-key" in sys.argv else ""
    allow = sys.argv[sys.argv.index("--allow-ip") + 1] if "--allow-ip" in sys.argv else ""
    GUARD = bench_auth.from_env(key, [x for x in allow.split(",") if x],
                                required=False)
    # Windows 上关掉 SO_REUSEADDR（否则两个进程可绑同端口、请求随机分发、
    # 静默跑旧代码）；Linux 上必须保持开启 —— 它的 SO_REUSEADDR 只作用于
    # TIME_WAIT，不会造成双进程，关掉反而让 systemd 重启卡在
    # "Address already in use" 无限循环（实测）。按平台区分。
    ThreadingHTTPServer.allow_reuse_address = (os.name != "nt")
    ThreadingHTTPServer.allow_reuse_port = False
    srv = ThreadingHTTPServer((host, port), Handler)
    print(f"sheet studio: http://{host}:{port}/", flush=True)
    print(f"layout file: {LAYOUT}", flush=True)
    print(f"access: ip={'locked' if GUARD.ip_locked else 'open'}"
          f" | key={'required' if GUARD.key_locked else 'open'}", flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    main()
