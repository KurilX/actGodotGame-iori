"""批量出图 + 单张独立「参考/入库」的 UI 验收（FAKE 模式，不消耗额度）。

重点验收本轮改动：
  1. 一次生成 N 张，全部并排列在结果区候选条里，都能预览
  2. 每张各自的「参考」开关：只把点的那一张加进左侧参考图
  3. 每张各自的「入库」开关：只把点的那一张收进素材库，再点一次可取消
  4. 点候选条任意一张 → 大图区切到那一张
  5. 台账里同批 4 条共用 batch、variant 依次 1..4
  6. 刷新后自动恢复上一批候选条；记录详情里能「看这一批」

用法：
    python tools/verify_ark_gen_batch_ui.py [--port 8791] [--out docs/refs/ai/gen_fake/_ui]
"""
import argparse
import json
import sys
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = Path(__file__).resolve().parent.parent
BATCH_N = 4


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

        # ---- 1. 选张数 = 4，一次生成 ----
        assert page.locator("#count option").count() >= BATCH_N
        page.select_option("#count", str(BATCH_N))
        assert "×4" in page.locator("#genBtn").inner_text(), page.locator("#genBtn").inner_text()

        prompt = "像素风 i2i 批量验收：只改发色，其余保持参考图"
        page.fill("#prompt", prompt)
        page.fill("#note", "批量验收")

        page.click("#genBtn")
        page.wait_for_function(
            f"document.querySelectorAll('#batchStrip .cand').length === {BATCH_N}", timeout=90000)
        page.wait_for_function(
            f"document.querySelectorAll('#batchStrip .cand .thumb img').length === {BATCH_N}",
            timeout=90000)
        assert not page.locator("#batchStrip .cand.fail").count(), "有候选失败"
        assert page.locator("#shot img").count() == 1, "大图区没显示"
        status = page.locator("#statusLine").inner_text()
        assert status.startswith("完成 4/4"), status
        page.screenshot(path=str(out / "20-batch.png"), full_page=True)

        # ---- 2. 台账：同批 4 条，variant 依次 1..4 ----
        ledger = json.loads(urllib.request.urlopen(base + "/api/ledger").read())
        recent = ledger["entries"][:BATCH_N]
        batches = {e["batch"] for e in recent}
        assert len(batches) == 1 and None not in batches, batches
        batch_id = batches.pop()
        assert sorted(e["variant"] for e in recent) == [1, 2, 3, 4]
        assert all(e["ok"] for e in recent)

        # ---- 3. 单张「参考」：只加被点的那一张 ----
        assert page.locator("#refGrid .ref").count() == 0
        page.locator('#batchStrip button[data-act="ref"][data-i="1"]').click()
        page.wait_for_function("document.querySelectorAll('#refGrid .ref').length === 1")
        assert "✓" in page.locator('#batchStrip button[data-act="ref"][data-i="1"]').inner_text()
        assert "✓" not in page.locator('#batchStrip button[data-act="ref"][data-i="2"]').inner_text()
        # 加入的那张必须就是第 2 号候选（候选条显示 thumb，参考图用原图，按目录 id 比对）
        entry_id_js = r"""el => {
            const d = decodeURIComponent(el.getAttribute('src') || '');
            const m = d.match(/gen_fake\/([^\/]+)\//);
            return m ? m[1] : null;
        }"""
        second_id = page.eval_on_selector(
            '#batchStrip .cand[data-i="1"] .thumb img', entry_id_js)
        ref_id = page.eval_on_selector("#refGrid .ref img", entry_id_js)
        assert second_id == ref_id, (second_id, ref_id)

        # 再点一次 = 移出
        page.locator('#batchStrip button[data-act="ref"][data-i="1"]').click()
        page.wait_for_function("document.querySelectorAll('#refGrid .ref').length === 0")

        # ---- 4. 单张「入库」：只入库被点的那张，再点一次取消 ----
        # 先记下第 3 号候选的 entry id，后面按 id 判断「只入库了这一张」
        batch_data = json.loads(urllib.request.urlopen(base + "/api/batch?id=" + batch_id).read())
        id_by_variant = {e["variant"]: e["id"] for e in batch_data["entries"]}

        page.locator('#batchStrip button[data-act="lib"][data-i="2"]').click()
        page.wait_for_function(
            "document.querySelector('#batchStrip button[data-act=\"lib\"][data-i=\"2\"]')"
            ".innerText.includes('✓')", timeout=20000)
        assert "1 已入库" in page.locator("#batchSum").inner_text(), \
            page.locator("#batchSum").inner_text()

        refs = json.loads(urllib.request.urlopen(base + "/api/refs").read())["refs"]
        collected_ids = {r["id"] for r in refs if r["group"] == "已收藏"}
        assert id_by_variant[3] in collected_ids, (id_by_variant[3], collected_ids)
        # 同批其它三张不能被顺手入库
        assert not ({id_by_variant[1], id_by_variant[2], id_by_variant[4]} & collected_ids)
        page.screenshot(path=str(out / "21-batch-toggles.png"), full_page=True)

        page.locator('#batchStrip button[data-act="lib"][data-i="2"]').click()
        page.wait_for_function(
            "!document.querySelector('#batchStrip button[data-act=\"lib\"][data-i=\"2\"]')"
            ".innerText.includes('✓')", timeout=20000)
        refs = json.loads(urllib.request.urlopen(base + "/api/refs").read())["refs"]
        collected_ids = {r["id"] for r in refs if r["group"] == "已收藏"}
        assert id_by_variant[3] not in collected_ids
        gen_ids = {r["id"] for r in refs if r["group"] == "生成结果"}
        assert id_by_variant[3] in gen_ids, "取消入库后图应该还在生成结果里"

        # ---- 5. 点第 4 张 → 大图切过去 ----
        first_src = page.eval_on_selector("#shot img", "el => el.getAttribute('src')")
        page.locator('#batchStrip .cand[data-i="3"] .thumb').click()
        page.wait_for_function(
            "document.querySelector('#shot img').getAttribute('src') !== %s"
            % json.dumps(first_src), timeout=10000)
        fourth = page.eval_on_selector("#shot img", entry_id_js)
        cand_fourth = page.eval_on_selector(
            '#batchStrip .cand[data-i="3"] .thumb img', entry_id_js)
        assert fourth == cand_fourth, (fourth, cand_fourth)
        assert "on" in page.locator('#batchStrip .cand[data-i="3"]').get_attribute("class")

        # ---- 6. 刷新 → 自动恢复这一批 ----
        page.reload(wait_until="networkidle")
        page.wait_for_function(
            f"document.querySelectorAll('#batchStrip .cand').length === {BATCH_N}", timeout=30000)
        assert page.locator("#shot img").count() == 1
        page.screenshot(path=str(out / "22-batch-reload.png"), full_page=True)

        # ---- 7. 台账：一批只占一行（不是每张一行） ----
        batch_rows = page.eval_on_selector_all(
            "#ledger .ent", "els => els.map(e => e.dataset.key)")
        assert batch_rows.count(batch_id) == 1, f"批次在台账里应只占一行：{batch_rows}"
        assert page.locator("#ledger .ent .bch").count() >= 1
        # 汇总也要按「生成次数」算：这一批 4 张只算 1 次生成
        ledger_now = json.loads(urllib.request.urlopen(base + "/api/ledger").read())
        today = ledger_now["summary"]["today"]
        groups_today = [g for g in ledger_now["groups"]
                        if (g.get("ts") or "").startswith(
                            __import__("datetime").date.today().isoformat())]
        assert today["calls"] == len([g for g in groups_today if g["ok_count"]]), \
            f"今日生成次数应等于成功组数：{today['calls']} vs {len(groups_today)}"
        assert today["api_requests"] == today["images"], "请求数应等于出图数"
        assert today["api_requests"] - today["calls"] >= BATCH_N - 1, \
            "批量存在时 请求数 必须明显大于 生成次数"
        page.screenshot(path=str(out / "23-ledger-grouped.png"), full_page=True)

        page.locator("#ledger .ent").first.click()
        # 批量行点开就是这一批的候选条，不再是单条记录详情
        page.wait_for_function(
            f"document.querySelectorAll('#batchStrip .cand').length === {BATCH_N}", timeout=30000)

        # ---- 8. 服务端 /api/batch 直接查 ----
        data = json.loads(urllib.request.urlopen(base + "/api/batch?id=" + batch_id).read())
        assert data["ok"] and data["ok_count"] == BATCH_N
        assert [e["variant"] for e in data["entries"]] == [1, 2, 3, 4]

        # ---- 9. /api/ledger 的分组不许把一批拆成多行 ----
        ledger = json.loads(urllib.request.urlopen(base + "/api/ledger").read())
        hit = [g for g in ledger["groups"] if g["batch"] == batch_id]
        assert len(hit) == 1, f"批次应聚成一组：{len(hit)}"
        assert hit[0]["variant_count"] == BATCH_N
        assert len(hit[0]["entries"]) == BATCH_N
        # 汇总：calls 按组数、api_requests 按条数
        assert ledger["summary"]["all"]["calls"] < ledger["summary"]["all"]["api_requests"], \
            "批量存在时 生成次数 必须小于 请求次数"

        browser.close()

    report = {
        "ok": not errors,
        "console_errors": errors,
        "batch": batch_id,
        "variants": [e["variant"] for e in data["entries"]],
        "screenshots": [str(p.relative_to(ROOT)) for p in sorted(out.glob("2*.png"))],
    }
    (out / "report-batch.json").write_text(json.dumps(report, ensure_ascii=False, indent=2),
                                           encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
