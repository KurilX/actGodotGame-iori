"""把各配色方案做成带标注的长图（每个方案一行：整帧 + 头部放大 + 指标）。"""
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "art/screenshots/_palette_variants"

LABELS = {
    "V0_原样去量化": ("V0 原样（当前线上）", "975 色 · 无量化"),
    "V1_板色RGB": ("V1 28色板 · RGB 最近", "19 色 · 麻点 23.5%"),
    "V2_板色HSV": ("V2 28色板 · HSV 加权", "17 色 · 麻点 11.1%"),
    "V3_kmeans24": ("V3 k-means 24色 · 批共享簇", "10 色 · 麻点 10.0%"),
    "V4_kmeans32": ("V4 k-means 32色 · 批共享簇", "12 色 · 麻点 12.2%"),
    "V5_板色+远色保留": ("V5 板色 + 远色保留原色", "210 色 · 麻点 43.8%"),
    "V6_板色+远色族吸附": ("V6 板色 + 远色按族吸附", "22 色 · 麻点 23.7%"),
}
ORDER = ["V0_原样去量化", "V1_板色RGB", "V2_板色HSV",
         "V3_kmeans24", "V4_kmeans32",
         "V5_板色+远色保留", "V6_板色+远色族吸附"]

FONT_PATH = "C:/Windows/Fonts/msyh.ttc"
try:
    F_TITLE = ImageFont.truetype(FONT_PATH, 22)
    F_SUB = ImageFont.truetype(FONT_PATH, 17)
    F_HEAD = ImageFont.truetype(FONT_PATH, 26)
except Exception:
    F_TITLE = F_SUB = F_HEAD = ImageFont.load_default()

FS = 4           # 整帧放大倍数
HS = 9           # 头部放大倍数
HEAD_BOX = (16, 24, 64, 72)
BW, BH = 80 * FS, 80 * FS
HW = (HEAD_BOX[2] - HEAD_BOX[0]) * HS
HH = (HEAD_BOX[3] - HEAD_BOX[1]) * HS
PAD = 18
TEXT_W = 430
ROW_H = max(BH, HH) + PAD * 2


def main():
    canvas = Image.new("RGB",
                       (TEXT_W + BW + HW + PAD * 3, ROW_H * len(ORDER) + 70),
                       (20, 18, 32))
    d = ImageDraw.Draw(canvas)
    d.text((PAD, 18), "配色方案对照（跳跃01 样本 · 抠图/缩放/对齐完全相同，只改颜色处理）",
           font=F_HEAD, fill=(235, 233, 250))

    for i, key in enumerate(ORDER):
        p = SRC / f"{key}.png"
        if not p.exists():
            continue
        fr = Image.open(p).convert("RGBA")
        bg = Image.new("RGBA", (80, 80), (26, 24, 44, 255))
        bg.alpha_composite(fr)
        rgb = bg.convert("RGB")

        y = 70 + i * ROW_H
        d.text((PAD, y + PAD), LABELS[key][0], font=F_TITLE, fill=(160, 150, 255))
        d.text((PAD, y + PAD + 32), LABELS[key][1], font=F_SUB, fill=(150, 146, 180))

        canvas.paste(rgb.resize((BW, BH), Image.NEAREST), (TEXT_W, y + PAD))
        canvas.paste(rgb.crop(HEAD_BOX).resize((HW, HH), Image.NEAREST),
                     (TEXT_W + BW + PAD, y + PAD))

    out = SRC / "_scheme_sheet.png"
    canvas.save(out)
    print(f"saved {out}  size={canvas.size}")


if __name__ == "__main__":
    main()
