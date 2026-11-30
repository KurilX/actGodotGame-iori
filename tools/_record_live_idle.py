"""线上待机动画录制：Playwright 打开线上游戏 → 进入 → 录屏待机若干秒。

输出帧序列 PNG 到 art/screenshots/_live_idle_rec/，供合成 GIF 人工查验。
"""
import sys
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "art/screenshots/_live_idle_rec"
OUT.mkdir(parents=True, exist_ok=True)

URL = "https://kurilx.github.io/actGodotGame-iori/"
FPS = 10
DURATION = 5.0


def main():
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": 1280, "height": 720})
        page.goto(URL, wait_until="load", timeout=60000)
        # 等 pck 加载（Godot 启动）
        page.wait_for_timeout(15000)
        # 主菜单：按 Enter 确认「开始游戏」（Godot canvas 不响应 DOM click）
        page.keyboard.press("Enter")
        page.wait_for_timeout(3000)
        page.keyboard.press("Enter")  # 跳过教学/确认
        page.wait_for_timeout(6000)  # 等场景加载 + 待机
        n = int(FPS * DURATION)
        for i in range(n):
            page.screenshot(path=str(OUT / f"f_{i:03d}.png"))
            page.wait_for_timeout(int(1000 / FPS))
        browser.close()
    print(f"recorded {n} frames -> {OUT}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    main()
