"""用 Playwright 在 FAKE 模式下验收生图工作台（不调用 API、不消耗额度）。

重点验收本轮改动：
  1. 参考图原图直传（不压缩），落盘字节与源文件一致
  2. 大输入区点一下就能 Ctrl+V 粘贴，且一次能粘多张
  3. 拖拽 / 文件选择 / 项目素材 三条入口都还能用

用法：
    python tools/verify_ark_gen_ui.py [--port 8791] [--out docs/refs/ai/gen_fake/_ui]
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
    ap.add_argument("--port", type=int, default=8791)
    ap.add_argument("--out", default="docs/refs/ai/gen_fake/_ui")
    args = ap.parse_args()
    base = f"http://127.0.0.1:{args.port}"
    out = ROOT / args.out
    out.mkdir(parents=True, exist_ok=True)

    # 两张 3000×2000 的 PNG，用来验证「不压缩」——旧实现会被压到 1024
    src_a = out / "_src_a.png"
    src_b = out / "_src_b.png"
    Image.new("RGB", (3000, 2000), (180, 70, 60)).save(src_a)
    Image.new("RGBA", (2000, 3000), (40, 120, 190, 160)).save(src_b)
    raw_a = src_a.read_bytes()
    raw_b = src_b.read_bytes()

    errors = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={"width": 1600, "height": 1040})
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: errors.append(str(e)))

        page.goto(base, wait_until="networkidle")
        page.wait_for_selector("#model option", state="attached")
        assert "Key" in page.locator("#txtKey").inner_text()
        assert "FAKE" in page.locator("#txtMode").inner_text()
        assert "不缩放不重编码" in page.locator("#padLimit").inner_text()

        # ---- 1. 大输入区聚焦后 Ctrl+V 粘贴多张 ----
        page.click("#pastePad")
        assert page.evaluate("document.activeElement.id") == "pastePad"

        def paste(files):
            b64 = [[p.name, base64.b64encode(p.read_bytes()).decode()] for p in files]
            page.evaluate("""(imgs) => {
                const dt = new DataTransfer();
                for (const [name, b64] of imgs) {
                    const bin = atob(b64);
                    const buf = new Uint8Array(bin.length);
                    for (let i = 0; i < bin.length; i++) buf[i] = bin.charCodeAt(i);
                    dt.items.add(new File([buf], name, { type: 'image/png' }));
                }
                document.activeElement.dispatchEvent(
                    new ClipboardEvent('paste', { clipboardData: dt, bubbles: true }));
            }""", b64)

        paste([src_a, src_b])
        page.wait_for_function("document.querySelectorAll('#refGrid .ref').length === 2",
                               timeout=60000)
        assert page.locator("#refAside").inner_text().startswith("2 / 10")

        # 顺序 = 参考图 1/2
        names = page.locator("#refGrid .ref .nm").all_inner_texts()
        caps = page.locator("#refGrid .ref .kb").all_inner_texts()
        assert names == ["_src_a.png", "_src_b.png"], names
        assert caps[0].endswith("MB") or caps[0].endswith("KB"), caps
        page.screenshot(path=str(out / "01-pasted.png"), full_page=True)

        # ---- 2. 预览请求体：字节必须是原图 ----
        page.fill("#prompt", "像素风 i2i 验收：只改发色，其余保持参考图")
        page.click("#previewBtn")
        page.wait_for_selector("#jsonModal.on")
        preview = page.locator("#jsonBody").inner_text()
        assert '"response_type"' not in preview
        assert "<data-uri" in preview
        page.click("#jsonModal [data-close]")

        # ---- 3. 生成（FAKE，不花额度）----
        before = page.locator("#ledger .ent").count()
        page.click("#genBtn")
        page.wait_for_selector("#shot img", timeout=60000)
        page.wait_for_function(
            f"document.querySelectorAll('#ledger .ent').length === {before + 1}")
        assert not page.locator("#resultHint").inner_text().startswith("最近一次")
        # 完成后状态行必须是「完成」，不能停留在「等待中」（计时器与结果竞争）
        # 单张走批量的 1/1 计数，格式：完成 1/1 · 0.0s · 16384 tk
        status = page.locator("#statusLine").inner_text()
        assert status.startswith("完成 1/1"), status
        page.screenshot(path=str(out / "02-generated.png"), full_page=True)

        # ---- 4. 台账里记录的参考图元信息必须是原尺寸 ----
        import urllib.request
        ledger = json.loads(urllib.request.urlopen(base + "/api/ledger").read())
        newest = ledger["entries"][0]
        refs = newest["refs"]
        assert len(refs) == 2, refs
        assert (refs[0]["width"], refs[0]["height"]) == (3000, 2000), refs[0]
        assert (refs[1]["width"], refs[1]["height"]) == (2000, 3000), refs[1]
        assert refs[0]["bytes"] == len(raw_a), (refs[0]["bytes"], len(raw_a))
        assert refs[1]["bytes"] == len(raw_b), (refs[1]["bytes"], len(raw_b))
        assert refs[1]["mime"] == "image/png"

        # ---- 5. 额度条 + 刷新回显 ----
        page.fill("#imagesQuota", "200")
        page.fill("#baselineImages", "5")
        page.click("#saveQuota")
        page.wait_for_selector("#quotaBarWrap .bar")
        used = int(page.locator("#qMonth").inner_text().split("/")[1])
        assert f"已用 {used + 5} / 200" in page.locator("#quotaBarWrap").inner_text()
        page.reload(wait_until="networkidle")
        page.wait_for_selector("#ledger .ent")
        page.wait_for_selector("#shot img")
        assert page.locator("#resultHint").inner_text().startswith("最近一次")
        page.screenshot(path=str(out / "03-quota-ledger.png"), full_page=True)

        # ---- 6. 记录详情 ----
        page.locator("#ledger .ent").first.click()
        page.wait_for_selector("#jsonModal.on")
        # 记录详情的字段名走 CSS 大写，比较时统一转小写
        assert "usage" in page.locator("#jsonBody").inner_text().lower()
        page.click("#jsonModal [data-close]")

        # ---- 7. 文件选择入口 ----
        page.click("#clearRefs")
        page.set_input_files("#fileInput", str(src_a))
        page.wait_for_function("document.querySelectorAll('#refGrid .ref').length === 1")
        assert page.input_value("#fileInput") == ""

        # ---- 8. 项目素材入口 ----
        page.click("#clearRefs")
        page.click("#libBtn")
        page.wait_for_selector("#libGrid .lib")
        page.locator("#libGrid .lib").first.click()
        page.click("#libAdd")
        page.wait_for_function("document.querySelectorAll('#refGrid .ref').length === 1")

        # ---- 9. 移除单张 ----
        page.locator("#refGrid .ref .x").first.click()
        page.wait_for_function("document.querySelectorAll('#refGrid .ref').length === 0")

        browser.close()

    report = {
        "ok": not errors,
        "console_errors": errors,
        "no_compression": {"a": [3000, 2000, len(raw_a)], "b": [2000, 3000, len(raw_b)]},
        "screenshots": [str(p.relative_to(ROOT)) for p in sorted(out.glob("0*.png"))],
    }
    (out / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2),
                                     encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
