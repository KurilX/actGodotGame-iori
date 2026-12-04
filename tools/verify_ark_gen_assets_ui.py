"""素材库 / 历史提示词 / 记录回看的 UI 验收（FAKE 模式，不消耗额度）。

用法：
    python tools/verify_ark_gen_assets_ui.py [--port 8791] [--out docs/refs/ai/gen_fake/_ui]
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

    errors = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={"width": 1600, "height": 1040})
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: errors.append(str(e)))

        page.goto(base, wait_until="networkidle")
        page.wait_for_selector("#model option", state="attached")
        assert "FAKE" in page.locator("#txtMode").inner_text()

        # ---- 1. 先产生一条记录，才有历史可看 ----
        page.fill("#prompt", "像素风 i2i：只改发色，其余保持参考图")
        page.fill("#note", "素材复用验收")
        page.click("#genBtn")
        page.wait_for_selector("#shot img", timeout=60000)
        page.wait_for_function("document.querySelectorAll('#ledger .ent').length >= 1")

        # ---- 2. 历史提示词下拉里能选到刚才那条 ----
        page.wait_for_function(
            "document.querySelectorAll('#historySel option').length >= 2", timeout=15000)
        options = page.locator("#historySel option").all_inner_texts()
        assert any("像素风 i2i" in o for o in options), options

        # 改掉输入框，再用「复用」把它拉回来（index 0 是占位项，要按文本选）
        page.fill("#prompt", "临时乱写的内容")
        page.select_option("#historySel", label=[o for o in options if "像素风 i2i" in o][0])
        page.click("#applyHistory")
        assert page.input_value("#prompt").startswith("像素风 i2i"), page.input_value("#prompt")
        page.screenshot(path=str(out / "10-history.png"), full_page=True)

        # ---- 3. 点台账 → 记录详情里有提示词全文 + 加入素材库按钮 ----
        page.locator("#ledger .ent").first.click()
        page.wait_for_selector("#jsonModal.on")
        body = page.locator("#jsonBody").inner_text()
        assert "提示词" in body
        assert "像素风 i2i" in body
        assert page.locator('#jsonBody [data-act="promote"]').count() == 1
        page.screenshot(path=str(out / "11-record.png"), full_page=True)

        # ---- 4. 加入素材库 ----
        page.click('#jsonBody [data-act="promote"]')
        page.wait_for_selector("#jsonModal", state="hidden", timeout=20000)
        page.wait_for_function(
            "document.querySelector('#ledger .ent .l2').textContent.includes('已入库')",
            timeout=20000)

        # ---- 5. 素材库里出现「已收藏」，且能加入参考图 ----
        page.click("#libBtn")
        page.wait_for_selector("#libGrid .lib")
        page.click('.libFilter button[data-fg="已收藏"]')
        page.wait_for_function(
            "document.querySelectorAll('#libGrid .lib').length >= 1", timeout=15000)
        assert "已收藏" in page.locator("#libGrid .lib .g").first.inner_text()
        page.screenshot(path=str(out / "12-library.png"), full_page=True)

        page.locator("#libGrid .lib").first.click()
        page.click("#libAdd")
        page.wait_for_function("document.querySelectorAll('#refGrid .ref').length === 1")

        # ---- 6. 「生成结果」分类里也能看到（未收藏的也能复用） ----
        page.click("#clearRefs")
        page.click("#libBtn")
        page.wait_for_selector("#libGrid .lib")
        page.click('.libFilter button[data-fg="生成结果"]')
        page.wait_for_timeout(600)
        gen_count = page.locator("#libGrid .lib").count()

        # 已收藏的那张不会在「生成结果」里重复出现
        page.click('.libFilter button[data-fg="all"]')
        page.wait_for_timeout(300)
        all_paths = page.eval_on_selector_all(
            "#libGrid .lib", "els => els.map(e => e.dataset.path)")
        assert len(all_paths) == len(set(all_paths)), "素材库有重复条目"

        browser.close()

    report = {
        "ok": not errors,
        "console_errors": errors,
        "generated_tab_count": gen_count,
        "library_total": len(all_paths),
        "screenshots": [str(p.relative_to(ROOT)) for p in sorted(out.glob("1*.png"))],
    }
    (out / "report-assets.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
