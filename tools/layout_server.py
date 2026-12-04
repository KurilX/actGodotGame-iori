"""动画帧对齐工作台本地服务。

提供：编辑器页面、游戏帧图片、布局 JSON 的固定路径读写。

  GET  /                    编辑器页面（tools/frame_align_workbench.html）
  GET  /api/manifest        帧清单（按动画分组）
  GET  /frames/<name>.png   游戏帧图片（art/characters/ori/frames）
  GET  /api/layout          当前布局（docs/refs/ai/frame_layout.json）
  POST /api/save            写入布局到固定相对路径

用法：
    python tools/layout_server.py [--port 8777]
"""
import json
import re
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlparse

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
FRAMES = ROOT / "art/characters/ori/frames"
LAYOUT = ROOT / "docs/refs/ai/frame_layout.json"
EDITOR = ROOT / "tools/frame_align_workbench.html"

FRAME_RE = re.compile(r"^ori_([a-z0-9]+)_(\d+)\.png$")
ANIM_ORDER = [
    "idle", "run", "jump", "land", "dash", "gain",
    "atk1", "atk2", "atk3", "atk4", "heavy1", "heavy2", "heavy3",
]


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass

    def _send(self, code, body=b"", ctype="text/plain; charset=utf-8"):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    # ---------- GET ----------
    def do_GET(self):
        path = unquote(urlparse(self.path).path)
        if path in ("/", "/index.html"):
            if not EDITOR.exists():
                self._send(500, b"editor html missing")
                return
            self._send(200, EDITOR.read_bytes(), "text/html; charset=utf-8")
            return
        if path == "/api/manifest":
            self._send(200, json.dumps(self._manifest()).encode(),
                       "application/json; charset=utf-8")
            return
        if path == "/api/layout":
            if LAYOUT.exists():
                self._send(200, LAYOUT.read_bytes(), "application/json; charset=utf-8")
            else:
                self._send(200, b"{}", "application/json; charset=utf-8")
            return
        if path.startswith("/frames/"):
            name = path[len("/frames/"):]
            if "/" in name or not FRAME_RE.match(name):
                self._send(404, b"bad name")
                return
            p = FRAMES / name
            if not p.exists():
                self._send(404, b"not found")
                return
            self._send(200, p.read_bytes(), "image/png")
            return
        self._send(404, b"not found")

    # ---------- POST ----------
    def do_POST(self):
        path = unquote(urlparse(self.path).path)
        length = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(length) if length else b""
        if path == "/api/save":
            try:
                data = json.loads(body.decode("utf-8"))
            except Exception as exc:  # noqa: BLE001
                self._send(400, f"invalid json: {exc}".encode())
                return
            LAYOUT.parent.mkdir(parents=True, exist_ok=True)
            LAYOUT.write_text(
                json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8"
            )
            self._send(200,
                       json.dumps({"ok": True, "path": "docs/refs/ai/frame_layout.json",
                                   "bytes": LAYOUT.stat().st_size}).encode(),
                       "application/json; charset=utf-8")
            return
        self._send(404, b"not found")

    # ---------- helpers ----------
    def _manifest(self):
        anims = {}
        for p in sorted(FRAMES.glob("ori_*.png")):
            m = FRAME_RE.match(p.name)
            if not m:
                continue
            anim, idx = m.group(1), int(m.group(2))
            anims.setdefault(anim, set()).add(idx)
        ordered = {}
        for a in ANIM_ORDER:
            if a in anims:
                ordered[a] = sorted(anims[a])
        for a in sorted(anims):
            if a not in ordered:
                ordered[a] = sorted(anims[a])
        return {
            "animations": ordered,
            "layout_path": "docs/refs/ai/frame_layout.json",
        }


def main():
    port = 8777
    if "--port" in sys.argv:
        port = int(sys.argv[sys.argv.index("--port") + 1])
    # Windows: HTTPServer 默认 SO_REUSEADDR，两个进程能绑同一个端口，
    # 请求随机分发 —— 必须关掉，端口被占就直接失败。
    ThreadingHTTPServer.allow_reuse_address = False
    srv = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    print(f"layout workbench: http://127.0.0.1:{port}/", flush=True)
    print(f"layout file: {LAYOUT}", flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    main()
