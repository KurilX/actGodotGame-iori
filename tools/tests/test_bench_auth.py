# -*- coding: utf-8 -*-
"""Workbench key and optional IP-filter regressions."""
import os
import sys
import types
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import bench_auth  # noqa: E402


# ---------------------------------------------------------------- 假 handler
class FakeHandler:
    """最小化 BaseHTTPRequestHandler 替身，只喂 bench_auth 用得到的字段。"""

    def __init__(self, ip="203.0.113.7", headers=None, path="/api/x"):
        self.client_address = (ip, 12345)
        self.command = "GET"
        self.headers = types.SimpleNamespace(**{k.upper().replace("-", "_"): v
                                                for k, v in (headers or {}).items()})
        # SimpleCookie 读 header 用 .get()，SimpleNamespace 没有，补一个
        self.headers.get = lambda name, default=None: getattr(
            self.headers, name.upper().replace("-", "_"), default)
        self.path = path


# ---------------------------------------------------------------- Guard 语义
class TestGuard:
    def test_empty_guard_is_open(self):
        g = bench_auth.Guard()
        assert not g.enabled
        ok, why = g.check(FakeHandler())
        assert ok and why == "open"

    def test_key_lock_blocks_wrong_key(self):
        g = bench_auth.Guard(key="s3cret")
        ok, why = g.check(FakeHandler(headers={"X-Access-Key": "wrong"}))
        assert not ok and "密钥" in why

    def test_key_header_ok(self):
        g = bench_auth.Guard(key="s3cret")
        ok, _ = g.check(FakeHandler(headers={"X-Access-Key": "s3cret"}))
        assert ok

    def test_key_via_query(self):
        """/api/*?key= —— <img>/<video>/sendBeacon 带不了头的应急通道。"""
        g = bench_auth.Guard(key="s3cret")
        ok, _ = g.check(FakeHandler(path="/api/frame?i=1&key=s3cret"))
        assert ok

    def test_key_query_wrong(self):
        g = bench_auth.Guard(key="s3cret")
        ok, why = g.check(FakeHandler(path="/api/frame?key=nope"))
        assert not ok and "密钥" in why

    def test_key_query_url_encoded(self):
        g = bench_auth.Guard(key="a+b/c")   # 特殊字符要 unquote_plus
        ok, _ = g.check(FakeHandler(path="/api/thumb?path=x&key=a%2Bb%2Fc"))
        assert ok

    def test_loopback_always_allowed_by_ip(self):
        g = bench_auth.Guard(allow=["10.0.0.0/8"])
        ok, _ = g.check(FakeHandler(ip="127.0.0.1"))
        assert ok

    def test_ip_whitelist_blocks_other(self):
        g = bench_auth.Guard(allow=["10.0.0.0/8"])
        ok, why = g.check(FakeHandler(ip="203.0.113.7"))
        assert not ok and "IP" in why

    def test_ip_whitelist_allows_member(self):
        g = bench_auth.Guard(allow=["203.0.113.0/24"])
        ok, _ = g.check(FakeHandler(ip="203.0.113.7"))
        assert ok

    def test_key_or_ip_both_needed_when_both_set(self):
        """双保险都配时两个都要过。"""
        g = bench_auth.Guard(key="s3cret", allow=["203.0.113.0/24"])
        ok, _ = g.check(FakeHandler(ip="203.0.113.7", headers={"X-Access-Key": "s3cret"}))
        assert ok
        ok, _ = g.check(FakeHandler(ip="8.8.8.8", headers={"X-Access-Key": "s3cret"}))
        assert not ok

    def test_xff_only_trusted_from_proxy(self):
        g = bench_auth.Guard(allow=["203.0.113.0/24"], trusted_proxies=("10.0.0.1",))
        # 来自不可信地址的 XFF 不采信：按 peer 判
        ok, _ = g.check(FakeHandler(ip="8.8.8.8",
                                    headers={"X-Forwarded-For": "203.0.113.7"}))
        assert not ok
        # 来自可信反代的 XFF 才采信
        ok, _ = g.check(FakeHandler(ip="10.0.0.1",
                                    headers={"X-Forwarded-For": "203.0.113.7"}))
        assert ok


