"""导出后给 build/index.js 打 Godot issue #119026 补丁：

Web 单线程导出下，运行时 AudioServer.add_bus（BGM/SFX 总线）会触发
JS 侧 Bus.addAt(-1) → Bus.move(N, -1) → splice(-2) 把总线数组错位，
Master 从 ctx.destination 断开 → 全程静音（桌面正常）。
Godot 4.8 已修（#119026），4.7.2 需要这个导出后补丁：
addAt 在 index===-1 时跳过 move。
"""
import re
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
p = sys.argv[1] if len(sys.argv) > 1 else "build/index.js"
s = open(p, encoding="utf-8").read()

# 已打补丁则跳过
if "PATCH_119026" in s:
    print("already patched")
    sys.exit(0)

old = "static addAt(index){const newBus=GodotAudio.Bus.create();if(index!==newBus.getId()){GodotAudio.Bus.move(newBus.getId(),index)}}"
new = ("static addAt(index){const newBus=GodotAudio.Bus.create();"
       "if(index!==-1&&index!==newBus.getId()){GodotAudio.Bus.move(newBus.getId(),index)}"
       "}/*PATCH_119026*/")
assert old in s, "addAt pattern not found"
s = s.replace(old, new)
open(p, "w", encoding="utf-8").write(s)
print("patched #119026 into build/index.js")
