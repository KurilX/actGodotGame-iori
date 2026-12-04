"""把帧表工作台导出的帧 + 时长表落到游戏里。

工作台（tools/sheet_studio_server.py，默认 8778）导出产物：
    docs/refs/ai/sheet_frames/<id>/
        atk1_0.png ... atk4_2.png     80×80 单帧（透明底，脚底中心对齐 40,78）
        durations.json                 每组每帧的 hold / duration / ms
        _contact.png                   总览

本脚本做两件事，都可单独关掉，默认**只试运行不写盘**：

  1. --frames：把 PNG 拷进 art/characters/ori/frames/，命名成 ori_<anim>_<n>.png，
     供游戏 SpriteFrames 读取（这就是帧对齐工作台 8777 认的目录，后续还能继续微调）。
  2. --timing：把 durations.json 的 duration 写进 scenes/player/player.tscn 的
     SpriteFrames 对应动画（Godot 里 duration 是「占几个 speed 单位」，
     所以 3 ticks 写 3.0；speed 用 durations.json 的 fps）。

    python tools/_apply_sheet_frames.py --id 20261201-170411-437871 --dry-run
    python tools/_apply_sheet_frames.py --id 20261201-170411-437871 --frames
    python tools/_apply_sheet_frames.py --id 20261201-170411-437871 --timing
    python tools/_apply_sheet_frames.py --id 20261201-170411-437871 --frames --timing
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EXPORT_ROOT = ROOT / "docs/refs/ai/sheet_frames"
GAME_FRAMES = ROOT / "art/characters/ori/frames"
PLAYER_TSCN = ROOT / "scenes/player/player.tscn"


def load_export(sheet_id: str) -> tuple[Path, dict, dict]:
    d = EXPORT_ROOT / sheet_id
    dur_path = d / "durations.json"
    if not dur_path.exists():
        raise SystemExit(f"找不到 {dur_path}；先在工作台点「导出 80×80 帧 + 时长表」")
    durations = json.loads(dur_path.read_text(encoding="utf-8"))
    layout_path = ROOT / "docs/refs/ai/sheet_studio.json"
    layout = json.loads(layout_path.read_text(encoding="utf-8")) if layout_path.exists() else {}
    return d, durations, layout


def plan_frames(export_dir: Path, durations: dict) -> list[tuple[Path, Path]]:
    pairs = []
    for anim, info in durations.items():
        for fr in info["frames"]:
            src = export_dir / fr["file"]
            if not src.exists():
                raise SystemExit(f"缺帧文件：{src}")
            dst = GAME_FRAMES / f"ori_{anim}_{fr['index']}.png"
            pairs.append((src, dst))
    return pairs


def patch_tscn_durations(text: str, durations: dict,
                         allow_partial: bool) -> tuple[str, list[str]]:
    """把每个动画块里每帧的 duration 改成 hold，speed 改成 fps。

    帧数对不上时默认**整组不动**并报错提示（不静默半写）；加 --allow-partial
    才允许只改前 N 帧、剩余帧保持原样。
    """
    notes = []
    for anim, info in durations.items():
        # 定位该动画的块：从 "name": &"<anim>" 往回找帧数组起点
        name_pat = re.compile(r'"name": &"%s",\s*\n\s*"speed": ([0-9.]+)' % re.escape(anim))
        m = name_pat.search(text)
        if not m:
            notes.append(f"跳过 {anim}：player.tscn 里没有这个动画")
            continue
        speed_old = float(m.group(1))
        speed_new = float(info["speed"])

        # 该动画块的起始：向前找最近的 "frames": [{
        header = text.rfind('"frames": [{', 0, m.start())
        if header < 0:
            notes.append(f"跳过 {anim}：找不到 frames 数组")
            continue
        block_end = text.find('}],', header)
        if block_end < 0:
            notes.append(f"跳过 {anim}：frames 数组没有闭合")
            continue
        block = text[header:block_end]
        durs = [float(x) for x in re.findall(r'"duration": ([0-9.]+)', block)]
        want = [float(f["duration"]) for f in info["frames"]]

        if len(durs) != len(want):
            if not allow_partial:
                notes.append(
                    f"跳过 {anim}：帧数不一致（tscn {len(durs)} / 导出 {len(want)}）。"
                    f"要么在工作台补齐帧，要么加 --allow-partial 只改前 {len(want)} 帧")
                continue
            if len(want) > len(durs):
                notes.append(f"跳过 {anim}：导出帧数比 tscn 多，需要先加帧")
                continue
            notes.append(f"{anim}：部分写入前 {len(want)} 帧（tscn 共 {len(durs)} 帧）")
            durs = want + durs[len(want):]
        else:
            notes.append(f"{anim}: speed {speed_old}→{speed_new}, durations {durs}→{want}")

        # 逐个替换 duration
        parts = block.split('"duration": ')
        rebuilt = parts[0]
        for i, p in enumerate(parts[1:]):
            _val, rest = p.split(",", 1)
            rebuilt += f'"duration": {durs[i]:.1f},' + rest
        text = text[:header] + rebuilt + text[block_end:]
        text = text[:m.start(1)] + f"{speed_new:.1f}" + text[m.end(1):]
    return text, notes


def emit_gd_thresholds(durations: dict) -> str:
    """生成 GDScript 片段：把 hold 表换算成「进度阈值」。

    重要：atk/heavy 这几段在 player.gd 里是 **progress 驱动**的
    （_animate_attack / _animate_heavy 用一串 if/elif 阈值挑帧），
    不是 SpriteFrames 自动播放，所以 durations.json 的 duration 对它们不生效。
    要让新帧时长真的进游戏，得把阈值换成这里算出来的值。
    """
    lines = ["# 由 tools/_apply_sheet_frames.py --emit-thresholds 生成",
             "# 粘进 src/player/player.gd 替换 _animate_attack 里对应的阈值表",
             ""]
    for anim, info in durations.items():
        total = max(1, info["total_ticks"])
        lines.append(f"# {anim}: {total} ticks @ {info['fps']}fps = {info['total_ms']}ms")
        cum = 0
        rows = []
        for i, fr in enumerate(info["frames"]):
            lo = cum / total
            cum += fr["hold"]
            hi = cum / total
            rows.append((i, lo, hi))
        # 反着写：progress >= 阈值 → 该帧（和现有代码风格一致）
        for i, lo, hi in reversed(rows):
            lines.append(f"#   frame {i}: progress {lo:.3f} ~ {hi:.3f}")
        lines.append("")
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--id", required=True)
    ap.add_argument("--frames", action="store_true", help="拷 80×80 帧进游戏帧目录")
    ap.add_argument("--timing", action="store_true", help="写 duration/speed 进 player.tscn")
    ap.add_argument("--allow-partial", action="store_true",
                    help="tscn 帧数比导出多时，只改前 N 帧（默认整组不动）")
    ap.add_argument("--emit-thresholds", action="store_true",
                    help="打印把 hold 表换算成 player.gd 进度阈值的片段（不写盘）")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    if args.emit_thresholds:
        _export_dir, durations, _layout = load_export(args.id)
        print(emit_gd_thresholds(durations))
        return 0

    if not args.frames and not args.timing:
        args.frames = args.timing = True

    export_dir, durations, layout = load_export(args.id)
    dry = args.dry_run
    tag = "（试运行，未写盘）" if dry else ""

    print(f"导出目录: {export_dir.relative_to(ROOT).as_posix()}{tag}")
    print(f"fps = {next(iter(durations.values()))['fps']}")

    if args.frames:
        pairs = plan_frames(export_dir, durations)
        for src, dst in pairs:
            print(f"  {'[dry] ' if dry else ''}{src.name} → {dst.relative_to(ROOT).as_posix()}")
            if not dry:
                GAME_FRAMES.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dst)
        print(f"帧：{len(pairs)} 张{tag}")

    if args.timing:
        text = PLAYER_TSCN.read_text(encoding="utf-8")
        new_text, notes = patch_tscn_durations(text, durations, args.allow_partial)
        for n in notes:
            print("  " + n)
        if new_text != text:
            if not dry:
                PLAYER_TSCN.write_text(new_text, encoding="utf-8")
            print(f"player.tscn：{'将更新' if dry else '已更新'}")
        else:
            print("player.tscn：无变化")

    if not dry:
        print("提示：Godot 需要重新导入 —— godot --headless --path . --import")
    return 0


if __name__ == "__main__":
    sys.exit(main())