# ---------------------------------------------------------------- from_env
class TestFromEnv:
    """核心回归：配了钥匙/白名单就锁，不管 required；什么都没配才全开。"""

    @pytest.fixture(autouse=True)
    def _clean_env(self, monkeypatch):
        for name in ("WORKBENCH_KEY", "WORKBENCH_ALLOW_IPS", "WORKBENCH_AUTH",
                     "WORKBENCH_IP_FILTER", "WORKBENCH_PUBLIC"):
            monkeypatch.delenv(name, raising=False)

    def test_required_true_locks_with_key(self):
        """arkgen 走这条：required=True 读到密钥就上锁。"""
        mp = pytest.MonkeyPatch()
        mp.setenv("WORKBENCH_KEY", "s3cret")
        g = bench_auth.from_env(required=True)
        assert g.enabled and g.key_locked
        ok, _ = g.check(FakeHandler())
        assert not ok
        mp.undo()

    def test_key_only_by_default_with_saved_list(self, monkeypatch):
        monkeypatch.setenv("WORKBENCH_KEY", "example-key")
        monkeypatch.setenv("WORKBENCH_ALLOW_IPS", "192.0.2.0/24")
        g = bench_auth.from_env()
        assert len(g.allow_nets) == 1 and not g.ip_locked
        h = FakeHandler(ip="203.0.113.7", headers={"X-Access-Key": "example-key"})
        assert g.check(h)[0]
        for key in ("", "wrong", "错误"):
            h = FakeHandler(ip="203.0.113.7", headers={"X-Access-Key": key})
            allowed, reason = g.check(h)
            assert not allowed and "密钥" in reason

    def test_explicit_ip_filter_restores_double_check(self, monkeypatch):
        monkeypatch.setenv("WORKBENCH_IP_FILTER", "1")
        monkeypatch.setenv("WORKBENCH_KEY", "example-key")
        monkeypatch.setenv("WORKBENCH_ALLOW_IPS", "203.0.113.0/24")
        g = bench_auth.from_env()
        header = {"X-Access-Key": "example-key"}
        assert g.ip_locked and g.key_locked
        assert g.check(FakeHandler(ip="203.0.113.7", headers=header))[0]
        assert not g.check(FakeHandler(ip="203.0.113.7"))[0]
        assert not g.check(FakeHandler(ip="192.0.2.8", headers=header))[0]

    def test_public_fails_closed_without_key(self, monkeypatch):
        monkeypatch.setenv("WORKBENCH_PUBLIC", "1")
        monkeypatch.setenv("WORKBENCH_AUTH", "0")
        monkeypatch.setenv("WORKBENCH_ALLOW_IPS", "203.0.113.0/24")
        g = bench_auth.from_env()
        assert g.key_locked and not g.ip_locked
        assert not g.check(FakeHandler())[0]
        assert not g.check(FakeHandler(headers={"X-Access-Key": "anything"}))[0]
        assert not bench_auth.from_env(required=False).enabled

    def test_required_false_ignores_credentials(self):
        """用户 2026-12-11 拍板：hub/kframe/sheet/align 不烧钱，不设门。

        即使 bench.env 里配了 WORKBENCH_KEY，required=False 的进程也不读，
        一律空 Guard —— 否则每打开一个工作台都弹密钥框。
        """
        mp = pytest.MonkeyPatch()
        mp.setenv("WORKBENCH_KEY", "s3cret")
        mp.setenv("WORKBENCH_ALLOW_IPS", "203.0.113.0/24")
        g = bench_auth.from_env(required=False)
        assert not g.enabled
        ok, why = g.check(FakeHandler())
        assert ok and why == "open"
        mp.undo()

    def test_nothing_configured_is_open(self):
        assert not bench_auth.from_env(required=True).enabled
        assert not bench_auth.from_env(required=False).enabled

    def test_auth_0_is_explicit_escape_hatch(self):
        mp = pytest.MonkeyPatch()
        mp.setenv("WORKBENCH_KEY", "s3cret")
        mp.setenv("WORKBENCH_AUTH", "0")
        assert not bench_auth.from_env(required=True).enabled
        assert not bench_auth.from_env(required=False).enabled
        mp.undo()

    def test_auth_0_with_no_credentials_still_open(self):
        mp = pytest.MonkeyPatch()
        mp.setenv("WORKBENCH_AUTH", "0")
        assert not bench_auth.from_env(required=True).enabled
        mp.undo()

    def test_auth_1_overrides_required_false(self):
        """显式 WORKBENCH_AUTH=1 可以把不需要门的台也锁上（应急用）。"""
        mp = pytest.MonkeyPatch()
        mp.setenv("WORKBENCH_KEY", "s3cret")
        mp.setenv("WORKBENCH_AUTH", "1")
        assert bench_auth.from_env(required=False).enabled
        mp.undo()

    def test_auth_1_without_credentials_cannot_lock(self):
        """没钥匙锁个空气：AUTH=1 也只能给空 Guard（打日志胜过假安全）。"""
        mp = pytest.MonkeyPatch()
        mp.setenv("WORKBENCH_AUTH", "1")
        assert not bench_auth.from_env(required=True).enabled
        mp.undo()

    def test_default_key_fallback(self):
        g = bench_auth.from_env(default_key="fallback", required=True)
        assert g.enabled and g.key == "fallback"

    def test_default_key_not_used_when_not_required(self):
        g = bench_auth.from_env(default_key="fallback", required=False)
        assert not g.enabled

    def test_allow_list_semicolon_and_spaces(self):
        mp = pytest.MonkeyPatch()
        mp.setenv("WORKBENCH_ALLOW_IPS", "10.0.0.1; 10.0.0.2,10.0.0.3")
        g = bench_auth.from_env(required=True)
        assert len(g.allow_nets) == 3
        mp.undo()


