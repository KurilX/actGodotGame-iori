"""图片放大预览的 UI 验收（FAKE 模式，不消耗额度）。

重点验收本轮改动：
  1. 页面上每个能看到图的地方，点图都能打开放大预览
     （结果大图 / 记录详情出图 / 记录详情参考图 / 左栏参考图）
  2. 素材库、本批候选条这类「单击=选中」的卡片，用右上角 ⤢ 放大，且不抢选中
  3. 滚轮以鼠标位置为锚点缩放、拖动平移、双击复位、Esc/右上角 ✕/点空白关闭
  4. 放大层不会误触发底下的操作（点台账缩略图只放大、不打开记录）
  5. 关闭后页面其它交互照常

用法：
    python tools/ark_gen_server.py --port 8793 --fake
    python tools/verify_ark_gen_zoom_ui.py --port 8793
"""
import argparse
import json
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = Path(__file__).resolve().parent.parent


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8791)
    ap.add_argument("--out", default="docs/refs/ai/gen_fake/_ui")
    args = ap.parse_args()
    base = f"http://127.0.0.1:{args.port}"
    out = ROOT / args.out
    out.mkdir(parents=True, exist_ok=True)

    src_a = out / "_zoom_a.png"
    src_b = out / "_zoom_b.png"
    from PIL import Image
    Image.new("RGB", (520, 360), (140, 70, 55)).save(src_a)
    Image.new("RGB", (360, 520), (45, 115, 175)).save(src_b)

    errors = []
    checks = []

    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={"width": 1600, "height": 1040})
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: errors.append(str(e)))

        page.goto(base, wait_until="networkidle")
        page.wait_for_selector("#model option", state="attached")
        assert "FAKE" in page.locator("#txtMode").inner_text()

        def zoom_open(timeout=5000):
            page.wait_for_selector("#zoomer.on", timeout=timeout)

        def zoom_closed():
            return not page.locator("#zoomer").is_visible()

        def close_by_x():
            page.click("#zclose")
            page.wait_for_timeout(150)
            assert zoom_closed(), "✕ 没关掉放大层"

        def level():
            return page.locator("#zlevel").inner_text()

        # ---- 0. 先造一条带两张参考图的记录 ----
        page.set_input_files("#fileInput", [str(src_a), str(src_b)])
        page.wait_for_function("document.querySelectorAll('#refGrid .ref').length === 2",
                               timeout=30000)
        page.fill("#prompt", "像素风 i2i 放大预览验收：只改发色，其余保持参考图")
        page.click("#genBtn")
        page.wait_for_selector("#shot img", timeout=60000)
        page.wait_for_function(
            "document.querySelector('#ledger .ent .l1 .p').textContent.includes('2图')",
            timeout=20000)
        checks.append("记录已生成")

        # ---- 1. 结果大图：点图放大 ----
        page.click("#shot img")
        zoom_open()
        assert page.locator("#zimg").get_attribute("src"), "放大层没有 src"
        checks.append("结果大图可放大")
        page.wait_for_timeout(240)          # 等放大层淡入结束再截图
        page.screenshot(path=str(out / "40-zoom-shot.png"), full_page=True)

        # 滚轮缩放（在图片上滚，级别要变）
        lv0 = level()
        box = page.locator("#zimg").bounding_box()
        cx, cy = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
        page.mouse.move(cx, cy)
        page.mouse.wheel(0, -400)
        page.wait_for_timeout(150)
        assert level() != lv0, f"滚轮没改变缩放：{lv0} -> {level()}"
        checks.append(f"滚轮缩放 {lv0} → {level()}")

        # 拖动平移
        t0 = page.evaluate("() => document.getElementById('zimg').style.transform")
        page.mouse.down()
        page.mouse.move(cx + 120, cy + 90, steps=6)
        page.mouse.up()
        t1 = page.evaluate("() => document.getElementById('zimg').style.transform")
        assert t0 != t1, "拖动没有改变位置"
        assert page.locator("#zoomer").is_visible(), "拖完不该关闭"
        checks.append("拖动平移")

        # 双击在「当前比例 → 适应窗口 → 1:1」之间来回
        page.dblclick("#zstage", position={"x": 800, "y": 500})
        page.wait_for_timeout(300)
        fit_level = level()
        assert fit_level != "100%", f"第一次双击应回到适应窗口，实际 {fit_level}"
        page.dblclick("#zstage", position={"x": 800, "y": 500})
        page.wait_for_timeout(300)
        assert level() == "100%", f"第二次双击应切到 1:1，实际 {level()}"
        page.dblclick("#zstage", position={"x": 800, "y": 500})
        page.wait_for_timeout(300)
        assert level() == fit_level, "第三次双击应回到适应窗口"
        checks.append(f"双击 1:1 ⇄ 适应窗口（{fit_level}）")

        # Esc 关闭
        page.keyboard.press("Escape")
        page.wait_for_timeout(150)
        assert zoom_closed(), "Esc 没关掉"
        assert page.evaluate("() => document.body.style.overflow") == "", "body 滚动没还原"
        checks.append("Esc 关闭")

        # ---- 2. 台账缩略图：点图只放大，不打开记录 ----
        page.locator("#ledger .ent .th").first.click()
        zoom_open()
        assert page.locator("#jsonModal.on").count() == 0, "点缩略图误开了记录详情"
        close_by_x()
        checks.append("台账缩略图单独放大")

        # ---- 3. 记录详情：出图大图 + 参考图 ----
        page.locator("#ledger .ent").first.click()
        page.wait_for_selector("#jsonModal.on")
        page.wait_for_timeout(300)
        page.locator("#jsonBody .recImg img").click()
        zoom_open()
        close_by_x()
        assert page.locator("#jsonModal.on").count() == 1, "放大完记录详情不该被关掉"

        assert page.locator("#jsonBody .recRef a img").count() == 2
        page.locator("#jsonBody .recRef a img").first.click()
        zoom_open()
        assert page.url.rstrip("/") == base, "点参考图不该跳走页面"
        page.wait_for_timeout(240)
        page.screenshot(path=str(out / "41-zoom-ref.png"), full_page=True)
        close_by_x()
        checks.append("记录详情出图 / 参考图可放大")

        # 点空白关闭
        page.locator("#jsonBody .recImg img").click()
        zoom_open()
        page.mouse.click(60, 980)
        page.wait_for_timeout(450)
        assert zoom_closed(), "点空白没关掉"
        checks.append("点空白关闭")

        page.click("#jsonModal .hd [data-close]")
        page.wait_for_timeout(200)

        # ---- 4. 左栏参考图：点图放大 ----
        page.locator("#refGrid .ref .im img").first.click()
        zoom_open()
        close_by_x()
        checks.append("左栏参考图可放大")

        # ---- 5. 素材库：⤢ 放大，且不改变选中 ----
        page.click("#libBtn")
        page.wait_for_selector("#libGrid .lib")
        page.locator("#libGrid .lib .zoomBtn").first.click()
        zoom_open()
        assert page.locator("#libModal.on").count() == 1, "放大素材不该关掉素材库"
        assert page.locator("#libGrid .lib.sel").count() == 0, "⤢ 误触了选中"
        page.wait_for_timeout(240)
        page.screenshot(path=str(out / "42-zoom-library.png"), full_page=True)
        close_by_x()
        page.locator("#libGrid .lib").first.click()
        page.wait_for_timeout(100)
        assert page.locator("#libGrid .lib.sel").count() == 1, "正常点击仍然要能选中"
        checks.append("素材库 ⤢ 放大 / 点击选中不受影响")
        page.click("#libModal [data-close]")
        page.wait_for_timeout(200)

        # ---- 6. 本批候选条：⤢ 放大，且不切换大图 ----
        if page.locator("#batchStrip .cand .zoomBtn").count():
            before = page.evaluate("() => state.active")
            page.locator("#batchStrip .cand .zoomBtn").first.click()
            zoom_open()
            assert page.evaluate("() => state.active") == before, "⤢ 误切换了候选"
            close_by_x()
            checks.append("候选条 ⤢ 放大 / 选中不受影响")

        # ---- 7. 关闭后页面照常 ----
        page.locator("#ledger .ent").first.click()
        page.wait_for_selector("#jsonModal.on", timeout=5000)
        checks.append("关闭后页面交互正常")

        browser.close()

    report = {"ok": not errors, "checks": checks, "console_errors": errors,
              "screenshots": [str(p.relative_to(ROOT)) for p in sorted(out.glob("4*.png"))]}
    (out / "report-zoom.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
