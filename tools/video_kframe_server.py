"""视频 K 帧工作台本地服务：视频播放 / 逐帧 / 一键抠白底 / 暂存区 / 导出连贯帧。

和 8777（帧对齐）、8778（帧表切帧）、8791（Ark 生图）同一套做法：
只绑 127.0.0.1、单文件 HTML、数据落在固定相对路径。

做的事：
  1. 抽帧：把 mp4 拆成一张张 PNG，工作台里按帧跳转（←/→）
  2. 抠图：白底视频一键抠掉背景（tools/video_matte.py），保留主体与落地影
  3. 暂存：手动挑帧（空格）进暂存区，草稿存在浏览器 localStorage，退出不丢
  4. 导出：把暂存区按顺序写成一个素材文件夹（PNG 序列 + durations.json + 预览）

    GET  /                        工作台页面（tools/video_kframe.html）
    GET  /api/config              视频列表、默认参数
    GET  /api/video?path=         原始视频（浏览器 <video> 播）
    GET  /api/info?path=          视频元信息 + 帧数（ffprobe）
    GET  /api/source?path=&i=     第 i 帧原图（不抠图）
    GET  /api/frame?path=&i=&…    第 i 帧抠好背景的 PNG（带缓存）
    GET  /api/thumb?path=&i=&…    第 i 帧缩略图（列表用，快）
    GET  /api/keep?path=&i=&…     暂存区的单帧预览（同一套抠图参数）
    POST /api/export              暂存区 → docs/refs/ai/kframes/<id>/
    POST /api/preview-strip       暂存区 → 一张横向条缩略图（页面上直接看连贯性）

用法：
    python tools/video_kframe_server.py [--port 8779]
"""
from __future__ import annotations

import hashlib
import io
import os
import json
import queue
import re
import subprocess
import sys
import tempfile
import threading
import time
import traceback
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, unquote, urlparse

sys.path.insert(0, str(Path(__file__).resolve().parent))
import video_matte  # noqa: E402
import bench_auth  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
PAGE = ROOT / "tools" / "video_kframe.html"
AI_DIR = ROOT / "docs" / "refs" / "ai"
CACHE_ROOT = AI_DIR / "_kframe_cache"
EXPORT_ROOT = AI_DIR / "kframes"
DRAFT_PATH = AI_DIR / "kframe_draft.json"

# 访问门卫：本机默认全开；服务器上用 WORKBENCH_KEY / WORKBENCH_ALLOW_IPS 打开
GUARD = bench_auth.from_env(required=False)

VIDEO_EXT = (".mp4", ".webm", ".mov", ".m4v")
# 暂存区上限：一整个素材本来也就几十帧，给到 240 足够，防止误存满
MAX_KEEP = 240
# 手动修补上限：一帧上画几百笔已经很夸张了，给足但别让草稿无限膨胀
MAX_EDITS = 2000
# 笔刷半径上下限：前端滑块是 2–60，后端再兜一层 ——
# 以前没夹紧，传个 999（或 NaN/字符串）能一次把整张图擦成透明，人物直接消失
MIN_BRUSH = 2
MAX_BRUSH = 60

# 抠图缓存：(视频路径, 帧号, 参数签名) -> PNG bytes
_FRAME_CACHE: dict[tuple, bytes] = {}
_THUMB_CACHE: dict[tuple, bytes] = {}
_CACHE_LOCK = threading.Lock()

try:  # ffmpeg 走 imageio-ffmpeg 自带的静态包，不依赖系统 PATH
    import imageio_ffmpeg
    FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
except Exception:  # noqa: BLE001
    FFMPEG = None


def now_stamp():
    return datetime.now().strftime("%Y%m%d-%H%M%S")


