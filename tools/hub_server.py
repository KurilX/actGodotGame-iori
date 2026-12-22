"""本地工作台导航中心：一览所有工作台、一键启动、健康检查。

工作台越加越多（帧对齐 / 帧表切帧 / 视频 K 帧 / Ark 生图），记端口和脚本名
本身就是负担。这里给一个固定入口，把它们收在一页上。

    GET  /                    导航页（tools/hub.html）
    GET  /api/benches         工作台清单 + 健康状态（会真的去 ping 每个端口）
    POST /api/start           启动指定工作台（不传 id 就全部启动）
    POST /api/stop            停止指定工作台
    GET  /api/bench?id=...    单个工作台详情（端口/脚本/日志尾部）

用法：
    python tools/hub_server.py [--port 8760]

设计取舍：
  · 健康检查就是发一个轻量 GET（每个工作台都有自己的 /api/* 端点），
    超时 2.5 秒算「无响应」。不做 TCP 探测 —— 端口开着但进程卡死也得能看出来。
  · 启动用 DETACHED_PROCESS，本体退出后子进程继续活着。
  · 只绑 127.0.0.1，不做鉴权：本机工具。
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
PAGE = ROOT / "tools" / "hub.html"
PYTHON = sys.executable
HEALTH_TIMEOUT = 2.5

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bench_auth  # noqa: E402

# hub 自己的鉴权：默认关（导航页不花钱，不需要密钥）。
# 但健康检查要探「设了密钥的工作台」（生图），所以另存一份内部密钥，
# 不管自己锁不锁都要能带上 —— 否则生图卡永远显示 403 异常。
GUARD = bench_auth.from_env(required=False)
INTERNAL_KEY = (os.environ.get("WORKBENCH_KEY") or "").strip()

# 公网模式（服务器部署）：卡片链接走 nginx 的 /bench/<id>/ 子路径，
# 而不是 127.0.0.1:端口 —— 后者在访问者浏览器里指向他自己的机器。
PUBLIC_MODE = os.environ.get("WORKBENCH_PUBLIC") == "1"

# 工作台登记表。加新工作台只改这里 —— 导航页、启动脚本、健康检查都读它。
# dir: 前端产物目录名（= nginx 的 /bench/<dir>/ 路径段）；省略时用 id。
BENCHES = [
    {
        "id": "video-kframe",
        "dir": "kframe",
        "name": "视频 K 帧",
        "port": 8779,
        "script": "video_kframe_server.py",
        "health": "/api/config",
        "tag": "逐帧挑帧 · 抠白底 · 暂存导出",
        "desc": "把 AI 生成的白底视频逐帧看完，挑衔接帧、抠背景、导成一整段素材序列。",
        "accent": True,
    },
    {
        "id": "ark-gen",
        "dir": "arkgen",
        "name": "Ark 生图",
        "port": 8791,
        "script": "ark_gen_server.py",
        "health": "/api/config",
        "tag": "参考图 + 提示词 → 生图 · 台账",
        "desc": "调火山方舟 AgentPlan 生图，参考图原图直传；每次调用记进台账，可回看、复用、入库。",
    },
    {
        "id": "sheet-studio",
        "dir": "sheet",
        "name": "帧表切帧",
        "port": 8778,
        "script": "sheet_studio_server.py",
        "health": "/api/layout",
        "tag": "规格表自动切帧 · 对位 · 帧时长",
        "desc": "一张多格规格表自动切成帧，逐帧调位置/缩放/停留时长，带播放预览。",
    },
    {
        "id": "frame-align",
        "dir": "align",
        "name": "帧对齐",
        "port": 8777,
        "script": "layout_server.py",
        "health": "/api/manifest",
        "tag": "手动把帧调到同一位置",
        "desc": "把抠好的动画帧手工对齐（只有位置/缩放），结果写固定路径给后续管线读。",
    },
]

# 运行中进程：id -> Popen。只对「本次 hub 启动的」有效，
# 别处启动的进程只能靠健康检查发现，不能在这里 stop（避免误杀别的会话）。
_PROCS: dict[str, subprocess.Popen] = {}
_PROCS_LOCK = threading.Lock()
_STARTED_AT: dict[str, float] = {}


def bench_by_id(bid: str) -> dict | None:
    return next((b for b in BENCHES if b["id"] == bid), None)


def port_alive(port: int) -> bool:
    import socket
    s = socket.socket()
    s.settimeout(0.35)
    try:
        return s.connect_ex(("127.0.0.1", port)) == 0
    finally:
        s.close()


def health_check(b: dict) -> dict:
    """真发一次 HTTP 请求 —— 端口开着但进程卡死也能发现。

    **必须直连 127.0.0.1 端口，并带上内部密钥**：
      · 不能走 /bench/<id>/ 对外路径 —— 那条路要过 nginx + 鉴权，
        hub 探自己没有密钥会稳定 403。
      · 即使直连端口，服务端开启了鉴权时也要带 key，否则同样 403。
        这里用 WORKBENCH_KEY（和外部访问同一把），命中后白名单里
        的 127.0.0.1 永远放行。
    """
    url = f"http://127.0.0.1:{b['port']}{b['health']}"
    headers = {}
    # 用内部密钥探活：有些工作台（生图）是设了密钥的，
    # hub 自己不需要密钥，但探它时必须带，否则永远 403 → 显示「异常」。
    if INTERNAL_KEY:
        headers[bench_auth.HEADER_NAME] = INTERNAL_KEY
    t0 = time.time()
    try:
        req = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(req, timeout=HEALTH_TIMEOUT) as r:
            body = r.read()
            dt = (time.time() - t0) * 1000
            result = json.loads(body)
            if not isinstance(result, dict) or (b["id"] == "frame-align" and not result.get("animations")):
                return {"state": "warn", "http": r.status, "error": "数据未就绪"}
            return {"state": "ok", "http": r.status, "ms": round(dt, 1),
                    "bytes": len(body), "checked": datetime.now().strftime("%H:%M:%S")}
    except urllib.error.HTTPError as exc:
        return {"state": "warn", "http": exc.code, "ms": round((time.time() - t0) * 1000, 1),
                "error": f"HTTP {exc.code}"}
    except Exception as exc:  # noqa: BLE001
        alive = port_alive(b["port"])
        return {"state": "down" if not alive else "hang",
                "ms": round((time.time() - t0) * 1000, 1),
                "error": ("端口不通" if not alive else f"端口在但无响应：{type(exc).__name__}")}


def pid_of(port: int) -> int | None:
    """从 netstat 抓监听该端口的 pid（不依赖 psutil）。"""
    try:
        out = subprocess.run(["netstat", "-ano", "-p", "TCP"],
                             capture_output=True, text=True, timeout=6,
                             encoding="utf-8", errors="replace").stdout
    except Exception:  # noqa: BLE001
        return None
    for line in out.splitlines():
        if f":{port} " not in line or "LISTENING" not in line.upper():
            continue
        parts = line.split()
        if parts and parts[-1].isdigit():
            return int(parts[-1])
    return None


def bench_status(b: dict, with_health=True) -> dict:
    item = {k: b[k] for k in ("id", "name", "port", "script", "tag", "desc")}
    item["accent"] = bool(b.get("accent"))
    # 页面上的跳转地址。
    #   · 本机跑：直连各端口 127.0.0.1:xxxx
    #   · 公网部署：用**相对路径** `<dir>/`
    #
    # 为什么必须相对而不是 "/bench/<dir>/"：
    #   服务器站的导航页在 /bench/，相对 kframe/ 正好是 /bench/kframe/；
    #   GitHub Pages 的导航页在 /<repo>/workbench/，相对 kframe/ 是
    #   /<repo>/workbench/kframe/。同一个字符串两种部署都对。
    #   早先写死 "/bench/<dir>/"，Pages 上会解析成 https://<user>.github.io/bench/…，
    #   直接 404（"There isn't a GitHub Pages site here"）。
    item["url"] = (f"{b.get('dir') or b['id']}/" if PUBLIC_MODE
                   else f"http://127.0.0.1:{b['port']}/")
    if with_health:
        item["health"] = health_check(b)
    item["pid"] = pid_of(b["port"])
    with _PROCS_LOCK:
        p = _PROCS.get(b["id"])
        item["ours"] = bool(p and p.poll() is None)
        started = _STARTED_AT.get(b["id"])
    if item["pid"]:
        item["uptime"] = _proc_uptime(item["pid"])
    elif started:
        item["uptime"] = None
    item["script_exists"] = (ROOT / "tools" / b["script"]).is_file()
    return item


def _proc_uptime(pid: int) -> str | None:
    """进程启动到现在多久。用 wmic/PowerShell 都太慢，直接读 tasklist 拿不到，
    改用创建时间近似：/proc 在 Windows 上没有，退化成 netstat 无时间信息，
    所以这里用「本次 hub 记录的开始时间」或省略。"""
    return None


def all_status(with_health=True) -> dict:
    items = [bench_status(b, with_health) for b in BENCHES]
    up = sum(1 for i in items if i["health"]["state"] == "ok")
    return {
        "benches": items,
        "up": up,
        "total": len(items),
        "root": str(ROOT),
        "python": PYTHON,
        "checked": datetime.now().strftime("%H:%M:%S"),
    }


def start_one(b: dict) -> dict:
    if port_alive(b["port"]):
        return {"id": b["id"], "started": False, "reason": "already running"}
    script = ROOT / "tools" / b["script"]
    if not script.is_file():
        return {"id": b["id"], "started": False, "reason": f"脚本不存在：{script.name}"}
    log = ROOT / "tools" / f".{b['id']}.log"
    # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP：hub 退出后子进程存活
    flags = 0
    if os.name == "nt":
        flags = 0x00000008 | 0x00000200
    logf = open(log, "ab")
    p = subprocess.Popen(
        [PYTHON, "-X", "utf8", str(script), "--port", str(b["port"])],
        cwd=str(ROOT), stdout=logf, stderr=subprocess.STDOUT,
        creationflags=flags, close_fds=True,
    )
    with _PROCS_LOCK:
        _PROCS[b["id"]] = p
        _STARTED_AT[b["id"]] = time.time()
    return {"id": b["id"], "started": True, "pid": p.pid, "log": log.name}


def stop_one(b: dict) -> dict:
    """只停「本 hub 启动的」进程；别处启动的拒绝，避免误杀别人的会话。"""
    with _PROCS_LOCK:
        p = _PROCS.get(b["id"])
    if not p or p.poll() is not None:
        pid = pid_of(b["port"])
        if pid:
            return {"id": b["id"], "stopped": False,
                    "reason": f"这个工作台不是本页启动的（pid {pid}），请在命令行或启动脚本里停"}
        return {"id": b["id"], "stopped": False, "reason": "没在运行"}
    try:
        p.terminate()
        p.wait(timeout=6)
    except Exception:  # noqa: BLE001
        try:
            p.kill()
        except Exception:  # noqa: BLE001
            pass
    with _PROCS_LOCK:
        _PROCS.pop(b["id"], None)
        _STARTED_AT.pop(b["id"], None)
    return {"id": b["id"], "stopped": True}


# ---------------------------------------------------------------- HTTP

class Handler(BaseHTTPRequestHandler):
    server_version = "WorkbenchHub/1.0"

    def log_message(self, fmt, *args):
        pass

    def _send(self, code, body=b"", ctype="text/plain; charset=utf-8"):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass

    def _json(self, code, obj):
        self._send(code, json.dumps(obj, ensure_ascii=False).encode("utf-8"),
                   "application/json; charset=utf-8")

    def _body(self) -> dict:
        n = int(self.headers.get("Content-Length") or 0)
        if n <= 0:
            return {}
        try:
            return json.loads(self.rfile.read(n).decode("utf-8"))
        except Exception:  # noqa: BLE001
            return {}

    def do_OPTIONS(self):  # noqa: N802
        # 浏览器跨域预检。gate 内部已处理：放行头 + 204。
        if not bench_auth.gate(self, GUARD):
            return
        self.send_response(204)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_GET(self):  # noqa: N802
        # CORS 预检 + 跨域放行头。OPTIONS 会被这里直接答掉（204），不进业务分支。
        if not bench_auth.gate(self, GUARD):
            return
        u = urlparse(unquote(self.path))
        path, q = u.path, parse_qs(u.query)
        if path in ("/", "/index.html"):
            if not PAGE.exists():
                return self._send(500, b"hub page missing")
            return self._send(200, PAGE.read_bytes(), "text/html; charset=utf-8")
        if path == "/api/benches":
            # 默认带健康检查；?fast=1 只报端口状态（页面首屏先出骨架）
            fast = str(q.get("fast", ["0"])[0]) in ("1", "true")
            if fast:
                items = []
                for b in BENCHES:
                    it = bench_status(b, with_health=False)
                    it["health"] = {"state": "ok" if port_alive(b["port"]) else "down"}
                    items.append(it)
                up = sum(1 for i in items if i["health"]["state"] == "ok")
                return self._json(200, {"benches": items, "up": up,
                                        "total": len(items), "checked": "…"})
            return self._json(200, all_status())
        if path == "/api/bench":
            b = bench_by_id(str(q.get("id", [""])[0]))
            if not b:
                return self._json(404, {"ok": False, "error": "没有这个工作台"})
            return self._json(200, {"ok": True, **bench_status(b)})
        return self._send(404, b"not found")

    def do_POST(self):  # noqa: N802
        if not bench_auth.gate(self, GUARD):
            return
        path = unquote(urlparse(self.path).path)
        payload = self._body()
        target = (payload.get("id") or "").strip()
        if path == "/api/start":
            if target:
                b = bench_by_id(target)
                if not b:
                    return self._json(404, {"ok": False, "error": "没有这个工作台"})
                res = [start_one(b)]
            else:
                res = [start_one(b) for b in BENCHES]
            return self._json(200, {"ok": True, "results": res})
        if path == "/api/stop":
            if target:
                b = bench_by_id(target)
                if not b:
                    return self._json(404, {"ok": False, "error": "没有这个工作台"})
                return self._json(200, {"ok": True, "results": [stop_one(b)]})
            return self._json(400, {"ok": False, "error": "停止要指定 id"})
        if path == "/api/start-all":
            # 兼容启动脚本里的「一键全启」语义
            return self._json(200, {"ok": True, "results": [start_one(b) for b in BENCHES]})
        return self._send(404, b"not found")


class SilentBindServer(ThreadingHTTPServer):
    # Windows 上关掉 SO_REUSEADDR：否则两个进程能绑同一端口，请求随机分发，
    # 静默跑旧代码。
    # Linux 上必须**保持开启**：它的 SO_REUSEADDR 只允许绑 TIME_WAIT 端口，
    # 不会让两个活进程共存；关掉反而让 systemd 重启频繁撞
    # "Address already in use" 无限 restart 循环（实测）。按平台区分。
    allow_reuse_address = (os.name != "nt")
    allow_reuse_port = False


def create_server(port=8760, host="127.0.0.1"):
    return SilentBindServer((host, port), Handler)


def _arg(name, default=None):
    if name in sys.argv:
        i = sys.argv.index(name)
        if i + 1 < len(sys.argv):
            return sys.argv[i + 1]
    return default


def main():
    global GUARD, INTERNAL_KEY
    port = int(_arg("--port", 8760))
    host = _arg("--host", "127.0.0.1")
    GUARD = bench_auth.from_env(_arg("--access-key", "") or "",
                                [x for x in (_arg("--allow-ip", "") or "").split(",") if x],
                                required=False)
    INTERNAL_KEY = (os.environ.get("WORKBENCH_KEY")
                    or _arg("--access-key", "") or "").strip()
    srv = create_server(port, host)
    print(f"workbench hub: http://{host}:{port}/", flush=True)
    print(f"root: {ROOT}", flush=True)
    print(f"access: ip={'locked ' + str(', '.join(str(n) for n in GUARD.allow_nets)) if GUARD.ip_locked else 'open'}"
          f" | key={'required' if GUARD.key_locked else 'open'}", flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
