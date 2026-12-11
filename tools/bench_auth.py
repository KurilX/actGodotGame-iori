"""工作台访问控制：IP 白名单 + 访问密钥。

只对「暴露到公网」的部署生效；本机 127.0.0.1 访问永远放行，免得自己还要输密钥。

两种凭据，任一通过即可（方便浏览器直接打开和脚本调用）：

  1. Cookie  dsh_key=<key>        —— 页面里输一次密钥换 cookie，之后自动带上
  2. 请求头  X-Access-Key: <key>  —— curl / 脚本用
  3. 查询串  ?key=<key>           —— 应急用（会留在访问日志里，不推荐）

白名单匹配的是**真实客户端 IP**，不是反代地址：
nginx 在前面时从 X-Forwarded-For 取第一个，否则用 socket 的 peer IP。

为什么要有这个模块：生图工作台会花真实 plan 额度，K 帧工作台会跑几毛钱
CPU 分钟的模型。放到公网上不设门，等于把钱包挂在门口。
"""
from __future__ import annotations

import hmac
import ipaddress
import json
import os
from http.cookies import SimpleCookie

COOKIE_NAME = "dsh_key"
HEADER_NAME = "X-Access-Key"

# 这些 IP 永远放行：本机回环 + 局域网互相调
ALWAYS_ALLOW = ("127.0.0.1", "::1")


class Guard:
    """一个工作台的访问门卫。

    key:     访问密钥；空串表示不校验密钥
    allow:   允许的 IP/CIDR 列表；空列表表示不限制 IP
    trusted_proxies: 只有来自这些地址的请求才采信 X-Forwarded-For
                     （否则任何人都能伪造头绕过白名单）
    """

    def __init__(self, key: str = "", allow=None, trusted_proxies=None):
        self.key = (key or "").strip()
        self.allow_nets = []
        for item in (allow or []):
            item = str(item).strip()
            if not item:
                continue
            try:
                self.allow_nets.append(ipaddress.ip_network(item, strict=False))
            except ValueError:
                print(f"[auth] 跳过非法 IP/CIDR: {item!r}", flush=True)
        self.trusted = set(trusted_proxies or ("127.0.0.1", "::1"))

    @property
    def ip_locked(self) -> bool:
        return bool(self.allow_nets)

    @property
    def key_locked(self) -> bool:
        return bool(self.key)

    @property
    def enabled(self) -> bool:
        return self.ip_locked or self.key_locked

    # ---------------- IP ----------------

    def client_ip(self, handler) -> str:
        """取真实客户端 IP。只有可信反代发来的 XFF 才采信。"""
        peer = handler.client_address[0] if handler.client_address else ""
        if peer in self.trusted:
            xff = handler.headers.get("X-Forwarded-For") or ""
            if xff:
                first = xff.split(",")[0].strip()
                if first:
                    return first
            real = handler.headers.get("X-Real-IP") or ""
            if real.strip():
                return real.strip()
        return peer

    def ip_allowed(self, ip: str) -> bool:
        if not self.allow_nets:
            return True
        if ip in ALWAYS_ALLOW:
            return True
        try:
            addr = ipaddress.ip_address(ip)
        except ValueError:
            return False
        return any(addr in net for net in self.allow_nets)

    # ---------------- key ----------------

    def key_from_request(self, handler) -> str:
        got = (handler.headers.get(HEADER_NAME) or "").strip()
        if got:
            return got
        raw = handler.headers.get("Cookie") or ""
        if raw:
            try:
                jar = SimpleCookie()
                jar.load(raw)
                if COOKIE_NAME in jar:
                    return jar[COOKIE_NAME].value.strip()
            except Exception:  # noqa: BLE001
                pass
        q = handler.path.split("?", 1)
        if len(q) == 2:
            for part in q[1].split("&"):
                if part.startswith("key="):
                    from urllib.parse import unquote_plus
                    return unquote_plus(part[4:]).strip()
        return ""

    def key_ok(self, handler) -> bool:
        if not self.key:
            return True
        got = self.key_from_request(handler)
        # 定长比较，别让时序差泄露密钥前缀
        return bool(got) and hmac.compare_digest(got, self.key)

    # ---------------- 统一入口 ----------------

    def check(self, handler) -> tuple[bool, str]:
        """返回 (是否放行, 原因)。原因用于 403 页面和日志。"""
        if not self.enabled:
            return True, "open"
        ip = self.client_ip(handler)
        if not self.ip_allowed(ip):
            return False, f"IP 不在白名单：{ip}"
        if not self.key_ok(handler):
            return False, "访问密钥不正确"
        return True, "ok"