def read_json(path: Path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return default


def write_json(path: Path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)


def rel(p: Path) -> str:
    try:
        return p.resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return str(p)


def resolve_video(rel_path: str) -> Path:
    """视频路径解析：只允许 docs/refs/ai 下的视频文件。"""
    if not rel_path:
        raise ValueError("缺少视频路径")
    p = (ROOT / rel_path).resolve() if not Path(rel_path).is_absolute() else Path(rel_path).resolve()
    if not p.is_relative_to(AI_DIR.resolve()):
        raise ValueError("视频必须放在 docs/refs/ai 下")
    if p.suffix.lower() not in VIDEO_EXT:
        raise ValueError(f"只支持 {', '.join(VIDEO_EXT)}")
    if not p.is_file():
        raise ValueError("视频不存在")
    return p


def video_key(p: Path) -> str:
    st = p.stat()
    raw = f"{p.resolve().as_posix()}|{st.st_size}|{int(st.st_mtime)}"
    return hashlib.sha1(raw.encode()).hexdigest()[:12]


def cache_dir(p: Path) -> Path:
    return CACHE_ROOT / video_key(p)


# ---------------------------------------------------------------- ffmpeg

def _run(args: list[str], timeout=180) -> subprocess.CompletedProcess:
    if not FFMPEG:
        raise RuntimeError("找不到 ffmpeg：请 pip install imageio-ffmpeg")
    # Windows 下路径里可能有中文，统一用 utf-8 且不捕获大输出
    return subprocess.run([FFMPEG, "-hide_banner", "-loglevel", "error", *args],
                          capture_output=True, timeout=timeout)


def video_info(p: Path) -> dict:
    """用 ffmpeg -i 的 stderr 解析时长/帧率/尺寸；再用抽帧数校准总帧数。"""
    meta_path = cache_dir(p) / "info.json"
    if meta_path.exists():
        try:
            return json.loads(meta_path.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            pass
    if not FFMPEG:
        raise RuntimeError("找不到 ffmpeg：请 pip install imageio-ffmpeg")
    out = subprocess.run([FFMPEG, "-hide_banner", "-i", str(p)],
                         capture_output=True, text=True,
                         encoding="utf-8", errors="replace")
    text = out.stderr or ""
    dur = re.search(r"Duration:\s*(\d+):(\d+):(\d+\.\d+)", text)
    seconds = 0.0
    if dur:
        seconds = int(dur.group(1)) * 3600 + int(dur.group(2)) * 60 + float(dur.group(3))
    fps = 0.0
    m = re.search(r"(\d+(?:\.\d+)?)\s*fps", text)
    if m:
        fps = float(m.group(1))
    size = None
    m = re.search(r"Video:.*?(\d{2,5})x(\d{2,5})", text)
    if m:
        size = {"w": int(m.group(1)), "h": int(m.group(2))}
    info = {"path": rel(p), "seconds": round(seconds, 3), "fps": fps,
            "size": size, "key": video_key(p), "frames": 0,
            "has_audio": "Audio:" in text}
    # 总帧数：抽一遍帧数出来（视频都很短，几十~几百帧，值得精确）
    frames_dir = cache_dir(p) / "src"
    if not (frames_dir.exists() and any(frames_dir.glob("*.png"))):
        extract_frames(p, frames_dir)
    info["frames"] = len(list(frames_dir.glob("*.png")))
    cache_dir(p).mkdir(parents=True, exist_ok=True)
    meta_path.write_text(json.dumps(info, ensure_ascii=False, indent=2), encoding="utf-8")
    return info


def extract_frames(p: Path, out_dir: Path) -> int:
    """抽帧到 out_dir/f_0001.png…（保留原始帧，不做任何重编码之外的处理）。"""
    out_dir.mkdir(parents=True, exist_ok=True)
    if any(out_dir.glob("f_*.png")):
        return len(list(out_dir.glob("f_*.png")))
    tmp = out_dir
    r = _run(["-i", str(p), "-fps_mode", "passthrough", str(tmp / "f_%04d.png")],
             timeout=600)
    if r.returncode != 0:
        raise RuntimeError("ffmpeg 抽帧失败：" +
                           (r.stderr or b"").decode("utf-8", "replace")[:400])
    return len(list(out_dir.glob("f_*.png")))


def source_frame(p: Path, idx: int) -> Path:
    info = video_info(p)
    if not (1 <= idx <= info["frames"]):
        raise ValueError(f"帧号越界：1–{info['frames']}")
    return cache_dir(p) / "src" / f"f_{idx:04d}.png"


# ---------------------------------------------------------------- 抠图

def _edits_sig(edits) -> str:
    """手动修补的缓存签名：把所有笔画（帧号/模式/笔刷/点）压成一个短哈希。"""
    if not edits:
        return "0"
    import hashlib

    parts = []
    for e in edits:
        if not isinstance(e, dict):
            continue
        pts = e.get("pts") or []
        parts.append(f"{e.get('frame')}:{e.get('mode')}:{e.get('brush')}:"
                     + ",".join(f"{int(p[0])},{int(p[1])}" for p in pts
                                if isinstance(p, (list, tuple)) and len(p) >= 2))
    return hashlib.sha1("|".join(parts).encode()).hexdigest()[:12]


def params_sig(opts: dict) -> str:
    keys = ("engine", "tol", "chroma", "soft", "trim", "scale", "preview", "despill")
    parts = [str(video_matte.RENDER_VERSION)] + [str(opts.get(k)) for k in keys]
    parts.append(_edits_sig(opts.get("edits")))
    return "|".join(parts)


def parse_opts(q: dict) -> dict:
    def num(name, default, lo, hi, cast=float):
        try:
            v = cast(q.get(name, [default])[0])
        except (TypeError, ValueError):
            v = default
        return max(lo, min(hi, v))

    engine = str(q.get("engine", [video_matte.DEFAULT_ENGINE])[0])
    if engine not in video_matte.ENGINES:
        engine = video_matte.DEFAULT_ENGINE
    edits = q.get("edits")
    # parse_qs 会给成 ['[json]']，所以先把单元素列表拆开再解析
    if isinstance(edits, (list, tuple)) and len(edits) == 1 and isinstance(edits[0], str):
        edits = edits[0]
    if isinstance(edits, str):
        try:
            edits = json.loads(edits)
        except Exception:  # noqa: BLE001
            edits = []
    return {
        "engine": engine,
        "tol": int(num("tol", video_matte.BG_LUM_TOL, 2, 60, int)),
        "chroma": int(num("chroma", video_matte.BG_MAX_CHROMA, 2, 80, int)),
        "soft": 1 if str(q.get("soft", ["1"])[0]) not in ("0", "false") else 0,
        "trim": 1 if str(q.get("trim", ["0"])[0]) not in ("0", "false") else 0,
        "scale": num("scale", 1.0, 0.05, 4.0),
        # 1 = 只要快（快速引擎出图，模型版后台补），页面首屏和胶片条都走它
        "preview": 1 if str(q.get("preview", ["0"])[0]) not in ("0", "false") else 0,
        # 去白边（内部白缝 + 轮廓回填），默认开
        "despill": 1 if str(q.get("despill", ["1"])[0]) not in ("0", "false") else 0,
        # 手动修补笔画（PS 选区等价物）
        "edits": edits if isinstance(edits, list) else [],
    }


def effective_engine(opts: dict) -> str:
    """实际用哪个引擎。

    **不再用 preview 偷偷降级到泛洪**：那个「先给快速版」的设计会让页面在模型
    算好的几秒里显示带白边的泛洪图，用户截图看到的正是这个中间态。
    现在 preview 只对**缩略图**有意义（小图上白边看不出来，又要快），
    主画面一律按用户选的引擎走。
    """
    engine = opts.get("engine") or video_matte.DEFAULT_ENGINE
    # 选的模型不存在时自动退到能用的那个，别让页面直接挂掉
    if not video_matte.engine_ready(engine):
        for alt in ("rmbg", "model", "flood"):
            if video_matte.engine_ready(alt):
                return alt
        return "flood"
    return engine


def render_matting(p: Path, idx: int, opts: dict, engine: str) -> bytes:
    """真正干活的那个：抽一帧 → 抠图（含去白边）→ 应用手动修补 → 裁边/缩放 → PNG。

    手动修补（maskEdits）是这个工作台的「PS 选区」等价物：
    页面在画布上涂一笔，就记成 {frame, mode:'erase'|'restore', brush:r, pts:[[x,y],...]}，
    这里用同样的笔刷半径把那些点「打成背景 / 打回主体」。
    因为存的是几何（点+半径）而不是位图，改笔刷大小、重放都无损。
    """
    from PIL import Image
    import numpy as np

    src = source_frame(p, idx)
    with Image.open(src) as im:
        rgb = np.array(im.convert("RGB"))
    out = video_matte.render_rgba(
        rgb, engine=engine, tol=opts["tol"], chroma_max=opts["chroma"],
        soft=bool(opts["soft"]), despill_on=bool(opts.get("despill", 1)))

    edits = [e for e in (opts.get("edits") or []) if int(e.get("frame") or 0) == idx]
    if edits:
        arr = np.array(out)
        alpha = arr[..., 3].astype(np.float32)
        for ed in edits:
            mode = ed.get("mode") or "erase"
            # 笔刷半径必须夹紧：页面传 0/负数会让圆退化成 1px，
            # 传一个巨大值（或 NaN/字符串）会一次糊掉整张图
            # ——实测 brush=999 能把不透明像素从 232587 打到 0，人物直接消失。
            try:
                r = int(ed.get("brush") or 8)
            except (TypeError, ValueError):
                r = 8
            r = max(MIN_BRUSH, min(MAX_BRUSH, r))
            for pt in (ed.get("pts") or []):
                try:
                    x, y = int(pt[0]), int(pt[1])
                except (TypeError, IndexError, ValueError):
                    continue
                _paint_disc(alpha, x, y, r, 0.0 if mode == "erase" else 255.0)
        arr[..., 3] = np.clip(alpha, 0, 255).astype(np.uint8)
        out = Image.fromarray(arr, "RGBA")
        # 补完再回填一次边缘色，避免修补处露出纸白
        fixed_rgb = video_matte.edge_extend(np.array(out)[..., :3], np.array(out)[..., 3])
        out = Image.fromarray(np.dstack([fixed_rgb, np.array(out)[..., 3]]), "RGBA")

    if opts["trim"]:
        alpha = np.array(out)[..., 3]
        box = video_matte.trimmed_bbox(alpha)
        if box:
            out = out.crop((box[0], box[1], box[2] + 1, box[3] + 1))
    if abs(opts["scale"] - 1.0) > 1e-6:
        import sheet_cutter
        tw = max(1, round(out.width * opts["scale"]))
        th = max(1, round(out.height * opts["scale"]))
        out = sheet_cutter.premultiplied_resize(out, tw, th)
    buf = io.BytesIO()
    out.save(buf, "PNG", optimize=False)
    return buf.getvalue()


def _paint_disc(alpha, cx: int, cy: int, radius: int, value: float):
    """在 alpha 数组上画一个圆（原地修改）。边界安全裁剪。"""
    import numpy as np

    h, w = alpha.shape
    r2 = radius * radius
    y0, y1 = max(0, cy - radius), min(h, cy + radius + 1)
    x0, x1 = max(0, cx - radius), min(w, cx + radius + 1)
    if y0 >= y1 or x0 >= x1:
        return
    yy, xx = np.ogrid[y0:y1, x0:x1]
    mask = (yy - cy) ** 2 + (xx - cx) ** 2 <= r2
    sub = alpha[y0:y1, x0:x1]
    sub[mask] = value


def matted_frame(p: Path, idx: int, opts: dict) -> bytes:
    """抠好背景的 PNG。带内存 + 磁盘两级缓存，换引擎/调参自然重算。"""
    engine = effective_engine(opts)
    sig = params_sig({**opts, "engine": engine})
    key = (str(p.resolve()), idx, sig)
    with _CACHE_LOCK:
        hit = _FRAME_CACHE.get(key)
    if hit is not None:
        return hit

    disk = cache_dir(p) / "matte" / f"{idx:04d}_{engine}_{_short(sig)}.png"
    if disk.exists():
        data = disk.read_bytes()
        with _CACHE_LOCK:
            _FRAME_CACHE[key] = data
        return data

    data = render_matting(p, idx, opts, engine)
    disk.parent.mkdir(parents=True, exist_ok=True)
    disk.write_bytes(data)
    with _CACHE_LOCK:
        _FRAME_CACHE[key] = data
    return data


# ------------------------------------------------- 后台批量跑模型
# 模型 5~9 秒一帧，107 帧要十分钟。页面不能等：先给泛洪版，模型版算好了再替换。
# 用单线程串行队列 + 进度查询，避免把 12 核全吃满导致页面卡死。

_MODEL_QUEUE: queue.Queue = queue.Queue()
_MODEL_STATE = {"running": False, "done": 0, "total": 0, "video": None,
                "current": None, "error": None, "started": 0.0, "finished": 0.0,
                "engine": None}
_MODEL_STATE_LOCK = threading.Lock()


def model_job_status() -> dict:
    with _MODEL_STATE_LOCK:
        return dict(_MODEL_STATE)


def queue_model_job(p: Path, indices: list[int], opts: dict) -> dict:
    """把一批帧排进精修队列。已经在跑的同一份视频不会重复排队。"""
    engine = effective_engine(opts)
    if engine == "flood":
        raise ValueError("泛洪引擎本来就是即时的，不需要精修")
    if not video_matte.engine_ready(engine):
        raise RuntimeError(f"抠图模型缺失：{engine}")
    with _MODEL_STATE_LOCK:
        if _MODEL_STATE["running"]:
            return {"ok": True, "queued": False, **dict(_MODEL_STATE)}
        _MODEL_STATE.update({
            "running": True, "done": 0, "total": len(indices), "video": rel(p),
            "current": None, "error": None, "started": time.time(), "finished": 0.0,
            "engine": engine,
        })
    for idx in indices:
        _MODEL_QUEUE.put((str(p.resolve()), idx, {**opts, "engine": engine}))
    threading.Thread(target=_model_worker, daemon=True).start()
    return {"ok": True, "queued": True, **model_job_status()}


# ------------------------------------------------- 精修台账
# 每帧精修过没有、用的哪个引擎，写成一个独立的 json 放在缓存目录。
# 用途：①页面在胶片条上标「已精修」+ 引擎名；②知道哪些帧可以跳过不用重算；
# ③排查「为什么这一帧看起来和别的帧不一样」。

REFINE_INDEX_LOCK = threading.Lock()


def refine_index_path(p: Path) -> Path:
    return cache_dir(p) / "refined.json"


def load_refine_index(p: Path) -> dict:
    return read_json(refine_index_path(p), {})


def _record_refine(p: Path, idx: int, engine: str):
    """某帧精修完，登记进台账（引擎 + 时间戳）。"""
    with REFINE_INDEX_LOCK:
        data = load_refine_index(p)
        data[str(idx)] = {
            "engine": engine,
            "at": datetime.now().astimezone().isoformat(timespec="seconds"),
        }
        write_json(refine_index_path(p), data)


def refine_status(p: Path, opts: dict | None = None) -> dict:
    """给页面用：每帧精修状态 + 各引擎统计。

    「精修过」的判定不只看台账，还要看**磁盘上真的有没有那份缓存文件**：
    用户可能清了缓存目录，台账却还在——那时必须显示「未精修」，否则
    页面会以为可以直接命中，点了才发现要重算。

    `opts` 传页面当前参数时会按**那套参数**算文件名；不传就用默认参数。
    否则用户改了容差/裁边之后，台账说「已精修」但实际命中不到。
    """
    base = {**_default_opts(), **(opts or {})}
    data = load_refine_index(p)
    cache = cache_dir(p) / "matte"
    frames = {}
    by_engine = {}
    for k, v in data.items():
        try:
            idx = int(k)
        except (TypeError, ValueError):
            continue
        engine = (v or {}).get("engine") or "?"
        sig = params_sig({**base, "engine": engine, "edits": []})
        disk = cache / f"{idx:04d}_{engine}_{_short(sig)}.png"
        alive = disk.exists()
        frames[str(idx)] = {
            "engine": engine,
            "at": (v or {}).get("at"),
            "cached": alive,
        }
        if alive:
            by_engine[engine] = by_engine.get(engine, 0) + 1
    return {
        "frames": frames,
        "count": sum(1 for f in frames.values() if f["cached"]),
        "by_engine": by_engine,
        "engine": base.get("engine"),
    }


def _default_opts() -> dict:
    """默认参数（和页面 defaults 一致），用来推算缓存文件名。"""
    return {"engine": video_matte.DEFAULT_ENGINE, "tol": video_matte.BG_LUM_TOL,
            "chroma": video_matte.BG_MAX_CHROMA, "soft": 1, "trim": 0,
            "scale": 1.0, "preview": 0, "despill": 1, "edits": []}


def _model_worker():
    """后台精修队列：算出**用户当前选的那个引擎**的版本，写进磁盘缓存。

    以前这里把引擎硬编码成 "model"，而页面请求的是用户选的引擎（默认 rmbg），
    两边签名不一样 → 队列算完的图用户在页面上永远命中不到，
    每次打开工作台都要重跑一遍精修。这是实打实的 bug。
    """
    from PIL import Image
    import numpy as np

    while True:
        try:
            path_s, idx, opts = _MODEL_QUEUE.get_nowait()
        except queue.Empty:
            break
        p = Path(path_s)
        try:
            with _MODEL_STATE_LOCK:
                _MODEL_STATE["current"] = idx
            # 用队列里带的引擎（由 queue_model_job 填好），别再硬编码
            engine = effective_engine(opts)
            sig = params_sig({**opts, "engine": engine})
            disk = cache_dir(p) / "matte" / f"{idx:04d}_{engine}_{_short(sig)}.png"
            if not disk.exists():
                disk.parent.mkdir(parents=True, exist_ok=True)
                disk.write_bytes(render_matting(p, idx, opts, engine))
            with _CACHE_LOCK:
                _FRAME_CACHE[(str(p), idx, sig)] = disk.read_bytes()
            _record_refine(p, idx, engine)
        except Exception as exc:  # noqa: BLE001 - 单帧失败不该中断整批
            with _MODEL_STATE_LOCK:
                _MODEL_STATE["error"] = f"#{idx}: {exc}"
        finally:
            with _MODEL_STATE_LOCK:
                _MODEL_STATE["done"] += 1
            _MODEL_QUEUE.task_done()
    with _MODEL_STATE_LOCK:
        _MODEL_STATE["running"] = False
        _MODEL_STATE["current"] = None
        _MODEL_STATE["finished"] = time.time()



def _short(sig: str) -> str:
    return hashlib.sha1(sig.encode()).hexdigest()[:8]


def thumb_frame(p: Path, idx: int, opts: dict, max_side: int = 240) -> bytes:
    """胶片条/暂存区用的小图。

    **先缩后抠**，不要「先按原分辨率抠完再缩」——后者要跑全尺寸的泛洪 + 羽化 +
    去白边 + color bleed，实测 1.8 秒一张；107 格胶片条就是三分钟。
    缩到 240px 再抠只要 10 毫秒上下，而 240px 的缩略图上白边根本看不出来。

    只走泛洪：模型（RMBG/anime-seg）在缩略图上是纯浪费，而且会让胶片条卡死。
    """
    from PIL import Image
    import numpy as np

    sig = params_sig(opts) + f"|t{max_side}"
    key = (str(p.resolve()), idx, sig)
    with _CACHE_LOCK:
        hit = _THUMB_CACHE.get(key)
    if hit is not None:
        return hit

    src = source_frame(p, idx)
    with Image.open(src) as im:
        rgb_img = im.convert("RGB")
        rgb_img.thumbnail((max_side, max_side), Image.LANCZOS)
        rgb = np.array(rgb_img)
    alpha = video_matte.flood_alpha(rgb, tol=opts["tol"], chroma_max=opts["chroma"])
    a8 = (np.clip(alpha, 0, 1) * 255).astype(np.uint8)
    rgb_out = video_matte.edge_extend(rgb, a8)
    out_img = Image.fromarray(np.dstack([rgb_out, a8]), "RGBA")
    buf = io.BytesIO()
    out_img.save(buf, "PNG", optimize=False)
    out = buf.getvalue()
    with _CACHE_LOCK:
        _THUMB_CACHE[key] = out
    return out


def source_thumb(p: Path, idx: int, max_side: int = 240) -> bytes:
    from PIL import Image
    src = source_frame(p, idx)
    with Image.open(src) as im:
        im = im.convert("RGB")
        im.thumbnail((max_side, max_side), Image.LANCZOS)
        buf = io.BytesIO()
        im.save(buf, "JPEG", quality=86)
        return buf.getvalue()


# ---------------------------------------------------------------- 列表 / 导出

def list_videos() -> list[dict]:
    out = []
    for p in sorted(AI_DIR.rglob("*")):
        if not p.is_file() or p.suffix.lower() not in VIDEO_EXT:
            continue
        try:
            st = p.stat()
        except OSError:
            continue
        out.append({
            "path": rel(p),
            "name": p.name,
            "kb": round(st.st_size / 1024, 1),
            "mtime": datetime.fromtimestamp(st.st_mtime).strftime("%Y-%m-%d %H:%M"),
        })
    out.sort(key=lambda x: x["mtime"], reverse=True)
    return out


def export_paths(asset_name: str) -> tuple[Path, Path]:
    """导出目录：kframes/<name>-<时间戳>/frames/*.png + durations.json + preview.png。

    名字做白名单清洗：只留中英文、数字、下划线、点、短横；再把连续的点和
    「.」开头的部分去掉 —— 防止 ../../ 这类名字把目录带到 kframes 外面。
    """
    safe = re.sub(r"[^\w\u4e00-\u9fff.-]+", "_", asset_name).strip("_")
    safe = re.sub(r"\.{2,}", "_", safe).lstrip(".").strip("_")
    if not safe or safe in (".", ".."):
        safe = "kframes"
    folder = EXPORT_ROOT / f"{safe}-{now_stamp()}"
    return folder, folder / "frames"


def build_durations(files: list[str], fps: float, loop: bool, group: str) -> dict:
    """写成和 sheet_frames/<id>/durations.json 兼容的结构，8778 那边能直接读。"""
    speed = float(fps)
    frames = []
    for i, name in enumerate(files):
        frames.append({
            "index": i,
            "file": name,
            "hold": 1,
            "duration": 1.0,
            "ms": round(1000.0 / speed, 1) if speed else 0.0,
        })
    return {
        group: {
            "fps": speed,
            "speed": speed,
            "loop": bool(loop),
            "frames": frames,
            "total_ticks": len(frames),
            "total_ms": round(1000.0 * len(frames) / speed, 1) if speed else 0.0,
        }
    }


def export_keep(payload: dict) -> dict:
    """把暂存区按顺序导出成一个素材文件夹。"""
    video = resolve_video((payload.get("video") or "").strip())
    opts = parse_opts({k: [v] for k, v in (payload.get("opts") or {}).items()})
    # 导出永远用当前选中的引擎，不用 preview 的快速档
    opts["preview"] = 0
    keep = payload.get("keep") or []
    if not keep:
        raise ValueError("暂存区是空的，没什么可导出")
    if len(keep) > MAX_KEEP:
        raise ValueError(f"暂存区最多 {MAX_KEEP} 帧，当前 {len(keep)}")

    info = video_info(video)
    name = (payload.get("name") or "").strip() or video.stem
    group = (payload.get("group") or "").strip() or "kframe"
    fps = float(payload.get("fps") or info.get("fps") or 24)
    loop = bool(payload.get("loop", False))

    folder, frames_dir = export_paths(name)
    frames_dir.mkdir(parents=True, exist_ok=True)

    written, missing = [], []
    for order, item in enumerate(keep, start=1):
        idx = int(item.get("frame") or 0)
        if idx <= 0:
            missing.append(idx)
            continue
        try:
            data = matted_frame(video, idx, opts)
        except ValueError:
            missing.append(idx)
            continue
        fname = f"{group}_{order - 1:03d}.png"
        (frames_dir / fname).write_bytes(data)
        written.append(fname)

    if not written:
        raise ValueError("没有导出任何帧（帧号都无效？）")

    (folder / "durations.json").write_text(
        json.dumps(build_durations(written, fps, loop, group),
                   ensure_ascii=False, indent=2), encoding="utf-8")

    # 连贯性预览：所有帧横向排成一张长条，肉眼就能看出跳帧/接不上
    strip = make_strip(video, opts, [int(k["frame"]) for k in keep if int(k.get("frame") or 0) > 0])
    (folder / "preview.png").write_bytes(strip)

    meta = {
        "name": name,
        "group": group,
        "video": rel(video),
        "fps": fps,
        "loop": loop,
        "opts": opts,
        "frames": written,
        "source_frames": [int(k["frame"]) for k in keep if int(k.get("frame") or 0) > 0],
        "missing": missing,
        "exported_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "out": rel(folder),
    }
    (folder / "meta.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    return meta


def make_strip(video: Path, opts: dict, indices: list[int], per_row: int = 0,
               cell: int = 160, pad: int = 6) -> bytes:
    """横向条预览：按顺序铺开，一眼看衔接。"""
    from PIL import Image

    imgs = []
    for idx in indices[:MAX_KEEP]:
        try:
            with Image.open(io.BytesIO(matted_frame(video, idx, opts))) as im:
                im = im.convert("RGBA")
                im.thumbnail((cell, cell), Image.LANCZOS)
                imgs.append(im.copy())
        except Exception:  # noqa: BLE001 - 单帧坏了不挡整条预览
            continue
    if not imgs:
        raise ValueError("没有可预览的帧")
    cols = per_row or min(len(imgs), 12)
    rows = (len(imgs) + cols - 1) // cols
    cw = max(i.width for i in imgs) + pad
    ch = max(i.height for i in imgs) + pad
    sheet = Image.new("RGBA", (cols * cw + pad, rows * ch + pad), (24, 26, 30, 255))
    for n, im in enumerate(imgs):
        cx = pad // 2 + (n % cols) * cw + (cw - im.width) // 2
        cy = pad // 2 + (n // cols) * ch + (ch - im.height) // 2
        sheet.alpha_composite(im, (cx, cy))
    buf = io.BytesIO()
    sheet.save(buf, "PNG")
    return buf.getvalue()


# ---------------------------------------------------------------- 草稿

def load_draft() -> dict:
    if not DRAFT_PATH.exists():
        return {}
    try:
        return json.loads(DRAFT_PATH.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return {}


def save_draft(payload: dict) -> dict:
    """草稿落盘到 docs/refs/ai/kframe_draft.json（这是「退出也不丢」的兜底）。

    页面本身也用 localStorage 存一份，两边都丢才需要重来；
    真正权威的是这份，因为清缓存/换浏览器时它还在。
    """
    keep = payload.get("keep")
    if keep is not None and len(keep) > MAX_KEEP:
        raise ValueError(f"暂存区最多 {MAX_KEEP} 帧")
    edits = payload.get("edits")
    if edits is not None and len(edits) > MAX_EDITS:
        raise ValueError(f"手动修补最多 {MAX_EDITS} 笔，当前 {len(edits)}")
    data = {
        "video": (payload.get("video") or "").strip(),
        "opts": payload.get("opts") or {},
        "name": payload.get("name") or "",
        "group": payload.get("group") or "",
        "fps": payload.get("fps"),
        "loop": bool(payload.get("loop", False)),
        "keep": keep if keep is not None else [],
        # 手动修补笔画：{frame, mode, brush, pts:[[x,y],...]}
        "edits": edits if edits is not None else [],
        "saved_at": datetime.now().astimezone().isoformat(timespec="seconds"),
    }
    DRAFT_PATH.parent.mkdir(parents=True, exist_ok=True)
    DRAFT_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"ok": True, "path": rel(DRAFT_PATH), "keep": len(data["keep"]),
            "edits": len(data["edits"])}


def clear_draft() -> dict:
    if DRAFT_PATH.exists():
        DRAFT_PATH.unlink()
    return {"ok": True, "cleared": True}


# ---------------------------------------------------------------- 联动
SHEET_PORT = 8778
SHEET_URL = f"http://127.0.0.1:{SHEET_PORT}/"
HUB_URL = "http://127.0.0.1:8760/"


def _port_alive(port: int) -> bool:
    import socket
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.6)
        return s.connect_ex(("127.0.0.1", port)) == 0


def _ensure_sheet_studio() -> dict:
    """帧表工作台（8778）没在跑就拉起它。先走 hub 的 /api/start（带进程管理），
    hub 不在就自己起一个裸进程兜底。返回 {"started": bool, "reason": str}。"""
    if _port_alive(SHEET_PORT):
        return {"started": False, "reason": "already running"}
    # 1) hub 代管启动（hub 挂了不挡路）。hub 的 /api/* 也装了门卫，
    #    服务器上配了 WORKBENCH_KEY 时要带上密钥（本机没锁也无害）。
    try:
        import urllib.request
        hub_key = (os.environ.get("WORKBENCH_KEY") or "").strip()
        req = urllib.request.Request(
            HUB_URL + "api/start",
            data=json.dumps({"id": "sheet-studio"}).encode("utf-8"),
            headers={"Content-Type": "application/json",
                     **({"X-Access-Key": hub_key} if hub_key else {})},
            method="POST")
        with urllib.request.urlopen(req, timeout=5) as r:
            data = json.loads(r.read().decode("utf-8"))
        if data.get("ok"):
            for _ in range(20):          # 最多等 10 秒起来
                if _port_alive(SHEET_PORT):
                    return {"started": True, "reason": "hub started"}
                time.sleep(0.5)
    except Exception:  # noqa: BLE001 - hub 不在就自己起
        pass
    # 2) 兜底：直接起（和 hub 的 start_one 同一套命令行）
    script = ROOT / "tools" / "sheet_studio_server.py"
    if not script.is_file():
        return {"started": False, "reason": f"找不到 {script.name}"}
    log = ROOT / "tools" / ".sheet-studio.log"
    flags = 0x00000008 | 0x00000200 if os.name == "nt" else 0
    with open(log, "ab") as logf:
        subprocess.Popen([sys.executable, "-X", "utf8", str(script),
                          "--port", str(SHEET_PORT)],
                         cwd=str(ROOT), stdout=logf, stderr=subprocess.STDOUT,
                         creationflags=flags, close_fds=True)
    for _ in range(20):
        if _port_alive(SHEET_PORT):
            return {"started": True, "reason": "spawned"}
        time.sleep(0.5)
    return {"started": False, "reason": "启动超时，去 hub 手动开"}


def send_to_sheet(out: str) -> dict:
    """把一个导出目录交给帧表工作台导入。只收 kframes/ 和 sheet_frames/ 下的目录。"""
    p = (ROOT / out).resolve()
    allowed = [(ROOT / "docs/refs/ai/kframes").resolve(),
               (ROOT / "docs/refs/ai/sheet_frames").resolve()]
    if not any(str(p).startswith(str(a)) for a in allowed):
        raise ValueError("只能导入 kframes/ 或 sheet_frames/ 下的导出目录")
    if not p.is_dir():
        raise ValueError(f"导出目录不存在：{out}")
    ensure = _ensure_sheet_studio()
    url = SHEET_URL + "?import=" + quote(rel(p))
    return {"ok": True, "url": url, "sheet": rel(p), **ensure}


# ---------------------------------------------------------------- HTTP

class Handler(BaseHTTPRequestHandler):
    server_version = "VideoKFrame/1.0"

    def log_message(self, fmt, *args):
        pass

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
            pass

    def _json(self, code, obj):
        self._send(code, json.dumps(obj, ensure_ascii=False).encode("utf-8"),
                   "application/json; charset=utf-8")

    def _err(self, exc, code=400):
        self._json(code, {"ok": False, "error": str(exc),
                          "trace": traceback.format_exc()[-1200:]})

    def _body(self) -> dict:
        n = int(self.headers.get("Content-Length") or 0)
        if n <= 0:
            return {}
        raw = self.rfile.read(n)
        return json.loads(raw.decode("utf-8"))

    # ---------- GET ----------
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
        u = urlparse(unquote(self.path))
        path, q = u.path, parse_qs(u.query)
        try:
            if path in ("/", "/index.html"):
                if not PAGE.exists():
                    return self._send(500, b"page missing")
                return self._send(200, PAGE.read_bytes(), "text/html; charset=utf-8")
            if path == "/api/config":
                vids = list_videos()
                return self._json(200, {
                    "videos": vids,
                    "ai_dir": rel(AI_DIR),
                    "export_dir": rel(EXPORT_ROOT),
                    "max_keep": MAX_KEEP,
                    "ffmpeg": bool(FFMPEG),
                    "model": {
                        "available": video_matte.model_available("anime"),
                        "path": rel(video_matte.MODEL_PATH),
                        "name": "anime-seg (isnetis)",
                    },
                    "models": {
                        "rmbg": {
                            "available": video_matte.model_available("rmbg"),
                            "path": rel(video_matte.RMBG_PATH),
                            "name": "RMBG-1.4 (BRIA)",
                            "note": "通用最强之一，内缝漏白更少",
                        },
                        "model": {
                            "available": video_matte.model_available("anime"),
                            "path": rel(video_matte.MODEL_PATH),
                            "name": "anime-seg",
                            "note": "二次元专用，白衣服保得住",
                        },
                        "flood": {"available": True, "name": "边缘泛洪",
                                  "note": "几十毫秒，缩略图/兜底"},
                    },
                    "engines": list(video_matte.ENGINES),
                    "default_engine": video_matte.DEFAULT_ENGINE,
                    "defaults": {"engine": video_matte.DEFAULT_ENGINE,
                                 "tol": video_matte.BG_LUM_TOL,
                                 "chroma": video_matte.BG_MAX_CHROMA,
                                 "soft": 1, "trim": 0, "scale": 1.0},
                    "draft": load_draft(),
                })
            if path == "/api/video":
                p = resolve_video(q.get("path", [""])[0])
                # 视频要支持拖动进度条 → 给 Range 支持，浏览器才能 seek
                return self._send_video(p)
            if path == "/api/info":
                p = resolve_video(q.get("path", [""])[0])
                return self._json(200, {"ok": True, **video_info(p)})
            if path == "/api/source":
                p = resolve_video(q.get("path", [""])[0])
                idx = int(q.get("i", ["1"])[0])
                if str(q.get("thumb", ["0"])[0]) in ("1", "true"):
                    return self._send(200, source_thumb(p, idx), "image/jpeg")
                return self._send(200, source_frame(p, idx).read_bytes(), "image/png")
            if path == "/api/frame":
                p = resolve_video(q.get("path", [""])[0])
                idx = int(q.get("i", ["1"])[0])
                return self._send(200, matted_frame(p, idx, parse_opts(q)), "image/png")
            if path == "/api/thumb":
                p = resolve_video(q.get("path", [""])[0])
                idx = int(q.get("i", ["1"])[0])
                return self._send(200, thumb_frame(p, idx, parse_opts(q)), "image/png")
            if path == "/api/draft":
                return self._json(200, {"ok": True, **load_draft()})
            if path == "/api/model-status":
                return self._json(200, {"ok": True, **model_job_status()})
            if path == "/api/refine-status":
                p = resolve_video((q.get("path") or [""])[0])
                return self._json(200, {"ok": True, **refine_status(p, parse_opts(q))})
            if path == "/api/export-files":
                # 导出目录浏览：给页面「导出后直接看」用
                folder = (ROOT / (q.get("dir", [""])[0])).resolve()
                if not folder.is_dir() or not folder.is_relative_to(EXPORT_ROOT.resolve()):
                    return self._json(404, {"ok": False, "error": "目录不存在"})
                files = []
                for f in sorted(folder.rglob("*")):
                    if f.is_file():
                        files.append({"path": rel(f), "kb": round(f.stat().st_size / 1024, 1)})
                return self._json(200, {"ok": True, "dir": rel(folder), "files": files})
            if path == "/api/export-file":
                # 读导出目录里的单个文件（preview.png / durations.json …）
                folder = (ROOT / (q.get("dir", [""])[0])).resolve()
                name = (q.get("name", [""])[0]).strip()
                if not folder.is_dir() or not folder.is_relative_to(EXPORT_ROOT.resolve()):
                    return self._send(404, b"not found")
                target = (folder / name).resolve()
                if not target.is_file() or not target.is_relative_to(folder):
                    return self._send(404, b"not found")
                ctype = {".png": "image/png", ".json": "application/json; charset=utf-8",
                         ".jpg": "image/jpeg"}.get(target.suffix.lower(),
                                                   "application/octet-stream")
                return self._send(200, target.read_bytes(), ctype)
            return self._send(404, b"not found")
        except ValueError as exc:
            return self._err(exc, 400)
        except Exception as exc:  # noqa: BLE001
            return self._err(exc, 500)

    def _send_video(self, p: Path):
        """带 Range 的视频响应 —— 没有它浏览器进度条拖不动，逐帧对齐会很别扭。"""
        size = p.stat().st_size
        rng = self.headers.get("Range")
        ctype = {".mp4": "video/mp4", ".webm": "video/webm",
                 ".mov": "video/quicktime", ".m4v": "video/mp4"}.get(
            p.suffix.lower(), "application/octet-stream")
        if not rng:
            return self._send(200, p.read_bytes(), ctype,
                              {"Accept-Ranges": "bytes"})
        m = re.match(r"bytes=(\d*)-(\d*)", rng)
        if not m:
            return self._send(416, b"bad range", extra={"Content-Range": f"bytes */{size}"})
        start = int(m.group(1)) if m.group(1) else 0
        end = int(m.group(2)) if m.group(2) else size - 1
        end = min(end, size - 1)
        if start > end:
            return self._send(416, b"bad range", extra={"Content-Range": f"bytes */{size}"})
        with p.open("rb") as fh:
            fh.seek(start)
            chunk = fh.read(end - start + 1)
        self.send_response(206)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(chunk)))
        self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        try:
            self.wfile.write(chunk)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass

    # ---------- POST ----------
    def do_POST(self):  # noqa: N802
        if not bench_auth.gate(self, GUARD):
            return
        path = unquote(urlparse(self.path).path)
        try:
            if path == "/api/draft":
                return self._json(200, save_draft(self._body()))
            if path == "/api/draft/clear":
                return self._json(200, clear_draft())
            if path == "/api/export":
                return self._json(200, {"ok": True, **export_keep(self._body())})
            if path == "/api/send-to-sheet":
                # 导出完「导入帧表工作台」：确认目录在 kframes/ 下、
                # 8778 没开就拉起，然后把带 ?import= 的地址给前端去打开。
                body = self._body()
                return self._json(200, send_to_sheet(body.get("out") or ""))
            if path == "/api/strip":
                body = self._body()
                p = resolve_video((body.get("video") or "").strip())
                opts = parse_opts({k: [v] for k, v in (body.get("opts") or {}).items()})
                idxs = [int(x) for x in (body.get("frames") or [])][:MAX_KEEP]
                cols = int(body.get("cols") or 0)
                return self._send(200, make_strip(p, opts, idxs, per_row=cols), "image/png")
            if path == "/api/model-job":
                # 页面点「模型精修」时把整片排进队列，之后轮询 /api/model-status
                body = self._body()
                p = resolve_video((body.get("video") or "").strip())
                info = video_info(p)
                frames = body.get("frames")
                if frames:
                    idxs = [int(x) for x in frames]
                else:
                    idxs = list(range(1, info["frames"] + 1))
                opts = parse_opts({k: [v] for k, v in (body.get("opts") or {}).items()})
                return self._json(200, queue_model_job(p, idxs, opts))
            if path == "/api/frame-render":
                # 带手动修补笔画的整帧渲染。
                # 走 POST 而不是 GET：拖一笔就几十个坐标点，几笔就把 URL 顶到
                # 上千字符，塞查询串既有长度上限也不好调试。
                body = self._body()
                p = resolve_video((body.get("video") or "").strip())
                idx = int(body.get("frame") or 1)
                raw_opts = body.get("opts") or {}
                params = {k: [v] for k, v in raw_opts.items() if v is not None}
                opts = parse_opts(params)
                edits = body.get("edits")
                opts["edits"] = edits if isinstance(edits, list) else []
                return self._send(200, matted_frame(p, idx, opts), "image/png")
            return self._send(404, b"not found")
        except ValueError as exc:
            return self._err(exc, 400)
        except Exception as exc:  # noqa: BLE001
            return self._err(exc, 500)


