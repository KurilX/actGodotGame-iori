"""把工作台前端打包成可部署的静态站点（一份产物，两处部署）。

为什么需要这个脚本：

  5 个页面里都写死了 `/api/...` 这种**同源绝对路径**，本机直接跑服务时没错。
  但一旦放到服务器上按路径前缀分区（/kframe/、/arkgen/…），或者放到
  GitHub Pages 的子路径下，`/api` 就会指到错的 origin。

  所以构建期做一次机械替换：把 `'/api/` 换成 `API_BASE+'/api/`，
  并注入一个 __bench_config.js 定义 API_BASE。源码不动，替换可验证。

产物结构（dist/）：

    index.html            导航中心
    __bench_config.js     每页自己的 API_BASE（按目录生成不同内容）
    __bench_auth.js       密钥解锁逻辑
    kframe/index.html     视频 K 帧
    arkgen/index.html     Ark 生图
    sheet/index.html      帧表切帧
    align/index.html      帧对齐

用法：
    python tools/build_bench_frontend.py --out dist \
        --api-base-kframe '' --api-base-pages 'https://xxx.trycloudflare.com'
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
TOOLS = ROOT / "tools"

# 目录名 -> 源文件。目录名会变成 URL 路径段。
PAGES = {
    ".": "hub.html",
    "kframe": "video_kframe.html",
    "arkgen": "ark_gen_workbench.html",
    "sheet": "sheet_studio.html",
    "align": "frame_align_workbench.html",
}

# 兜底：页面里若还残留硬编码的 localhost 地址，构建时统一抹掉，
# 否则部署到公网后浏览器会去连访问者自己的 127.0.0.1。
LOCALHOST_RE = re.compile(r"https?://127\.0\.0\.1:\d{4,5}")


def rewrite_api_paths(html: str) -> tuple[str, int]:
    """把 '/api/ 形式的同源路径改成 API_BASE 前缀。

    只改**表达式位置**（引号包住的字符串字面量），不改 HTML 属性里的裸路径：
    属性里拼 `API_BASE+"/api/x"` 会渲染成字面量文本，反而更糟。
    这类位置在源码里已改成 JS 赋值（见 ark_gen_workbench 的 CSV 链接、
    video_kframe 的导出预览图），构建时会被普通字面量规则覆盖到。
    """
    n = 0
    html, c = re.subn(r"'/api/", "API_BASE+'/api/", html)
    n += c
    html, c = re.subn(r'"/api/', 'API_BASE+"/api/', html)
    n += c
    html, c = re.subn(r"`/api/", "`${API_BASE}/api/", html)
    n += c
    return html, n


def config_js(api_base: str, page: str) -> str:
    return (
        "/* 构建期生成：这个页面该去哪个 origin 找 API */\n"
        f"window.BENCH_PAGE = {json.dumps(page)};\n"
        f"window.API_BASE = {json.dumps(api_base)};\n"
    )


def build_one(src: Path, out_dir: Path, api_base: str, page: str,
              auth_src: Path, deep: bool) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    html = src.read_text(encoding="utf-8")

    html, api_hits = rewrite_api_paths(html)
    html, local_hits = LOCALHOST_RE.subn("", html)

    # 每个目录都会写一份 __bench_config.js / __bench_auth.js，
    # 所以页面一律引用**同目录**的这两个文件，不加 ../。
    # 早先用 ../ 结果子页面读到了根目录的 config，API_BASE 全变成 /bench，
    # 子页面的 /api/... 打到了导航中心的端口上。
    inject = (
        '<script src="__bench_config.js"></script>\n'
        '<script src="__bench_auth.js"></script>\n'
    )
    # 必须插在页面自己的脚本之前
    if "</head>" in html:
        html = html.replace("</head>", inject + "</head>", 1)
    else:
        html = inject + html

    (out_dir / "index.html").write_text(html, encoding="utf-8")
    (out_dir / "__bench_config.js").write_text(
        config_js(api_base, page), encoding="utf-8")

    if page == "align":
        shutil.copyfile(TOOLS / "sequence_editor.js", out_dir / "sequence_editor.js")

    # 鉴权脚本每个目录放一份，避免相对路径跑偏
    shutil.copyfile(auth_src, out_dir / "__bench_auth.js")

    return {"file": str(src.relative_to(ROOT)), "api_rewrites": api_hits,
            "localhost_removed": local_hits, "bytes": len(html)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="dist-bench")
    ap.add_argument("--mode", choices=("pages", "server", "local"), default="local",
                    help="部署形态：server 按 /bench/<id> 子路径；pages 用 --api-base；"
                         "local 走同源根路径（本机跑服务时用）")
    ap.add_argument("--api-base", default="",
                    help="pages 模式下的 API origin（如服务器隧道的 https 地址）")
    for d in ("kframe", "arkgen", "sheet", "align"):
        ap.add_argument(f"--api-base-{d}", default=None)
    args = ap.parse_args()

    out = (ROOT / args.out).resolve()
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)

    auth_src = TOOLS / "bench_auth_client.js"
    if not auth_src.is_file():
        raise SystemExit(f"缺少 {auth_src}")

    report = []
    for sub, name in PAGES.items():
        src = TOOLS / name
        if not src.is_file():
            raise SystemExit(f"缺少 {src}")

        # 决定这个页面的 API 前缀
        if args.mode == "server":
            # 服务器部署：页面在 /bench/<id>/ 下，API 在 /bench/<id>/api/...
            # 用绝对路径前缀（不是相对路径）——页面里有 <script src="../..">
            # 这类相对资源，两者混用会算错层级。
            base = "/bench" if sub == "." else f"/bench/{sub}"
        elif args.mode == "pages":
            # Pages 部署：页面在 https://<user>.github.io/<repo>/workbench/<id>/，
            # API 在服务器上，地址形如 https://<tunnel>/bench/<id>/api/...
            # 所以 --api-base 传「服务器根地址」，这里再拼 /bench/<id>。
            root = (args.api_base or "").rstrip("/")
            base = f"{root}/bench" if sub == "." else f"{root}/bench/{sub}"
        else:
            base = getattr(args, f"api_base_{sub}", None) if sub != "." else None
            if base is None:
                base = args.api_base
            base = (base or "").rstrip("/")

        deep = sub != "."
        dest = out if not deep else out / sub
        info = build_one(src, dest, base, sub, auth_src, deep)
        info["dir"] = sub if deep else "."
        info["api_base"] = base
        report.append(info)

    print(json.dumps({"out": str(out), "mode": args.mode, "pages": report},
                     ensure_ascii=False, indent=2))
    total = sum(p["api_rewrites"] for p in report)
    if total == 0:
        raise SystemExit("一个 /api/ 都没替换到 —— 页面结构变了，检查 rewrite_api_paths()")
    print(f"\n[ok] {len(report)} pages -> {out}  (共改写 {total} 处 API 路径)")


if __name__ == "__main__":
    main()
