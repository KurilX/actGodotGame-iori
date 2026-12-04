"""LIVE 模式的无消耗验收：只验证请求体与确认弹窗，绝不真正提交生成请求。

用 Playwright 拦截 /api/generate，确保点击「生成」后请求根本不会到达服务端。
"""
import argparse
import base64
import json
import sys
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = Path(__file__).resolve().parent.parent


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8792)
    ap.add_argument("--out", default="docs/refs/ai/gen_fake/_ui")
    args = ap.parse_args()
    base = f"http://127.0.0.1:{args.port}"
    out = ROOT / args.out
    out.mkdir(parents=True, exist_ok=True)

    # 4000x3000 的大图：旧实现会被压成 1024x768，新实现必须原样上行
    src = out / "_live_ref.png"
    Image.new("RGB", (4000, 3000), (60, 90, 160)).save(src)
    raw = src.read_bytes()

    blocked = []
    errors = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={"width": 1600, "height": 1040})
        page.on("pageerror", lambda e: errors.append(str(e)))

        def guard(route):
            blocked.append(route.request.post_data)
            route.abort()

        page.route("**/api/generate", guard)
        page.goto(base, wait_until="networkidle")
        page.wait_for_selector("#txtMode")
        assert "LIVE" in page.locator("#txtMode").inner_text()
        assert "Key 已就绪" in page.locator("#txtKey").inner_text()

        # 粘贴大图 → 原图直传
        page.click("#pastePad")
        page.evaluate("""(b64) => {
            const bin = atob(b64);
            const buf = new Uint8Array(bin.length);
            for (let i = 0; i < bin.length; i++) buf[i] = bin.charCodeAt(i);
            const dt = new DataTransfer();
            dt.items.add(new File([buf], '_live_ref.png', { type: 'image/png' }));
            document.activeElement.dispatchEvent(
                new ClipboardEvent('paste', { clipboardData: dt, bubbles: true }));
        }""", base64.b64encode(raw).decode())
        page.wait_for_function("document.querySelectorAll('#refGrid .ref').length === 1",
                               timeout=60000)
        assert "MB" in page.locator("#refAside").inner_text() or \
               "KB" in page.locator("#refAside").inner_text()

        page.fill("#prompt", "像素风 i2i 验收：只改发色，其余完全保持参考图")
        page.click("#previewBtn")
        page.wait_for_selector("#jsonModal.on")
        preview = json.loads(page.locator("#jsonBody").inner_text())
        assert preview["model"] and preview["prompt"]
        assert preview["response_format"] == "url"
        assert preview["image"][0].startswith("<data-uri")
        page.screenshot(path=str(out / "04-live-preview.png"), full_page=True)
        page.click("#jsonModal [data-close]")

        # 1) 取消确认 → 不允许发请求
        before_imgs = page.locator("#shot img").count()
        before_hint = page.locator("#resultHint").inner_text()
        page.once("dialog", lambda d: d.dismiss())
        page.click("#genBtn")
        page.wait_for_timeout(800)
        assert blocked == [], "取消确认后仍然发出了生成请求"
        assert page.locator("#shot img").count() == before_imgs, "未生成却出现了结果图"
        assert page.locator("#resultHint").inner_text() == before_hint

        # 2) 接受确认 → 请求会发出，但被拦截，服务端不会真正调用 plan
        page.once("dialog", lambda d: d.accept())
        page.click("#genBtn")
        page.wait_for_timeout(1500)
        assert len(blocked) == 1, blocked
        sent = json.loads(blocked[0])
        assert sent["refs"][0]["path"].startswith("docs/refs/ai/gen/_uploads/")
        assert sent["prompt"].startswith("像素风 i2i 验收")
        # 单张不带批次号（只有多张批次才写 batch/variant）
        assert not sent.get("batch") and not sent.get("variant"), sent

        # 3) 多张：确认框要说明消耗几张；点一次只发 N 个请求，全被拦截
        blocked.clear()
        page.select_option("#count", "3")
        dialogs = []
        page.once("dialog", lambda d: (dialogs.append(d.message), d.accept()))
        page.click("#genBtn")
        page.wait_for_timeout(2500)
        assert len(blocked) == 3, len(blocked)
        assert dialogs and "3 次" in dialogs[0], dialogs
        variants = sorted(json.loads(b).get("variant") for b in blocked)
        assert variants == [1, 2, 3], variants
        batches = {json.loads(b).get("batch") for b in blocked}
        assert len(batches) == 1 and None not in batches, batches

        browser.close()

    report = {"ok": not errors, "console_errors": errors,
              "generate_requests_reaching_server": len(blocked),
              "multi_batch_variants": variants,
              "ref_bytes": len(raw)}
    (out / "report-live.json").write_text(json.dumps(report, ensure_ascii=False, indent=2),
                                          encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