# ---------------------------------------------------------------- gate()
class TestGate:
    """gate() 只挡 /api/*，静态页面放行 —— 用最小假 handler 走一遍。"""

    def _run(self, guard, path, headers=None):
        sent = {}

        h = FakeHandler(headers=headers)
        h.path = path
        h.send_response = lambda code: sent.setdefault("code", code)
        h.send_header = lambda *a, **k: None
        h.end_headers = lambda: None
        h.wfile = types.SimpleNamespace(write=lambda b: None)
        ok = bench_auth.gate(h, guard)
        return ok, sent.get("code")

    def test_api_blocked_without_key(self):
        g = bench_auth.Guard(key="s3cret")
        ok, code = self._run(g, "/api/config")
        assert not ok and code == 403

    def test_api_blocked_body_has_auth_flag(self):
        """前端靠 403 + {auth:true} 弹解锁框，这个标记不能丢。"""
        import json as _json
        g = bench_auth.Guard(key="s3cret")
        payload = {}

        h = FakeHandler()
        h.path = "/api/config"
        captured = []

        def fake_send(handler_, code, body, ctype=""):
            captured.append((code, body))

        monkeypatch = pytest.MonkeyPatch()
        monkeypatch.setattr(bench_auth, "_send_plain", fake_send)
        ok = bench_auth.gate(h, g)
        monkeypatch.undo()
        assert not ok
        code, body = captured[0]
        assert code == 403
        payload = _json.loads(body)
        assert payload["auth"] is True and "密钥" in payload["error"]

    def test_api_allowed_with_key(self):
        g = bench_auth.Guard(key="s3cret")
        ok, code = self._run(g, "/api/config", headers={"X-Access-Key": "s3cret"})
        assert ok and code is None

    def test_static_page_open(self):
        g = bench_auth.Guard(key="s3cret")
        ok, code = self._run(g, "/index.html")
        assert ok and code is None

    def test_root_open(self):
        g = bench_auth.Guard(key="s3cret")
        ok, _ = self._run(g, "/")
        assert ok

    def test_disabled_guard_api_open(self):
        g = bench_auth.Guard()          # 本机开发：全开
        ok, _ = self._run(g, "/api/config")
        assert ok
