"""精确应用本轮美术改动到 make_scene_art.py。

## 为什么单独写脚本

之前用 PowerShell 数组切片改文件，出了两次事故：
  · 重复插入同一段注释几十次（循环变量写错）
  · 把函数体截断，导致 IndentationError

PowerShell 的数组操作在这里不可靠。改用 Python 的字符串替换 +
断言，任何一处锚点对不上就立刻报错，不会静默写坏文件。
"""

import io
import os

p = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                 "tools", "make_scene_art.py")

s = io.open(p, encoding="utf-8").read().lstrip("\ufeff")
orig_len = len(s)

# ── 1. 顶部加 AI 地形加载器 ──
anchor1 = "def hx(key, a=255):"
assert anchor1 in s, "找不到 hx 定义"
patch1 = '''# AI 地形贴图（延迟加载）。缺失时为 None，退回原色阶逻辑。
_AI_TERRAIN = None


def _load_ai_terrain():
    """加载 AI 地形贴图（2400x540 全幅），返回 Image 或 None。

    ## 这张图干什么用

    原来地形是**纯色阶平涂**，实测最大单色占 52.1%、前 3 色合计 86.8%。
    AI 评审直接判「大面积灰蓝纯色块，缺少土/石纹理」，53 分。

    这张图由 tools/fix_ai_terrain_ground.py 从 AI 生成的
    地形带处理而来：1/8 缩像素、28 色量化、岩体段纵向循环 +
    每段横向偏移。它有真实的石缝、裂缝、土石过渡。
    """
    global _AI_TERRAIN
    path = os.path.join(ROOT, "art", "scene", "terrain_ai_ground.png")
    if not os.path.exists(path):
        print("  提示：没有 AI 地形贴图，退回色阶逻辑")
        _AI_TERRAIN = None
        return None
    _AI_TERRAIN = Image.open(path).convert("RGBA")
    print(f"  AI 地形贴图 {_AI_TERRAIN.size}")
    return _AI_TERRAIN


'''
s = s.replace(anchor1, patch1 + anchor1, 1)

# ── 2. 基岩填充改成采样 AI 贴图 ──
old2 = """        col = _strata_color(yy)
        for xx in range(x, x + w):
            px[xx, yy] = col"""
assert old2 in s, "找不到基岩填充循环"
new2 = """        # **有 AI 贴图就采样，否则退回色阶**
        if _AI_TERRAIN is not None:
            tw, th = _AI_TERRAIN.size
            ap = _AI_TERRAIN.load()
            sy = yy if yy < th else (yy % th)
            for xx in range(x, x + w):
                if not (0 <= xx < ROOM_W):
                    continue
                sc = ap[xx % tw, sy]
                px[xx, yy] = sc if sc[3] > 128 else _strata_color(yy)
        else:
            col = _strata_color(yy)
            for xx in range(x, x + w):
                px[xx, yy] = col"""
s = s.replace(old2, new2, 1)

# ── 3. 有 AI 贴图时不画手绘岩层线 ──
old3 = "    layer_y = 16\n    while layer_y < ROOM_H:"
assert old3 in s, "找不到岩层线循环"
new3 = """    # **有 AI 纹理时不画手绘层理**：两者会打架。
    #
    # AI 贴图已有石块结构与裂缝；再叠手绘的"2px 暗线 + 1px 亮线"，
    # 实测高台顶部出现一整条黑色横带，像地形裂开了。
    _has_ai = _AI_TERRAIN is not None

    layer_y = 16
    while (not _has_ai) and layer_y < ROOM_H:"""
s = s.replace(old3, new3, 1)