class BenchServer(ThreadingHTTPServer):
    # Windows 上必须关掉 SO_REUSEADDR：否则两个进程能绑同一端口，
    # 请求随机分发，静默跑旧代码。
    #
    # **但 Linux 上恰恰相反**：Linux 的 SO_REUSEADDR 只允许绑
    # TIME_WAIT 状态的端口，不会让两个活进程同时监听；它解决的是
    # 「刚重启时旧连接还在 TIME_WAIT，新进程 bind 失败」。
    # 关掉它反而让 systemd 重启时频繁撞上
    # "Address already in use" 而无限 restart 循环（实测）。
    # 所以按平台区分。
    allow_reuse_address = (os.name != "nt")
    # 端口独占：防止同一端口被两个进程同时监听（Linux 专属开关）
    allow_reuse_port = False


def create_server(port=8779, host="127.0.0.1"):
    EXPORT_ROOT.mkdir(parents=True, exist_ok=True)
    return BenchServer((host, port), Handler)


def main():
    global GUARD
    port = 8779
    if "--port" in sys.argv:
        port = int(sys.argv[sys.argv.index("--port") + 1])
    host = "127.0.0.1"
    if "--host" in sys.argv:
        host = sys.argv[sys.argv.index("--host") + 1]
    key = sys.argv[sys.argv.index("--access-key") + 1] if "--access-key" in sys.argv else ""
    allow = sys.argv[sys.argv.index("--allow-ip") + 1] if "--allow-ip" in sys.argv else ""
    GUARD = bench_auth.from_env(key, [x for x in allow.split(",") if x],
                                required=False)
    srv = create_server(port, host)
    print(f"video k-frame workbench: http://{host}:{port}/", flush=True)
    print(f"export dir: {EXPORT_ROOT}", flush=True)
    print(f"ffmpeg: {FFMPEG or 'MISSING (pip install imageio-ffmpeg)'}", flush=True)
    print(f"access: ip={'locked' if GUARD.ip_locked else 'open'}"
          f" | key={'required' if GUARD.key_locked else 'open'}", flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
