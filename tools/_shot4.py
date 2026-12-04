"""临时探针：最终截图（含缩放）。"""
from playwright.sync_api import sync_playwright

with sync_playwright() as pw:
    b = pw.chromium.launch()
    p = b.new_page(viewport={"width": 1600, "height": 1040}, device_scale_factor=2)
    p.goto("http://127.0.0.1:8779/", wait_until="domcontentloaded")
    p.wait_for_function("() => state.total > 0", timeout=120000)
    p.wait_for_timeout(4000)

    # 缩放到 200% 展示效果
    box = p.locator("#curBox").bounding_box()
    cx, cy = box["x"] + box["width"] * 0.45, box["y"] + box["height"] * 0.3
    p.mouse.move(cx, cy)
    for _ in range(6):
        p.mouse.wheel(0, -300)
        p.wait_for_timeout(120)
    p.wait_for_timeout(500)
    print("zoom:", p.locator("#zoomVal").inner_text())
    p.screenshot(path="docs/refs/ai/kframes/_ui/A0-zoom.png", full_page=True)
    b.close()
