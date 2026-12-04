"""用 Ark i2i（参考=绿发立绘）批量生成表情差分 + 关键姿态。

产物：docs/refs/ai/expressions/*.jpeg
每张都传上一张已确认风格的立绘做参考，保证一致性。
"""
import base64
import json
import sys
import urllib.error
import urllib.request
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = Path(__file__).resolve().parent.parent
API = "https://ark.cn-beijing.volces.com/api/v3/images/generations"
ARK_API_KEY = os.environ.get("ARK_API_KEY", "")
if not ARK_API_KEY:
    kf = ROOT / "tools" / "ark_key.txt"
    if kf.exists():
        ARK_API_KEY = kf.read_text(encoding="utf-8").strip()
MODEL = "doubao-seedream-5-0-flash-260915"

REF = ROOT / "docs" / "refs" / "ai" / "ori_cachiu_raw.jpeg"
OUT = ROOT / "docs" / "refs" / "ai" / "expressions"
OUT.mkdir(exist_ok=True)

b64 = base64.b64encode(REF.read_bytes()).decode()
data_uri = f"data:image/jpeg;base64,{b64}"

# (输出名, prompt 差分描述)
TASKS = [
    ("expr_normal", "完全保留参考图的角色：绿发发髻、深蓝斗篷、像素大色块风格。"
     "表情改为平静微笑，眼睛睁大，姿态不变，正面全身站姿，纯黑背景"),
    ("expr_blink", "完全保留参考图的角色与站姿。表情改为闭眼眨眼瞬间："
     "双眼闭合成两条向下的弧线，其他不变，纯黑背景"),
    ("expr_happy", "完全保留参考图的角色与站姿。表情改为开心大笑："
     "眼睛弯成月牙形，嘴张开笑，脸颊加两个淡淡的粉色像素块，纯黑背景"),
    ("expr_hurt", "完全保留参考图的角色与站姿。表情改为受伤痛苦："
     "眼睛紧闭皱起，嘴张开呈波浪形，头微微低垂，身体加两层白色受击闪烁块，纯黑背景"),
    ("expr_angry", "完全保留参考图的角色与站姿。表情改为生气坚定："
     "眉毛压低成斜线，眼睛直视前方，嘴抿紧，纯黑背景"),
    ("expr_surprised", "完全保留参考图的角色与站姿。表情改为惊讶："
     "眼睛瞪圆放大，嘴张开成小圆形，身体微微后仰，纯黑背景"),
]

results = []
for name, diff in TASKS:
    body = {
        "model": MODEL,
        "prompt": (
            f"以参考图的像素风 Q 版角色为基准，保持角色造型、发色、"
            f"服装、比例、大色块像素风格完全一致。{diff}"),
        "image": [data_uri],
        "response_format": "url",
        "size": "2K",
        "stream": False,
        "watermark": False,
    }
    req = urllib.request.Request(
        API, data=json.dumps(body).encode(), method="POST",
        headers={"Content-Type": "application/json",
                 "Authorization": "Bearer " + ARK_API_KEY})
    try:
        with urllib.request.urlopen(req, timeout=180) as r:
            d = json.loads(r.read().decode())
        url = d["data"][0]["url"]
        data = urllib.request.urlopen(urllib.request.Request(
            url, headers={"User-Agent": "Mozilla/5.0"}), timeout=120).read()
        dst = OUT / f"{name}.jpeg"
        dst.write_bytes(data)
        print(f"{name}: {len(data)//1024} KB")
        results.append(str(dst))
    except urllib.error.HTTPError as e:
        print(f"{name}: HTTP {e.code} {e.read().decode('utf-8', 'replace')[:150]}")

print(f"\n{len(results)}/{len(TASKS)} 完成 → {OUT}")
