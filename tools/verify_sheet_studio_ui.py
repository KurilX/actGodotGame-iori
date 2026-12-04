"""用 Playwright 验收帧表工作台（8778）。不联网、不调生图，只点本地服务。

覆盖：
  1. 自动切帧：12 格 / 4 组
  2. 默认按**原始分辨率**（画布按内容自动算，不是 80×80）
  3. 每帧拖动、缩放、方向键微调都改得动，且写回布局
  4. 每帧 hold（停留帧数）可调，组总 ticks 跟着变
  5. 播放预览真的在换帧（不是一帧卡死）
  6. 保存布局 → docs/refs/ai/sheet_studio.json 存在且内容对得上
  7. 导出帧 + durations.json + _contact.png（尺寸跟布局一致）

用法：
    python tools/verify_sheet_studio_ui.py [--port 8778]
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = Path(__file__).resolve().parent.parent
SHEET_ID = "20261201-170411-437871"
SHEET = f"docs/refs/ai/gen/{SHEET_ID}/raw.png"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8778)
    ap.add_argument("--out", default="art/screenshots/_sheet_studio")
    ap.add_argument("--sheet", default=SHEET)
    ap.add_argument("--id", default=SHEET_ID)
    args = ap.parse_args()

    base = f"http://127.0.0.1:{args.port}"
    out = ROOT / args.out
    out.mkdir(parents=True, exist_ok=True)
    errors: list[str] = []
    checks: dict[str, object] = {}

    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={"width": 1680, "height": 1060})
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: errors.append(str(e)))

        page.goto(base, wait_until="networkidle")
        page.wait_for_selector("#strip .thumb", timeout=120000)

        # ---- 1. 自动切帧 ----
        thumbs = page.locator("#strip .thumb").count()
        groups = page.locator("#groups button").count()
        state_txt = page.locator("#analyzeState").inner_text()
        checks["thumbs_in_group"] = thumbs
        checks["groups"] = groups
        checks["analyze_state"] = state_txt
        assert groups == 4, f"组数应 4，实际 {groups}"
        assert thumbs == 3, f"第一组应 3 帧，实际 {thumbs}"
        assert "2 行 × 6 列" in state_txt, state_txt
        # 默认必须是原始分辨率（画布按内容算，不是 80×80）
        assert "原分辨率" in state_txt, state_txt
        assert page.input_value("#sizeSel") == "native", page.input_value("#sizeSel")
        # 画布宽高比要跟内容画布一致（说明不是被压成正方形 80×80）
        board_w, board_h = page.evaluate(
            "() => [document.querySelector('#board canvas').width,"
            " document.querySelector('#board canvas').height]")
        group_size = page.evaluate("() => [state.layout.target.grid, state.layout.target.grid_h]")
        checks["native_canvas"] = {"board": [board_w, board_h], "target": group_size}
        assert group_size[0] > 300 and group_size[1] > 300, group_size
        assert abs(board_w / board_h - group_size[0] / group_size[1]) < 0.02, (
            board_w, board_h, group_size)
        # 画布不能撑爆视口
        vw = page.evaluate("() => innerWidth")
        assert board_w <= vw, (board_w, vw)
        page.screenshot(path=str(out / "01-loaded.png"), full_page=True)

        # ---- 2. 拖动 / 缩放 / 方向键 ----
        def cur_offsets():
            return (int(page.input_value("#offX")), int(page.input_value("#offY")),
                    float(page.input_value("#scaleR")) / 100)

        box = page.locator("#board").bounding_box()
        page.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
        page.mouse.down()
        page.mouse.move(box["x"] + box["width"] / 2 + 60, box["y"] + box["height"] / 2 + 36,
                        steps=6)
        page.mouse.up()
        ox, oy, sc = cur_offsets()
        assert ox != 0 and oy != 0, f"拖动没生效：{ox},{oy}"
        checks["drag_offset"] = [ox, oy]

        page.fill("#offX", "0")
        page.dispatch_event("#offX", "input")
        page.fill("#offY", "0")
        page.dispatch_event("#offY", "input")
        page.focus("#board")
        page.keyboard.press("ArrowRight")
        page.keyboard.press("ArrowRight")
        page.keyboard.press("ArrowUp")
        ox, oy, _ = cur_offsets()
        assert (ox, oy) == (2, -1), f"方向键微调不对：{ox},{oy}"
        checks["key_offset"] = [ox, oy]

        page.fill("#scaleR", "112")
        page.dispatch_event("#scaleR", "input")
        _, _, sc = cur_offsets()
        assert abs(sc - 1.12) < 1e-6, sc
        checks["scale"] = sc

        # 滚轮缩放
        page.hover("#board")
        page.mouse.wheel(0, -100)
        _, _, sc2 = cur_offsets()
        assert sc2 > sc, f"滚轮缩放没生效 {sc} -> {sc2}"
        checks["wheel_scale"] = sc2

        # ---- 3. hold（停留帧数）----
        # 先重置本组，避免上一次运行留下的布局影响断言
        page.click("#resetGroupBtn")
        page.fill("#holdIn", "3")
        page.dispatch_event("#holdIn", "input")
        group_label = page.locator("#groups button").first.inner_text()
        checks["group_label_after_hold"] = group_label
        assert "5 ticks" in group_label, group_label   # 3 + 1 + 1 = 5
        thumb_hold = page.locator("#strip .thumb").first.locator(".hold").inner_text()
        assert thumb_hold == "×3", thumb_hold
        checks["thumb_hold"] = thumb_hold

        page.locator("#strip .thumb").nth(1).click()
        page.fill("#holdIn", "1")
        page.dispatch_event("#holdIn", "input")
        page.locator("#strip .thumb").nth(2).click()
        page.fill("#holdIn", "1")
        page.dispatch_event("#holdIn", "input")
        page.locator("#strip .thumb").first.click()
        page.screenshot(path=str(out / "02-edited.png"), full_page=True)

        # ---- 4. 播放预览会换帧 ----
        page.click("#playBtn")
        page.wait_for_timeout(320)
        seen = set()
        for _ in range(12):
            seen.add(page.locator("#playState").inner_text())
            page.wait_for_timeout(60)
        page.click("#playBtn")
        checks["play_states"] = len(seen)
        assert len(seen) >= 2, f"播放没有换帧：{seen}"
        page.screenshot(path=str(out / "03-playing.png"), full_page=True)

        # ---- 5. 保存布局 ----
        page.click("#saveBtn")
        page.wait_for_function(
            "document.querySelector('#saveState').textContent.includes('已保存')",
            timeout=15000)
        layout_path = ROOT / "docs/refs/ai/sheet_studio.json"
        assert layout_path.exists(), "布局文件没写出来"
        layout = json.loads(layout_path.read_text(encoding="utf-8"))
        checks["layout_groups"] = [g["name"] for g in layout["groups"]]
        assert [g["name"] for g in layout["groups"]] == ["atk1", "atk2", "atk3", "atk4"]
        assert layout["groups"][0]["frames"][0]["hold"] == 3
        assert layout["sheet"] == args.sheet, layout["sheet"]

        # ---- 6. 导出 ----
        page.click("#exportBtn")
        page.wait_for_function(
            "document.querySelector('#saveState').textContent.includes('已导出')",
            timeout=120000)
        export_dir = ROOT / "docs/refs/ai/sheet_frames" / args.id
        assert (export_dir / "durations.json").exists()
        assert (export_dir / "_contact.png").exists()
        files = sorted(p.name for p in export_dir.glob("*.png"))
        checks["export_files"] = len(files)
        assert len([f for f in files if f != "_contact.png"]) == 12, files
        durations = json.loads((export_dir / "durations.json").read_text(encoding="utf-8"))
        checks["durations_total_ticks"] = {k: v["total_ticks"] for k, v in durations.items()}
        assert durations["atk1"]["total_ticks"] == 5
        assert durations["atk1"]["frames"][0]["hold"] == 3
        # 导出的 PNG 尺寸必须跟布局里的画布一致（不是被偷偷压成 80×80）
        from PIL import Image as _Image
        w_exp = int(layout["target"]["grid"])
        h_exp = int(layout["target"].get("grid_h") or w_exp)
        png_w, png_h = _Image.open(export_dir / "atk1_0.png").size
        checks["export_png_size"] = [png_w, png_h]
        assert (png_w, png_h) == (w_exp, h_exp), (png_w, png_h, w_exp, h_exp)
        assert png_w > 300, f"默认规格不该是 80×80：{png_w}×{png_h}"
        page.screenshot(path=str(out / "04-exported.png"), full_page=True)

        browser.close()

    report = {"ok": not errors, "console_errors": errors, "checks": checks}
    (out / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2),
                                     encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
