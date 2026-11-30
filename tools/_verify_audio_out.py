"""决定性音频输出验证：CDP WebAudio domain 抓 Godot 的真实输出电平。

用 Playwright CDP session 的 WebAudio domain 监听
audioNodeWillBeDestroyed / audioParam events，并直接读
AudioListener 位置等。更直接的做法：给 ctx.destination 之间
插一个 GainNode（劫持 Godot worklet 对 destination 的 connect）。
"""
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from playwright.sync_api import sync_playwright

INIT = """
window.__actxRef = null;
window.__nodes = [];
const OrigCtx = window.AudioContext || window.webkitAudioContext;
window.AudioContext = function(...args) {
    const ctx = new OrigCtx(...args);
    window.__actxRef = ctx;
    // 劫持 connect：任何节点 connect 到 destination 时，
    // 先经我们的 analyser
    const origConnect = AudioNode.prototype.connect;
    const orig = ctx.destination;
    const analyser = ctx.createAnalyser();
    analyser.fftSize = 512;
    window.__analyser = analyser;
    window.__buf = new Float32Array(analyser.fftSize);
    AudioNode.prototype.connect = function(target, ...rest) {
        if (target === orig && this !== analyser) {
            // 改道：node -> analyser -> destination
            origConnect.call(this, analyser, ...rest);
            origConnect.call(analyser, orig);
            return orig;
        }
        return origConnect.call(this, target, ...rest);
    };
    return ctx;
};
window.AudioContext.prototype = OrigCtx.prototype;
"""

with sync_playwright() as pw:
    b = pw.chromium.launch(args=["--autoplay-policy=no-user-gesture-required"])
    pg = b.new_page(viewport={"width": 1280, "height": 800})
    pg.add_init_script(INIT)
    logs = []
    pg.on("console", lambda m: logs.append(f"{m.type}: {m.text[:120]}"))
    pg.goto("http://127.0.0.1:8765/")
    pg.wait_for_timeout(9000)
    pg.mouse.click(640, 400)
    pg.wait_for_timeout(2000)
    pg.mouse.click(640, 350)
    pg.wait_for_timeout(1500)
    pg.mouse.click(640, 400)
    pg.wait_for_timeout(9000)
    # 读 analyser 电平（BGM 正在播放中）
    result = pg.evaluate("""() => {
        const an = window.__analyser;
        if (!an) return {err: 'no analyser hooked'};
        an.getFloatTimeDomainData(window.__buf);
        let peak = 0;
        for (const v of window.__buf) peak = Math.max(peak, Math.abs(v));
        const ctx = window.__actxRef;
        return {state: ctx.state, peak, note: peak > 0.001 ? 'AUDIO OUT' : 'SILENT'};
    }""")
    print("BGM 阶段:", result)
    # 再触发 SFX：按 J 攻击
    pg.keyboard.press("KeyJ")
    pg.wait_for_timeout(300)
    result2 = pg.evaluate("""() => {
        const an = window.__analyser;
        an.getFloatTimeDomainData(window.__buf);
        let peak = 0;
        for (const v of window.__buf) peak = Math.max(peak, Math.abs(v));
        return {peak, note: peak > 0.001 ? 'SFX AUDIBLE' : 'SFX SILENT'};
    }""")
    print("SFX 阶段:", result2)
    errs = [l for l in logs if "error" in l.lower()]
    print("errors:", errs if errs else "none")
    b.close()
