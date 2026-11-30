"""检查导出 pck 是否包含音频文件。"""
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import os

pck = "build/index.pck"
print("pck exists:", os.path.exists(pck),
      os.path.getsize(pck) // 1024 // 1024, "MB")
data = open(pck, "rb").read()
for name in ("bgm_courtyard", "sfx_swing_light", "bgm_boss_ambient",
             "sfx_parry", "bgm_piano_a"):
    print(name, "in pck:", name.encode() in data)
# export_presets 过滤器
s = open("export_presets.cfg", encoding="utf-8").read()
for line in s.splitlines():
    if "include_filter" in line or "exclude_filter" in line:
        print(line.strip())
