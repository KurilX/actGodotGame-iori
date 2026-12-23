"""Smoke-test the live ArkGen service without emitting its configured key."""
import http.client
import ipaddress
import subprocess
from pathlib import Path


def main():
    pid = subprocess.check_output([
        "systemctl", "show", "actgame-bench@arkgen", "-p", "MainPID", "--value"
    ], text=True).strip()
    if not pid.isdecimal() or int(pid) < 2:
        raise SystemExit("ArkGen service process is not running.")
    key = b""
    allow = ""
    ip_filter = False
    for entry in Path(f"/proc/{pid}/environ").read_bytes().split(bytes([0])):
        name, _, value = entry.partition(b"=")
        if name == b"WORKBENCH_KEY":
            key = value.strip()
        elif name == b"WORKBENCH_ALLOW_IPS":
            allow = value.decode("utf-8").replace(";", ",")
        elif name == b"WORKBENCH_IP_FILTER":
            ip_filter = value.strip().lower() in (b"1", b"true", b"yes", b"on")
    if not key:
        raise SystemExit("ArkGen service has no configured access key.")
    def response_status(client_ip, access_key=None):
        headers = {"X-Forwarded-For": client_ip}
        if access_key is not None:
            headers["X-Access-Key"] = access_key
        conn = http.client.HTTPConnection("127.0.0.1", 8791, timeout=10)
        try:
            conn.request("GET", "/api/config", headers=headers)
            return conn.getresponse().status
        finally:
            conn.close()
    cases = [
        ("missing key", "127.0.0.1", None, 403),
        ("wrong key", "127.0.0.1", key + b"-invalid", 403),
        ("configured key", "127.0.0.1", key, 200),
    ]
    if not ip_filter:
        nets = [ipaddress.ip_network(v.strip(), strict=False) for v in allow.split(",")
                if v.strip() and valid_net(v)]
        outside = next((v for v in ("192.0.2.8", "198.51.100.8", "203.0.113.8", "2001:db8::8")
                        if not any(ipaddress.ip_address(v) in n for n in nets)), "203.0.113.8")
        cases += [
            ("outside IP with configured key", outside, key, 200),
            ("outside IP without key", outside, None, 403),
        ]
    for label, ip, candidate, wanted in cases:
        actual = response_status(ip, candidate)
        print(f"{label}: HTTP {actual} (expected {wanted})")
        if actual != wanted:
            raise SystemExit(1)


def valid_net(value):
    try:
        ipaddress.ip_network(value.strip(), strict=False)
        return True
    except ValueError:
        return False


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, http.client.HTTPException, subprocess.SubprocessError):
        raise SystemExit("ArkGen auth smoke check failed; no key was emitted.") from None
