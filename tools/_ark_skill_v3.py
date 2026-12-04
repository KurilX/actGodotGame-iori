"""通过 byted-ark-seedream-skill 的 generate.js 重新生成：

1. 基底立绘（ori_cachiu_raw 重做）—— 参考图 = 用户的 CaChiu 参考风格.png
2. 表情差分九宫格 —— 参考图 = 新基底立绘 + 用户参考风格
   prompt 只给简单表情词（生气/开心/闭眼/哭哭...），让 AI 自行发挥；
   像素化兜底从 10px/48色 放宽到 6px/96色，避免色彩丢失过重。
"""
import base64
import os
import json
import subprocess
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(r"D:\Program Files\Projects\personal\actGame")
SKILL = ROOT / ".agents" / "skills" / "byted-ark-seedream-skill"
API_KEY = (os.environ.get("ARK_API_KEY")
           or (ROOT / "tools" / "ark_key.txt").read_text(encoding="utf-8").strip())
OUT = ROOT / "docs" / "refs" / "ai"
EXP = OUT / "expressions"


def data_uri(p: Path) -> str:
    suf = p.suffix.lower().lstrip(".")
    if suf == "jpg":
        suf = "jpeg"
    return f"data:image/{suf};base64," + base64.b64encode(p.read_bytes()).decode()


def gen(prompt, refs, out_name, optimize="false"):
    ref_json = json.dumps([data_uri(r) for r in refs])
    cmd = [
        "node", "scripts/generate.js",
        "--model", "flash",
        "--prompt", prompt,
        "--reference_images", ref_json,
        "--size", "2K",
        "--optimize", optimize,
        "--api_key", API_KEY,
    ]
    r = subprocess.run(cmd, cwd=SKILL, capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=300)
    # 从 stdout 抽保存路径
    saved = None
    for line in (r.stdout or "").splitlines():
        if "本地保存路径" in line:
            saved = line.split(":", 1)[1].strip()
    if saved:
        src = Path(saved.strip())
        dst = OUT / out_name
        dst.write_bytes(src.read_bytes())
        print(f"{out_name}: {dst.stat().st_size//1024} KB")
        return dst
    print(f"{out_name}: FAILED")
    print((r.stdout or "")[-600:])
    print((r.stderr or "")[-300:])
    return None


# ── 1. 基底立绘重做 ──
base_prompt = (
    "以这张参考图的像素画风格与可爱程度为基准：完全保留它的大色块画法、"
    "简约五官（黑方眼、小嘴）、头身比例、像素颗粒密度和干净程度。"
    "只替换：蓝紫发 → 绿色短发头顶丸子发髻，服装 → 深蓝色小斗篷+白色内衬，"
    "背景 → 纯黑色。正面全身站姿立绘，像素风，无渐变无抗锯齿"
)
base = gen(base_prompt, [OUT / "参考风格.png"], "ori_cachiu_v2_raw.jpeg")
if not base:
    sys.exit(1)

# ── 2. 表情差分九宫格（简单表情词，参考图=新基底+用户参考）──
expr_prompt = (
    "像素风格。参考这两张图：第一张是角色的标准立绘，第二张是像素画风参考。"
    "生成 3×3 表情差分格子图：九个格子整齐排列，每格是同一个角色"
    "（绿发丸子头、深蓝斗篷的女孩）的头部特写，构图一致，只有表情不同。"
    "表情从左到右从上到下：生气、开心、闭眼、哭哭、惊讶、"
    "得意、平静、害羞、呆滞。"
    "保持第一张立绘的角色造型与大色块像素风格，纯黑背景，"
    "格子间细深色分隔线。像素颗粒与两张参考图一致，无渐变无抗锯齿"
)
refs = [base, OUT / "参考风格.png"]
expr = gen(expr_prompt, refs, "expressions/expressions_v3_raw.jpeg",
           optimize="false")

# ── 3. 轻度像素化兜底（6px 网格，96 色，只 snap 不硬量）──
if expr:
    from PIL import Image
    from collections import Counter
    im = Image.open(expr).convert("RGB")
    GRID = 6
    small = im.resize((im.width // GRID, im.height // GRID), Image.NEAREST)
    px = small.load()
    cnt = Counter()
    for y in range(small.height):
        for x in range(small.width):
            cnt[px[x, y]] += 1
    top = [c for c, _ in cnt.most_common(96)]
    for y in range(small.height):
        for x in range(small.width):
            c = px[x, y]
            if c in cnt and cnt[c] >= 2:   # 出现 ≥2 次的色保留
                continue
            px[x, y] = min(top, key=lambda q: sum((q[i]-c[i])**2 for i in range(3)))
    final = small.resize((small.width * GRID, small.height * GRID), Image.NEAREST)
    out_png = EXP / "expressions_v3.png"
    final.save(out_png)
    print(f"pixelated {out_png}")
