"""修正 _user_ai_frames_v12_v5.py 的复制顺序：先补齐 4→6/8 帧，再复制到 atk3/atk4/heavy3。"""
from pathlib import Path

P = Path(__file__).parent / "_user_ai_frames_v12_v5.py"
s = P.read_text(encoding="utf-8")

OLD = '''    for dst, src in (("atk3", "atk1"), ("atk4", "atk2"), ("heavy3", "heavy1")):
        need = 6 if dst.startswith("atk") else 8
        for j in range(need):
            s = OUT / f"ori_{src}_{j}.png"
            if s.exists():
                Image.open(s).save(OUT / f"ori_{dst}_{j}.png")
    # 补齐 tscn 引用帧数（取该批最后一个真实姿势）
    for anim, need in (("atk1", 6), ("atk2", 6), ("heavy1", 8), ("heavy2", 8)):
        src = OUT / f"ori_{anim}_3.png"
        if src.exists():
            for j in range(4, need):
                Image.open(src).save(OUT / f"ori_{anim}_{j}.png")'''

NEW = '''    # 先补齐 tscn 引用帧数（第 4 格是最后真实姿势），再复制到 atk3/atk4/heavy3
    for anim, need in (("atk1", 6), ("atk2", 6), ("heavy1", 8), ("heavy2", 8)):
        src = OUT / f"ori_{anim}_3.png"
        if src.exists():
            for j in range(4, need):
                Image.open(src).save(OUT / f"ori_{anim}_{j}.png")
    for dst, src in (("atk3", "atk1"), ("atk4", "atk2"), ("heavy3", "heavy1")):
        need = 6 if dst.startswith("atk") else 8
        for j in range(need):
            s = OUT / f"ori_{src}_{j}.png"
            if s.exists():
                Image.open(s).save(OUT / f"ori_{dst}_{j}.png")'''

if OLD in s:
    P.write_text(s.replace(OLD, NEW), encoding="utf-8")
    print("patched: copy order fixed")
elif NEW in s:
    print("already patched")
else:
    print("ANCHOR NOT FOUND - 检查文件内容")
