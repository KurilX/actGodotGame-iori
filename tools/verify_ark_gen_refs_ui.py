"""记录回看时「当时的参考图」能不能看到的 UI 验收（FAKE 模式，不消耗额度）。

重点验收本轮改动：
  1. 记录详情里除了提示词，还能看到当时用的参考图缩略图（不是只显示「N 张」）
  2. 每张参考图都有文件名 / 尺寸 / 体积，点开是原图
  3. 「把这次的参考图重新加入」能把当时的参考图放回左侧列表
  4. 参考图文件被删掉后，记录里明确标「文件已不在」，不是挂一个破图
  5. 纯文生图（没有参考图）的记录，详情里写清楚「没有带参考图」

用法：
    python tools/ark_gen_server.py --port 8793 --fake
    python tools/verify_ark_gen_refs_ui.py --port 8793
"""
import argparse
import json
import sys
import urllib.request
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

    # 两张图当参考：一张横、一张竖
    src_a = out / "_ref_a.png"
    src_b = out / "_ref_b.png"
    from PIL import Image
    Image.new("RGB", (480, 320), (150, 60, 50)).save(src_a)
    Image.new("RGB", (320, 480), (40, 110, 170)).save(src_b)

    errors = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={"width": 1600, "height": 1040})
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: errors.append(str(e)))

        page.goto(base, wait_until="networkidle")
        page.wait_for_selector("#model option", state="attached")
        assert "FAKE" in page.locator("#txtMode").inner_text()

        # ---- 1. 传两张参考图，生成一条记录 ----
        page.set_input_files("#fileInput", [str(src_a), str(src_b)])
        page.wait_for_function("document.querySelectorAll('#refGrid .ref').length === 2",
                               timeout=30000)
        prompt = "像素风 i2i 回看验收：只改发色，其余保持参考图"
        page.fill("#prompt", prompt)
        page.fill("#note", "回看参考图验收")
        page.click("#genBtn")
        page.wait_for_selector("#shot img", timeout=60000)
        page.wait_for_function(
            "document.querySelector('#ledger .ent .l1 .p').textContent.includes('2图')",
            timeout=20000)

        # ---- 2. 记录详情里能看到这两张参考图 ----
        page.locator("#ledger .ent").first.click()
        page.wait_for_selector("#jsonModal.on")
        page.wait_for_timeout(250)          # 等弹层淡入动画结束再截图
        page.wait_for_function("""() => {
            const imgs = [...document.querySelectorAll('#jsonBody .recRef img')];
            return imgs.length === 2 && imgs.every(i => i.complete && i.naturalWidth > 0);
        }""", timeout=20000)
        cards = page.locator("#jsonBody .recRef")
        assert cards.count() == 2, cards.count()
        assert "参考图 · 2 张" in page.locator("#jsonBody").inner_text()
        names = page.locator("#jsonBody .recRef .nm").all_inner_texts()
        dims = page.locator("#jsonBody .recRef .kb").all_inner_texts()
        assert names[0].startswith("1. ") and names[1].startswith("2. "), names
        assert "480×320" in dims[0], dims          # 元信息里的原始尺寸要带出来
        assert "320×480" in dims[1], dims
        page.screenshot(path=str(out / "30-record-refs.png"), full_page=True)

        # 缩略图 href 指向原图接口，且真的能打开
        hrefs = page.eval_on_selector_all("#jsonBody .recRef a", "els => els.map(e => e.href)")
        assert len(hrefs) == 2 and all("raw=1" in h for h in hrefs), hrefs
        blob = urllib.request.urlopen(hrefs[0]).read()
        assert blob[:8] == b"\x89PNG\r\n\x1a\n", "原图接口返回的不是 PNG"

        # ---- 3. 把这次的参考图重新加入左侧 ----
        # 先关掉详情弹层（它盖住了左栏）；点「重新加入」后弹层会自己关掉
        page.click("#jsonModal .hd [data-close]")
        page.wait_for_selector("#jsonModal", state="hidden")
        page.click("#clearRefs")
        page.wait_for_function("document.querySelectorAll('#refGrid .ref').length === 0")
        page.locator("#ledger .ent").first.click()
        page.wait_for_selector("#jsonModal.on")
        page.click('#jsonBody [data-act="refs"]')
        page.wait_for_function("document.querySelectorAll('#refGrid .ref').length === 2",
                               timeout=15000)
        assert not page.locator("#jsonModal.on").count(), "点完「重新加入」弹层应该关掉"

        # ---- 4. 删掉其中一张参考图，回看要明确说「文件已不在」 ----
        ledger = json.loads(urllib.request.urlopen(base + "/api/ledger").read())
        newest = ledger["entries"][0]
        assert all(r["reason"] == "ok" for r in newest["refs"]), newest["refs"]
        victim = ROOT / newest["refs"][0]["path"]
        assert victim.is_file(), victim
        victim.unlink()

        page.reload(wait_until="networkidle")
        page.wait_for_selector("#ledger .ent")
        page.locator("#ledger .ent").first.click()
        page.wait_for_selector("#jsonModal.on")
        page.wait_for_selector("#jsonBody .recRef .miss", timeout=15000)
        page.wait_for_timeout(250)          # 等弹层淡入动画结束再截图
        assert "文件已不在" in page.locator("#jsonBody").inner_text()
        assert page.locator("#jsonBody .recRef img").count() == 1, "坏图不该还挂着 img"
        assert "1 张已丢失" in page.locator("#jsonBody .recKv").inner_text()
        page.screenshot(path=str(out / "31-record-ref-gone.png"), full_page=True)

        # 缺图时「重新加入」只放回还在的那张，并说明跳过了几张
        page.click("#jsonModal .hd [data-close]")
        page.wait_for_selector("#jsonModal", state="hidden")
        page.click("#clearRefs")
        page.locator("#ledger .ent").first.click()
        page.wait_for_selector("#jsonModal.on")
        page.click('#jsonBody [data-act="refs"]')
        page.wait_for_function("document.querySelectorAll('#refGrid .ref').length === 1",
                               timeout=15000)
        assert "跳过" in page.locator("#toast").inner_text()

        # ---- 5. 纯文生图的记录：写明没有参考图 ----
        page.wait_for_selector("#jsonModal", state="hidden")
        page.click("#clearRefs")
        page.fill("#prompt", "文生图回看验收：纯文生图，没有参考图")
        page.click("#genBtn")
        page.wait_for_function(
            "document.querySelector('#ledger .ent .p').textContent.includes('纯文生图')",
            timeout=60000)
        page.locator("#ledger .ent").first.click()
        page.wait_for_selector("#jsonModal.on")
        page.wait_for_timeout(250)          # 等弹层淡入动画结束再断言/截图
        body = page.locator("#jsonBody").inner_text()
        assert "没有带参考图" in body, body[:400]
        assert page.locator("#jsonBody .recRef").count() == 0
        page.screenshot(path=str(out / "32-record-no-refs.png"), full_page=True)

        browser.close()

    report = {
        "ok": not errors,
        "console_errors": errors,
        "screenshots": [str(p.relative_to(ROOT)) for p in sorted(out.glob("3*.png"))],
    }
    (out / "report-refs.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
