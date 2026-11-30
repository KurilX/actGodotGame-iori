"""检查 export_presets.cfg 的音频相关配置。"""
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
s = open("export_presets.cfg", encoding="utf-8").read()
for line in s.splitlines():
    l = line.strip()
    if ("audio" in l.lower() or l.startswith("[preset")
            or l.startswith("[remap")):
        print(l)
