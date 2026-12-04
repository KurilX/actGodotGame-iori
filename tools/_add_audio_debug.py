"""给 audio_manager 加载路径加调试打印（定位 Web 静音）。"""
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
p = "src/systems/audio_manager.gd"
s = open(p, encoding="utf-8").read()
old = """\tfor key in SFX:
\t\tif ResourceLoader.exists(SFX[key]):
\t\t\t_sfx_streams[key] = load(SFX[key])
\tfor key in BGM:
\t\tif ResourceLoader.exists(BGM[key]):
\t\t\t_bgm_streams[key] = load(BGM[key])"""
new = """\tfor key in SFX:
\t\tvar ok := ResourceLoader.exists(SFX[key])
\t\tprint("audio: sfx ", key, " exists=", ok)
\t\tif ok:
\t\t\t_sfx_streams[key] = load(SFX[key])
\tfor key in BGM:
\t\tvar ok2 := ResourceLoader.exists(BGM[key])
\t\tprint("audio: bgm ", key, " exists=", ok2)
\t\tif ok2:
\t\t\t_bgm_streams[key] = load(BGM[key])
\tprint("audio: sfx loaded=", _sfx_streams.size(),
\t\t  " bgm loaded=", _bgm_streams.size())"""
assert old in s, "load block not found"
s = s.replace(old, new)
open(p, "w", encoding="utf-8").write(s)
print("debug prints added")