def from_env(default_key: str = "", default_allow=None,
             required: bool = True) -> Guard:
    """从环境变量构造：WORKBENCH_KEY / WORKBENCH_ALLOW_IPS / WORKBENCH_AUTH。

    策略（2026-12-11 用户拍板）：**只有花钱包的台要门**。

      · arkgen（火山方舟生图，花真实 plan 额度）→ required=True，读
        WORKBENCH_KEY / WORKBENCH_ALLOW_IPS 上锁；
      · hub / kframe / sheet / align → required=False，**不看**这两个变量，
        一律空 Guard 全开。它们不烧钱，锁了只会让鱼片每次打开都弹框。

    其余变量语义不变：
      · WORKBENCH_AUTH=0 显式全开（本机调试逃生门）；=1 强制上锁
        （即使 required=False，只要配了凭据也锁）。
      · 没配任何凭据时锁不出东西，返回空 Guard。
    """
    raw = os.environ.get("WORKBENCH_AUTH")
    auth_on = None
    if raw is not None:
        auth_on = raw.strip().lower() not in ("", "0", "false", "no", "off")
        if not auth_on:
            return Guard()      # 显式全开
    # 没显式要求上锁、且这台本来就不需要门 → 全开
    if auth_on is not True and not required:
        return Guard()

    key = (os.environ.get("WORKBENCH_KEY") or default_key or "").strip()
    allow_raw = os.environ.get("WORKBENCH_ALLOW_IPS")
    if allow_raw is None:
        allow = list(default_allow or [])
    else:
        allow = [x for x in allow_raw.replace(";", ",").split(",") if x.strip()]
    if not key and not allow:
        # 没配任何凭据：锁不出东西来，只能全开（打日志胜过假安全）
        print("[auth] 要求上锁但没有 WORKBENCH_KEY / WORKBENCH_ALLOW_IPS，"
              "本次不设防", flush=True)
        return Guard()
    return Guard(key=key, allow=allow)


# ---------------------------------------------------------------- 接入辅助
# 各工作台的 Handler 只需在 do_GET/do_POST 开头加一行：
#     if not bench_auth.gate(self, GUARD): return

AUTH_PATH = "/__auth"

# 允许跨域访问 API 的来源。
#   · GitHub Pages 版页面（https）要打到服务器的隧道（https），属跨域
#   · 服务器版是同源，不需要
# 用环境变量 WORKBENCH_CORS_ORIGINS 覆盖（逗号分隔）。
DEFAULT_CORS_ORIGINS = (
    "https://kurilx.github.io",
)


def cors_origins() -> tuple[str, ...]:
    raw = os.environ.get("WORKBENCH_CORS_ORIGINS")
    if raw is None:
        return DEFAULT_CORS_ORIGINS
    return tuple(x.strip().rstrip("/") for x in raw.split(",") if x.strip())


