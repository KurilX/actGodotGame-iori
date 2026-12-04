"""加 play_sfx 成功调用日志。"""
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
p = "src/systems/audio_manager.gd"
s = open(p, encoding="utf-8").read()
print("SKIPPED present:", "SKIPPED" in s)
old2 = """\t# 找一个空闲播放器（最久没在响的也行，简化为第一个 !playing）
\tfor p in _sfx_players:
\t\tif not p.playing:"""
new2 = """\tprint("audio: play_sfx ", key)
\t# 找一个空闲播放器（最久没在响的也行，简化为第一个 !playing）
\tfor p in _sfx_players:
\t\tif not p.playing:"""
if old2 in s:
    s = s.replace(old2, new2)
    open(p, "w", encoding="utf-8").write(s)
    print("success log added")
else:
    print("play_sfx block not found")
