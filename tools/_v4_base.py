"""基底立绘确认版：seedream 5.5 + 参考风格.png 重点锚定 + 侧视朝向。

与上次的差别：
  · 把参考风格.png 放第一张（重点/风格主锚）
  · prompt 以"完全复刻参考图1的风格语言"为主语，角色设定其次
  · 只出一张基底立绘，等用户确认
"""
import base64
import io
import json
import sys
import urllib.error
import urllib.request
from pathlib import Path

import numpy as np
from PIL import Image

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = Path(__file__).resolve().parent.parent
KEY = (ROOT / "tools/ark_key.txt").read_text(encoding="utf-8").strip()
API = "https://ark.cn-beijing.volces.com/api/plan/v3/images/generations"
MODEL = "doubao-seedream-5-5-flash"

STYLE = ROOT / "docs/refs/ai/参考风格.png"


def du(p, maxpx=320):
    im = Image.open(p).convert("RGB")
    im.thumbnail((maxpx, maxpx), Image.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, format="JPEG", quality=88)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()


PROMPT = (
    "严格复刻参考图中这个像素头像的全部风格语言：超大头 Q 版比例"
    "（头身比约 1:1.2）、大色块极简配色（每区域 2~4 色阶，全图不超过 12 色）、"
    "干净无杂色、黑方眼小嘴、对称呆毛、方形像素构成、无渐变无抗锯齿。"
    "把它变成同一个角色的全身站姿立绘：保持头部造型与配色（蓝紫发+头顶丸子+"
    "发卡），身体用同样的大色块像素画法画出——深蓝色小斗篷、白色内衬、"
    "深色短裙与短靴，比例延续超大头。"
    "朝向：右侧四分之三侧视（面朝画面右侧，身体微微右转），"
    "这是横版动作游戏角色的行走朝向。"
    "纯黑背景，正面稍侧全身站姿，单角色居中"
)

body = {
    "model": MODEL,
    "prompt": PROMPT,
    "image": [du(STYLE)],
    "response_format": "url",
    "size": "2K",
    "stream": False,
    "watermark": False,
    "seed": 20261127,
}
req = urllib.request.Request(
    API, data=json.dumps(body).encode(), method="POST",
    headers={"Content-Type": "application/json",
             "Authorization": "Bearer " + KEY})
try:
    with urllib.request.urlopen(req, timeout=180) as r:
        d = json.loads(r.read().decode())
except urllib.error.HTTPError as e:
    print("HTTP", e.code, e.read().decode("utf-8", "replace")[:300])
    sys.exit(1)
url = d["data"][0]["url"]
data = urllib.request.urlopen(urllib.request.Request(
    url, headers={"User-Agent": "Mozilla/5.0"}), timeout=120).read()
out = ROOT / "docs/refs/ai/ori_v4_base.jpeg"
out.write_bytes(data)
print(f"saved {out} {len(data)//1024} KB")

im = Image.open(out)
im.thumbnail((440, 440), Image.LANCZOS)
im.save(ROOT / "docs/refs/ai/_v4_base_preview.png")
print("preview saved")