def preflight(handler) -> bool:
    """处理 CORS：OPTIONS 预检直接答 204，普通请求给响应加放行头。

    返回 True 表示这次请求已经被处理完（调用方应直接 return）。

    实现上把 CORS 头挂在 handler.end_headers 上：这样不用改各工作台自己的
    _send/_json，一行调用即可全覆盖。send_header 必须在 end_headers 之前
    调用，这个包装正好卡在那一步。
    """
    origin = (handler.headers.get("Origin") or "").rstrip("/")
    allowed = cors_origins()
    echo = origin and origin in allowed

    if echo:
        hdrs = {
            "Access-Control-Allow-Origin": origin,
            # 前端用 credentials:'include'（为了让 /__auth 的 Set-Cookie 生效），
            # 浏览器就要求响应里必须显式写 true，且 Allow-Origin 不能是 *。
            # 我们回显的是精确 origin（上面已校验在允许列表里），所以是安全的。
            "Access-Control-Allow-Credentials": "true",
            "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
            "Access-Control-Allow-Headers":
                "Content-Type, X-Access-Key, X-Requested-With",
            "Access-Control-Max-Age": "86400",
            "Vary": "Origin",
        }
        if getattr(handler, "_cors_wrapped", False) is False:
            orig = handler.end_headers

            def wrapped():
                for k, v in hdrs.items():
                    handler.send_header(k, v)
                orig()

            handler.end_headers = wrapped
            handler._cors_wrapped = True

    if (handler.command or "").upper() == "OPTIONS":
        # 预检：不碰业务逻辑，直接放行
        handler.send_response(204)
        handler.send_header("Content-Length", "0")
        handler.end_headers()
        return True
    return False


def _unlock_page(reason: str, locked_ip: bool, locked_key: bool, here: str) -> bytes:
    """密钥输入页。放在最小化，不依赖任何外部资源。"""
    ip_hint = ("<p class='warn'>你的 IP 不在白名单里，输密钥也没用 —— "
               "请让管理员把当前出口 IP 加进 WORKBENCH_ALLOW_IPS。</p>"
               if locked_ip else "")
    key_form = f"""
    <form method="get" action="{AUTH_PATH}">
      <input type="hidden" name="next" value="{here}">
      <label>访问密钥<input name="key" type="password" autofocus
        autocomplete="current-password" placeholder="粘贴管理员给你的 key"></label>
      <button type="submit">进入</button>
      <span id="msg"></span>
    </form>""" if locked_key else ""
    html = f"""<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">
<title>需要授权</title><meta name="viewport" content="width=device-width,initial-scale=1">
<style>
 body{{margin:0;min-height:100vh;display:flex;align-items:center;justify-content:center;
   background:#111315;color:#e8e8e5;font:14px/1.6 "Segoe UI","Microsoft YaHei",sans-serif;
   padding:24px;box-sizing:border-box}}
 .box{{width:100%;max-width:420px;background:#16181b;border:1px solid #33383f;
   border-radius:4px;padding:26px 24px}}
 h1{{font-size:16px;margin:0 0 6px;font-weight:600}}
 .sub{{font-size:11.5px;color:#63686f;font-family:ui-monospace,Consolas,monospace;
   margin-bottom:18px;word-break:break-all}}
 .warn{{font-size:12px;color:#c9884f;background:#1d1712;border:1px solid #3b2f22;
   padding:8px 10px;border-radius:2px;margin:0 0 14px}}
 label{{display:block;font-size:11.5px;color:#8d9299;margin-bottom:14px}}
 input{{display:block;width:100%;box-sizing:border-box;margin-top:6px;padding:8px 10px;
   background:#0b0c0e;border:1px solid #33383f;border-radius:2px;color:#e8e8e5;
   font:13px ui-monospace,Consolas,monospace}}
 input:focus{{outline:none;border-color:#c4603f}}
 button{{width:100%;padding:9px;background:#c4603f;border:1px solid #c4603f;
   border-radius:2px;color:#fff;font:inherit;font-weight:600;cursor:pointer}}
 button:hover{{background:#d46d4a}}
 #msg{{display:block;margin-top:10px;font-size:12px;color:#d06f6f}}
 .foot{{margin-top:16px;font-size:10.5px;color:#454b53;line-height:1.7}}
</style></head><body><div class="box">
  <h1>这个工作台需要授权</h1>
  <div class="sub">{reason}</div>
  {ip_hint}
  {key_form}
  <div class="foot">密钥由管理员设置（服务器上的 WORKBENCH_KEY）。
    输对一次会记住 7 天，之后同一浏览器直接进。</div>
</div></body></html>"""
    return html.encode("utf-8")


