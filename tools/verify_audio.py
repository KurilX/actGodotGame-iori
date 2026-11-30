"""自动化音频验证（供 CI/本地复跑）：启动 build 服务 + 测真实输出电平。"""
import subprocess
import sys
import time

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

# 1. 打补丁（幂等）
r = subprocess.run([sys.executable, "-X", "utf8",
                    "tools/_patch_web_audio_119026.py"],
                   capture_output=True, text=True, encoding="utf-8")
print(r.stdout.strip())
if r.returncode != 0:
    print(r.stderr.strip())
    sys.exit(1)

# 2. 起本地服务
server = subprocess.Popen([sys.executable, "-m", "http.server", "8765",
                           "--directory", "build"],
                          stdout=subprocess.DEVNULL,
                          stderr=subprocess.DEVNULL)
time.sleep(1.5)

try:
    # 3. Playwright 测真实输出电平
    r = subprocess.run([sys.executable, "-X", "utf8",
                        "tools/_verify_audio_out.py"],
                       capture_output=True, text=True, encoding="utf-8",
                       timeout=180)
    print(r.stdout.strip())
    if r.stderr.strip():
        print(r.stderr.strip()[:400])
    ok = "AUDIO OUT" in r.stdout and "SFX AUDIBLE" in r.stdout
    print("AUDIO VERIFY:", "PASS" if ok else "FAIL")
    sys.exit(0 if ok else 1)
finally:
    server.terminate()
