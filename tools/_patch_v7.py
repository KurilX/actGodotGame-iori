"""给 _user_ai_frames_v7.py 补 remove_isolated 函数（PowerShell 引号太危险，
改用脚本里做文本替换）。"""
from pathlib import Path

P = Path(__file__).parent / "_user_ai_frames_v7.py"
s = P.read_text(encoding="utf-8")

if "def remove_isolated" not in s:
    fn = '''def remove_isolated(q, keep, rounds=1):
    """清除真孤立点：4 邻域颜色全都不同的像素改用邻域众数色。"""
    h, w = q.shape[:2]
    out = q.copy()
    for _ in range(rounds):
        src = out.copy()
        for y in range(h):
            for x in range(w):
                if not keep[y, x]:
                    continue
                c = tuple(src[y, x])
                nb = []
                for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    ny, nx = y + dy, x + dx
                    if 0 <= ny < h and 0 <= nx < w and keep[ny, nx]:
                        nb.append(tuple(src[ny, nx]))
                if nb and all(n != c for n in nb):
                    out[y, x] = np.array(Counter(nb).most_common(1)[0][0],
                                         dtype=np.uint8)
    return out


'''
    anchor = "def block_mode_downscale"
    assert anchor in s, "找不到 block_mode_downscale 锚点"
    s = s.replace(anchor, fn + anchor, 1)
    P.write_text(s, encoding="utf-8")
    print("added remove_isolated")
else:
    print("remove_isolated already present")
