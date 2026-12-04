import io
p = "tools/make_scene_art.py"
s = io.open(p, encoding="utf-8").read().lstrip("\ufeff")

old = '    "stone_dk": "#394051",   # 09 石暗（阴影/砖缝）'
assert old in s
new = ('    "stone_dk": "#394051",   # 09 石暗（阴影/砖缝）\n'
       '    # \u6df1\u5904\u5ca9\u4f53\uff1a**\u6bd4 stone_dk \u66f4\u6697\uff0c\u4f46\u4e0d\u662f ink**\u3002\n'
       '    # ink \u662f\u63cf\u8fb9\u8272\uff0c\u5927\u9762\u79ef\u586b\u4f1a\u770b\u8d77\u6765\u50cf\u201c\u672a\u5b8c\u6210\u7684\u6d1e\u201d\u3002\n'
       '    "rock_deep": "#2A2C42",  # \u6df1\u5904\u5ca9\u4f53')
s = s.replace(old, new, 1)
io.open(p, "w", encoding="utf-8").write(s)
compile(s, p, "exec")
print("PATCHED")