def _send_plain(handler, code: int, body: bytes, ctype: str):
    handler.send_response(code)
    handler.send_header("Content-Type", ctype)
    handler.send_header("Content-Length", str(len(body)))
    handler.send_header("Cache-Control", "no-store")
    handler.end_headers()
    try:
        handler.wfile.write(body)
    except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
        pass


def _safe_next(raw: str) -> str:
    """把 next 收敛成安全的站内路径，避免开放重定向。

    只放行以单个 / 开头的相对路径；//evil.com、/\\evil.com、http://x 全部退回 /。
    """
    s = (raw or "").strip()
    if not s.startswith("/"):
        return "/"
    if s.startswith("//") or s.startswith("/\\"):
        return "/"
    # 去掉控制字符，防止 CRLF 注入 Location 头
    s = "".join(ch for ch in s if ch >= " " and ch != "\x7f")
    return s or "/"


def gate(handler, guard: Guard) -> bool:
    """挡在业务逻辑前面。放行返回 True；否则自己写完响应并返回 False。

    **只挡 /api/***，静态页面一律放行。原因：

      · 页面本身不含任何秘密（就是 HTML/JS），挡它没有安全收益；
      · 反过来，挡了页面就没法执行 JS 弹「输入密钥」的框了 ——
        用户只会看到一个 403 白页，不知道为什么。

    所以 /api/* 走强校验，页面留白让前端自己去要密钥。
    浏览器直连（比如手动打开 /bench/kframe/）时，前端会带着
    localStorage 里的密钥重试；没有就弹框。

    /__auth 是给「不用 JS 的场景」留的兜底：GET 一次换 cookie。
    """
    from urllib.parse import parse_qs, quote, urlparse

    # CORS 先处理：OPTIONS 预检不能被鉴权挡掉，否则浏览器连头都发不出去
    if preflight(handler):
        return False

    parsed = urlparse(handler.path)

    # ---- 免检路径 ----
    if not parsed.path.startswith("/api/"):
        if parsed.path == AUTH_PATH:
            return _handle_auth(handler, guard, parsed)
        return True

    if not guard.enabled:
        return True

    ok, reason = guard.check(handler)
    if ok:
        return True

    body = json.dumps({"ok": False, "error": reason, "auth": True},
                      ensure_ascii=False).encode("utf-8")
    _send_plain(handler, 403, body, "application/json; charset=utf-8")
    return False


def _handle_auth(handler, guard: Guard, parsed) -> bool:
    """GET /__auth?key=...&next=/  ->  设 cookie 并跳回 next。

    给「不想用 JS 解锁」的场景兜底。正常页面走 localStorage + 请求头，
    不依赖这个端点。
    """
    from urllib.parse import parse_qs

    q = parse_qs(parsed.query)
    key = (q.get("key") or [""])[0].strip()
    nxt = _safe_next((q.get("next") or ["/"])[0])
    ip = guard.client_ip(handler)

    if not guard.ip_allowed(ip):
        _send_plain(handler, 403,
                    _unlock_page(f"IP 不在白名单：{ip}", True, guard.key_locked, nxt),
                    "text/html; charset=utf-8")
        return False

    if guard.key_locked and key and hmac.compare_digest(key, guard.key):
        handler.send_response(302)
        handler.send_header("Location", nxt)
        handler.send_header("Set-Cookie",
                            f"{COOKIE_NAME}={key}; Path=/; Max-Age=604800; "
                            "HttpOnly; SameSite=Lax")
        handler.send_header("Content-Length", "2")
        handler.end_headers()
        try:
            handler.wfile.write(b"ok")
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass
        return False

    _send_plain(handler, 401,
                _unlock_page("密钥不正确" if key else "需要访问密钥",
                             False, guard.key_locked, nxt),
                "text/html; charset=utf-8")
    return False