# ── 4. 重画单向平台 ──
start = s.find("def _draw_one_way(px, x, y, w):")
end = s.find("def make_terrain():")
assert start > 0 and end > start, "找不到单向平台函数边界"
new4 = '''def _draw_one_way(px, x, y, w):
    """画一段单向平台：**悬空的残破石台**，不是一块木板。

    ## 为什么要重做两次

    第一版：3px 纯灰条 → AI 评「无纹理的灰色横条，像灰盒占位平台」。
    第二版：8px 加石纹 + 苔藓顶边 → AI 仍评「悬浮的木板长条，
    无支撑结构，像未完成的临时元素」。

    ## 根本问题：它看起来"轻"

    一块 8px 厚、几十像素长的薄片悬在半空，贴什么纹理都不像石头。
    能悬空的石体必须表现**断裂感** —— 它原本是从崖壁崩落的一段，
    断面是斜的、底部不平、两端有断茬。

    ## 现在做什么

    1. 厚度 14px（够厚才压得住）
    2. 两端**断茬**：一端厚一端薄，不是等宽矩形
    3. 底部**稀疏凹陷**（只约 40% 的列，幅度 ≤2px）
       —— 每列都凹会变成密密麻麻的黑色锯齿，像毛刺（实测）
    4. 表面从 AI 岩体纹理采样
    5. 顶面苔藓 + 少量垂根
    """
    thick = 14
    ai_tex = _AI_TERRAIN
    seed_base = (x * 13 + y * 7) % 97

    for i, xx in enumerate(range(x, x + w)):
        if not (0 <= xx < ROOM_W):
            continue
        t = i / max(1, w - 1)
        # 一端厚一端薄（断茬感）
        col_h = int(thick * (0.62 + 0.38 * (1.0 - abs(t - 0.35) * 1.3)))
        col_h = max(7, min(thick, col_h))
        # 稀疏凹陷：只 40% 的列，幅度 ≤2px
        notch = ((xx * 37 + seed_base) % 5)
        col_h -= notch if notch <= 1 else 0
        col_h = max(6, col_h)

        for dy in range(col_h):
            yy = y + dy
            if not (0 <= yy < ROOM_H):
                continue
            if ai_tex is not None:
                sc = ai_tex.getpixel((xx % ai_tex.width,
                                      (yy + 240) % ai_tex.height))
                px[xx, yy] = sc if sc[3] > 128 else hx("stone")
            else:
                px[xx, yy] = hx("stone")

        # 顶面：暗绿苔藓
        if 0 <= y < ROOM_H:
            px[xx, y] = hx("moss_dk")
        if 0 <= y + 1 < ROOM_H and (xx % 3 != 0):
            px[xx, y + 1] = hx("moss")
        # 底面压暗
        if 0 <= y + col_h - 1 < ROOM_H:
            px[xx, y + col_h - 1] = hx("ink")

    # 稀疏垂根（每 46px 一处）
    for k in range(0, w, 46):
        xx = x + k + 9
        if not (0 <= xx < ROOM_W):
            continue
        depth = 2 + (k * 11) % 3
        for dy in range(depth):
            yy = y + thick - 1 + dy
            if 0 <= yy < ROOM_H:
                px[xx, yy] = hx("moss_dk") if dy == 0 else hx("stone_dk")


'''
s = s[:start] + new4 + s[end:]

# ── 5. 草加密 + 加碎石与苔藓斑 ──
old5 = """    gx = 12
    while gx < ROOM_W - 12:
        gt = ground_top_at(gx)
        if gt is not None:
            grass(gx, gt, n=rng.randint(3, 6), hmax=rng.randint(4, 8))
        gx += rng.randint(28, 76)"""
assert old5 in s, "找不到草循环"
new5 = """    # **草要密**：原来 28~76px 一簇、3~6 根，
    # 实测 deco 层覆盖率只有 0.2%。AI 评「近景反而比背景更空」。
    gx = 12
    while gx < ROOM_W - 12:
        gt = ground_top_at(gx)
        if gt is not None:
            grass(gx, gt, n=rng.randint(5, 9), hmax=rng.randint(4, 12))
        gx += rng.randint(10, 26)

    # ── 碎石堆：地表的颗粒感 ──
    def pebbles(x, base_y, n=3):
        for _ in range(n):
            ox = x + rng.randint(-5, 5)
            oy = base_y + rng.randint(-2, 1)
            rw = rng.randint(2, 5)
            rh = rng.randint(1, 3)
            for dy in range(rh):
                for dx in range(rw):
                    xx = ox + dx
                    yy = oy - dy
                    if 0 <= xx < ROOM_W and 0 <= yy < ROOM_H:
                        px[xx, yy] = hx("stone_hi" if dy == rh - 1
                                        else ("stone" if dy > 0
                                              else "stone_dk"))

    gx = 20
    while gx < ROOM_W - 20:
        gt = ground_top_at(gx)
        if gt is not None:
            pebbles(gx, gt - 1, n=rng.randint(1, 3))
        gx += rng.randint(34, 90)

    # ── 苔藓斑：把石面与草皮之间的硬边过渡掉 ──
    def moss_patch(x, base_y, pw, ph):
        for dy in range(ph):
            row_w = pw - dy
            for dx in range(max(0, row_w)):
                xx = x + dx
                yy = base_y - dy
                if 0 <= xx < ROOM_W and 0 <= yy < ROOM_H:
                    if dy > 0 and ((xx * 7 + yy * 13) % 5 == 0):
                        continue
                    px[xx, yy] = hx("moss_dk" if dy == ph - 1 else "moss")

    gx = 40
    while gx < ROOM_W - 40:
        gt = ground_top_at(gx)
        if gt is not None:
            moss_patch(gx, gt - 1, rng.randint(4, 11), rng.randint(1, 3))
        gx += rng.randint(60, 150)"""
s = s.replace(old5, new5, 1)

# ── 6. make_terrain 开头调用加载 ──
old6 = "def make_terrain():"
assert old6 in s
s = s.replace(old6, "def make_terrain():\n    _load_ai_terrain()", 1)

io.open(p, "w", encoding="utf-8").write(s)
print(f"OK  {orig_len} -> {len(s)} 字符")
compile(s, p, "exec")
print("SYNTAX_OK")
