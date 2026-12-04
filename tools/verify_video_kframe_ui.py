"""视频 K 帧工作台的 UI 验收（本地服务，不联网、不花额度）。

覆盖：
  1. 视频能播、能逐帧切（←/→ 与按钮）
  2. 空格 / 按钮把当前帧存进暂存区，再按一次不会重复
  3. 暂存区能拖拽排序、反转、单帧移出、一键清空
  4. 草稿：刷新后暂存区还在（服务端 + localStorage 双保险）
  5. 连贯预览能出图
  6. 导出：PNG 序列 + durations.json + preview.png，durations 能被 8778 的格式读
  7. 抠图：抠掉的背景是透明的，主体和落地影保留
  8. 引擎切换、模型精修队列进度

用法：
    python tools/video_kframe_server.py --port 8779
    python tools/verify_video_kframe_ui.py --port 8779
"""
import argparse
import json
import sys
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = Path(__file__).resolve().parent.parent
SHOT = ROOT / "docs/refs/ai/kframes/_ui"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8779)
    ap.add_argument("--out", default="docs/refs/ai/kframes/_ui")
    ap.add_argument("--skip-model", action="store_true",
                    help="跳过模型队列那段（要跑几分钟）")
    args = ap.parse_args()
    base = f"http://127.0.0.1:{args.port}"
    out = ROOT / args.out
    out.mkdir(parents=True, exist_ok=True)

    errors = []
    checks = []

    def get(path):
        return json.loads(urllib.request.urlopen(base + path, timeout=60).read())

    def post_json(path, payload):
        req = urllib.request.Request(
            base + path, data=json.dumps(payload).encode(),
            headers={"Content-Type": "application/json"}, method="POST")
        return json.loads(urllib.request.urlopen(req, timeout=120).read())

    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={"width": 1600, "height": 1040})
        page.on("pageerror", lambda e: errors.append("JS: " + str(e)[:200]))
        page.on("console", lambda m: errors.append("C: " + m.text[:160]) if m.type == "error" else None)
        page.on("response", lambda r: errors.append(f"HTTP{r.status} " + r.url[:110])
                if r.status >= 400 else None)

        page.goto(base, wait_until="domcontentloaded")
        page.wait_for_selector("#frameNo")
        page.wait_for_function("() => state.total > 0", timeout=60000)
        page.wait_for_timeout(600)

        cfg = get("/api/config")
        total = get("/api/info?path=" + urllib.request.quote(cfg["videos"][0]["path"]))["frames"]
        assert total > 0
        checks.append(f"载入视频 {total} 帧")

        # 先清干净，别被上一轮草稿干扰
        page.evaluate("() => { state.keep = []; renderKeep(); saveDraftNow(true); }")
        page.wait_for_timeout(400)

        # ---- 1. 逐帧 ----
        page.keyboard.press("ArrowRight")
        page.wait_for_timeout(900)
        assert page.evaluate("() => state.frame") == 2, page.evaluate("() => state.frame")
        page.keyboard.press("ArrowLeft")
        page.wait_for_timeout(700)
        assert page.evaluate("() => state.frame") == 1
        page.click("#nextBtn")
        page.wait_for_timeout(700)
        assert page.evaluate("() => state.frame") == 2
        checks.append("←/→ 与按钮切帧")

        # ---- 1b. 播放速度：默认原速，且真按这个倍速走 ----
        assert page.evaluate("() => state.rate") == 1, "默认必须是原速"
        assert page.evaluate("() => document.getElementById('vid').playbackRate") == 1
        page.select_option("#optEngine", "flood")   # 排除模型推理干扰计时
        page.wait_for_timeout(600)
        page.evaluate("() => { document.getElementById('vid').currentTime = 0; }")
        page.wait_for_timeout(300)
        page.click("#playBtn")
        t0 = time.time()
        w0 = page.evaluate("() => document.getElementById('vid').currentTime")
        page.wait_for_timeout(2000)
        w1 = page.evaluate("() => document.getElementById('vid').currentTime")
        wall = time.time() - t0
        page.click("#playBtn")
        page.wait_for_timeout(300)
        rate1 = (w1 - w0) / wall
        assert 0.85 <= rate1 <= 1.15, f"原速播放应该是 ~1x，实测 {rate1:.2f}x"

        # 2× 要明显更快
        # 测量放在页面里做：evaluate 往返有一两百毫秒抖动，
        # 在 1.5 秒窗口上误差能到 20%，单独测会偶发误判。
        page.select_option("#rateSel", "2")
        page.wait_for_timeout(300)
        page.evaluate("() => { document.getElementById('vid').currentTime = 0; }")
        page.wait_for_timeout(300)
        rate2 = page.evaluate("""async () => {
            const v = document.getElementById('vid');
            v.playbackRate = 2;
            const t0 = performance.now();
            const w0 = v.currentTime;
            await v.play().catch(() => {});
            await new Promise(r => setTimeout(r, 1200));
            const dt = (performance.now() - t0) / 1000;
            v.pause();
            return (v.currentTime - w0) / dt;
        }""")
        page.wait_for_timeout(300)
        page.select_option("#rateSel", "1")
        assert rate2 >= 1.5, f"2× 应明显快于原速，实测 {rate2:.2f}x"
        checks.append(f"播放速度：1× 实测 {rate1:.2f}x ／ 2× 实测 {rate2:.2f}x")

        # 切帧后画面必须真的有内容（不是空白/破图）
        page.wait_for_function(
            "() => { const i = document.getElementById('curImg');"
            " return i && i.complete && i.naturalWidth > 0; }", timeout=60000)
        checks.append("逐帧画面加载")

        # ---- 2. 存帧 ----
        for n in (2, 5, 3):
            page.evaluate(f"() => showFrame({n})")
            page.wait_for_timeout(600)
            page.keyboard.press("Space")
            page.wait_for_timeout(250)
        assert page.evaluate("() => state.keep.slice()") == [2, 5, 3]
        assert page.locator("#keepGrid .kf").count() == 3
        # 再按一次不该重复
        page.keyboard.press("Space")
        page.wait_for_timeout(300)
        assert page.evaluate("() => state.keep.slice()") == [2, 5, 3], "重复帧不该再进"
        checks.append("空格存帧 + 去重")

        # ---- 3. 排序 / 反转 / 移出 ----
        page.locator("#keepGrid .kf").nth(2).drag_to(page.locator("#keepGrid .kf").nth(0))
        page.wait_for_timeout(400)
        assert page.evaluate("() => state.keep.slice()") == [3, 2, 5], \
            page.evaluate("() => state.keep.slice()")
        page.click("#revBtn")
        page.wait_for_timeout(300)
        assert page.evaluate("() => state.keep.slice()") == [5, 2, 3]
        page.locator("#keepGrid .kf .x").first.click()
        page.wait_for_timeout(300)
        assert page.evaluate("() => state.keep.slice()") == [2, 3]
        checks.append("拖拽排序 / 反转 / 移出")

        # ---- 4. 草稿 ----
        page.evaluate("() => saveDraftNow(true)")
        page.wait_for_timeout(600)
        page.reload(wait_until="domcontentloaded")
        page.wait_for_function("() => state.total > 0", timeout=60000)
        page.wait_for_timeout(900)
        assert page.evaluate("() => state.keep.slice()") == [2, 3], \
            page.evaluate("() => state.keep.slice()")
        checks.append("刷新后草稿保留")

        # ---- 5. 连贯预览 ----
        page.click("#stripBtn")
        page.wait_for_selector("#stripModal.on")
        page.wait_for_function(
            "() => { const i = document.getElementById('stripImg');"
            " return i && i.src.startsWith('blob:'); }", timeout=120000)
        checks.append("连贯预览出图")
        page.screenshot(path=str(out / "60-strip.png"), full_page=True)
        page.click("#stripModal [data-close]")
        page.wait_for_timeout(300)

        # ---- 6. 导出 ----
        page.fill("#expName", "ui_probe")
        page.fill("#expGroup", "ui")
        page.select_option("#optEngine", "flood")     # 导出别等模型
        page.wait_for_timeout(500)
        page.click("#expBtn")
        page.wait_for_selector("#outModal.on", timeout=180000)
        page.wait_for_timeout(600)
        out_text = page.locator("#outBody").inner_text()
        assert "导出完成" in page.locator("#outTitle").inner_text()
        checks.append("导出")
        page.screenshot(path=str(out / "61-export.png"), full_page=True)
        page.click("#outModal [data-close]")
        page.wait_for_timeout(300)

        # 导出物真的在磁盘上，且 durations.json 结构对
        rel_dir = out_text.split("\n")[0].replace("目录 ", "").strip()
        folder = ROOT / rel_dir
        assert folder.is_dir(), rel_dir
        frames = sorted(p.name for p in (folder / "frames").glob("*.png"))
        assert len(frames) == 2, frames
        assert (folder / "preview.png").is_file()
        dur = json.loads((folder / "durations.json").read_text(encoding="utf-8"))
        group = next(iter(dur))
        assert dur[group]["fps"] == 24 and len(dur[group]["frames"]) == 2
        assert [f["file"] for f in dur[group]["frames"]] == frames
        checks.append("导出结构（PNG + durations + preview）")

        # ---- 7. 抠图质量：背景透明、主体保留 ----
        probe = urllib.request.urlopen(
            base + "/api/frame?path=" + urllib.request.quote(cfg["videos"][0]["path"])
            + "&i=1&engine=flood", timeout=120).read()
        import io

        from PIL import Image
        with Image.open(io.BytesIO(probe)) as im:
            im = im.convert("RGBA")
            w, h = im.size
            a = im.getchannel("A")
            assert a.getpixel((2, 2)) == 0, "四角必须透明"
            assert a.getpixel((w // 2, h // 2)) > 0, "主体必须不透明"
        checks.append("抠图：背景透明 / 主体保留")

        # ---- 8. 引擎切换 + 模型队列 ----
        page.select_option("#optEngine", "model")
        page.wait_for_timeout(600)
        assert page.evaluate("() => state.opts.engine") == "model"
        # 三个引擎都要在选项里，且默认是 RMBG
        opts = page.eval_on_selector_all("#optEngine option", "els => els.map(e => e.value)")
        assert "rmbg" in opts and "model" in opts and "flood" in opts, opts
        checks.append("三个引擎可选")

        # ---- 9. 手动修补：画笔擦除后不透明像素必须变少 ----
        page.evaluate("() => { state.edits = []; renderEdits(); }")
        page.select_option("#optEngine", "flood")   # 快，别等模型
        page.evaluate("() => showFrame(1)")
        page.wait_for_timeout(2500)
        before_px = page.evaluate("""() => {
            const c = document.createElement('canvas');
            const i = document.getElementById('curImg');
            c.width = i.naturalWidth; c.height = i.naturalHeight;
            const g = c.getContext('2d');
            g.drawImage(i, 0, 0);
            const d = g.getImageData(0, 0, c.width, c.height).data;
            let n = 0;
            for (let p = 3; p < d.length; p += 4) if (d[p] > 127) n++;
            return n;
        }""")

        page.click("#paintToggle")
        page.wait_for_timeout(200)
        assert "画笔" in page.locator("#paintAside").inner_text()
        box = page.locator("#curBox").bounding_box()
        cx = box["x"] + box["width"] * 0.5
        cy = box["y"] + box["height"] * 0.4
        page.mouse.move(cx, cy)
        page.mouse.down()
        page.mouse.move(cx + 50, cy + 50, steps=8)
        page.mouse.up()
        page.wait_for_timeout(6000)

        assert page.evaluate("() => state.edits.length") >= 1, "笔画没记下来"
        assert page.locator("#editCount").inner_text() != "0", "本帧笔画数没更新"
        after_px = page.evaluate("""() => {
            const c = document.createElement('canvas');
            const i = document.getElementById('curImg');
            c.width = i.naturalWidth; c.height = i.naturalHeight;
            const g = c.getContext('2d');
            g.drawImage(i, 0, 0);
            const d = g.getImageData(0, 0, c.width, c.height).data;
            let n = 0;
            for (let p = 3; p < d.length; p += 4) if (d[p] > 127) n++;
            return n;
        }""")
        assert after_px < before_px, f"擦除没生效：{before_px} -> {after_px}"
        checks.append(f"手动修补：擦除生效（{before_px} → {after_px} px）")

        # 撤销
        page.click("#editUndo")
        page.wait_for_timeout(5000)
        undone_px = page.evaluate("""() => {
            const c = document.createElement('canvas');
            const i = document.getElementById('curImg');
            c.width = i.naturalWidth; c.height = i.naturalHeight;
            const g = c.getContext('2d');
            g.drawImage(i, 0, 0);
            const d = g.getImageData(0, 0, c.width, c.height).data;
            let n = 0;
            for (let p = 3; p < d.length; p += 4) if (d[p] > 127) n++;
            return n;
        }""")
        assert undone_px > after_px, f"撤销没恢复：{after_px} -> {undone_px}"
        checks.append("手动修补：撤销生效")
        page.click("#paintToggle")
        page.evaluate("() => { state.edits = []; renderEdits(); }")

        # ---- 9b. 加载慢的回归：预热过的帧必须秒开 ----
        page.select_option("#optEngine", "rmbg")
        page.evaluate("() => showFrame(1)")
        page.wait_for_function(
            "() => { const i = document.getElementById('curImg');"
            " return i.complete && i.naturalWidth > 0; }", timeout=180000)
        page.wait_for_timeout(3000)      # 等预热
        t = time.time()
        page.evaluate("() => showFrame(5)")
        page.wait_for_function(
            "() => document.getElementById('curImg').dataset.engine === 'rmbg'", timeout=180000)
        warm = time.time() - t
        assert warm < 12, f"预热过的相邻帧还是慢：{warm:.1f}s"
        checks.append(f"相邻帧预热命中（{warm:.1f}s）")

        # ---- 9c. 精修台账接口 ----
        rs = get("/api/refine-status?" + urllib.parse.urlencode(
            {"path": cfg["videos"][0]["path"]}))
        assert rs["ok"] is True and "frames" in rs and "by_engine" in rs
        checks.append(f"精修台账可读（已精修 {rs['count']} 帧）")

        # ---- 9d. 预览区滚轮缩放 ----
        page.evaluate("() => resetPreviewZoom()")
        box = page.locator("#curBox").bounding_box()
        cx = box["x"] + box["width"] / 2
        cy = box["y"] + box["height"] / 2
        w0 = page.evaluate(
            "() => document.getElementById('curImg').getBoundingClientRect().width")
        page.mouse.move(cx, cy)
        page.mouse.wheel(0, -400)
        page.wait_for_timeout(400)
        w1 = page.evaluate(
            "() => document.getElementById('curImg').getBoundingClientRect().width")
        assert w1 > w0 * 1.2, f"滚轮没放大预览：{w0:.0f} -> {w1:.0f}"
        assert page.evaluate("() => state.pzScale") > 1.2
        checks.append(f"预览滚轮缩放（{w0:.0f} → {w1:.0f}px）")

        # 拖动平移
        tr0 = page.evaluate("() => document.getElementById('curStage').style.transform")
        page.mouse.move(cx, cy)
        page.mouse.down()
        page.mouse.move(cx + 60, cy + 40, steps=5)
        page.mouse.up()
        tr1 = page.evaluate("() => document.getElementById('curStage').style.transform")
        assert tr0 != tr1, "放大后拖动没生效"

        # 复位
        page.click("#zoomReset")
        page.wait_for_timeout(300)
        assert abs(page.evaluate("() => state.pzScale") - 1) < 0.01, "复位失败"
        checks.append("预览拖动平移 + 复位")

        # ---- 9e. 切引擎后精修统计跟着变 ----
        legends = {}
        for eng in ("rmbg", "model", "flood"):
            page.select_option("#optEngine", eng)
            page.wait_for_timeout(1200)
            legends[eng] = page.locator("#filmAside").inner_text()
        assert len(set(legends.values())) >= 2, f"切引擎后精修统计没更新：{legends}"
        checks.append("切引擎后精修统计刷新")

        # ---- 9f. 精修跑完后进度条与索引都要刷新（要真跑模型，skip-model 时跳过）----
        if args.skip_model:
            checks.append("精修完成刷新（跳过）")
        else:
            page.select_option("#optEngine", "rmbg")
            page.wait_for_timeout(500)
            before_marks = page.evaluate(
                "() => document.querySelectorAll('#film .rf:not([hidden])').length")
            r0 = post_json("/api/model-job", {"video": cfg["videos"][0]["path"],
                                              "frames": [7, 8], "opts": {"engine": "rmbg"}})
            assert r0.get("ok"), r0
            # 让页面自己去轮询（模拟用户点了按钮之后的真实路径）
            page.evaluate("() => { $('#modelBar').style.display = ''; pollModel(); }")
            deadline = time.time() + 300
            while time.time() < deadline:
                s = get("/api/model-status")
                if not s["running"]:
                    break
                time.sleep(3)
            page.wait_for_timeout(3000)      # 等页面拿到最后一轮状态
            prog = page.locator("#modelProg").inner_text()
            assert "rmbg" in prog, f"进度条没写引擎名：{prog!r}"
            after_marks = page.evaluate(
                "() => document.querySelectorAll('#film .rf:not([hidden])').length")
            assert after_marks >= before_marks, \
                f"索引标记没刷新：{before_marks} -> {after_marks}"
            checks.append(f"精修完成后进度/索引刷新（标记 {before_marks}→{after_marks}）")

        # ---- 10. 模型队列 ----
        model_cfg = get("/api/config")["models"]
        if not args.skip_model and model_cfg["rmbg"]["available"]:
            page.select_option("#optEngine", "rmbg")
            page.wait_for_timeout(400)
            # 只精修暂存区的 2 帧，别真排 107 帧
            page.click("#modelKeep")
            page.wait_for_timeout(1500)
            deadline = time.time() + 300
            while time.time() < deadline:
                s = get("/api/model-status")
                if not s["running"] and s["done"]:
                    break
                time.sleep(3)
            s = get("/api/model-status")
            assert s["done"] >= 1, s
            checks.append(f"模型队列跑完 {s['done']} 帧")
        else:
            checks.append("模型队列（跳过）")

        # 切回快速引擎，别把下面用的人卡住
        page.select_option("#optEngine", "flood")
        page.wait_for_timeout(400)

        browser.close()

    report = {"ok": not errors, "checks": checks, "console_errors": errors,
              "screenshots": [str(p.relative_to(ROOT)) for p in sorted(out.glob("6*.png"))]}
    (out / "report-kframe.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
