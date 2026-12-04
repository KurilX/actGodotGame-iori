import io
p = "tools/make_scene_art.py"
s = io.open(p, encoding="utf-8").read().lstrip("\ufeff")

old = """        # \u5e95\u90e8\u518d\u5f80\u4e0b\u968f\u673a\u51f9 0~4px\uff0c\u505a\u51fa\u952f\u9f7f\u65ad\u9762
        notch = ((xx * 37 + seed_base) % 5)"""
new = """        # \u5e95\u90e8\u6b63\u8ff9\uff1a**\u53ea\u6709\u7ea6 40% \u7684\u5217\u51f9 1~2px**\u3002
        #
        # \u4e00\u5f00\u59cb\u6bcf\u5217\u90fd\u51f9 0~4px\uff0c\u6574\u6761\u5e95\u8fb9\u53d8\u6210
        # \u5bc6\u5bc6\u9ebb\u9ebb\u7684\u9ed1\u8272\u952f\u9f7f\uff0c\u8fdc\u770b\u50cf\u6bdb\u523a\uff08\u5b9e\u6d4b\uff09\u3002
        notch = ((xx * 37 + seed_base) % 5)
        notch = notch if notch <= 1 else 0"""
assert old in s, "not found"
s = s.replace(old, new)
io.open(p, "w", encoding="utf-8").write(s)
print("PATCHED")
