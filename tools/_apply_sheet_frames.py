"""Optional, local-only Iori adapter. The generic workbench never calls this CLI.
--id ID previews texture changes; add --apply to write exactly the validated plan.
--timing targets only SpriteFrames-driven clips. --rollback RUN also previews by default.
"""
import argparse
import hashlib
import io
import json
import math
import os
from pathlib import Path
import re
import sys
import tempfile
import uuid

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
FRAME_DIR = "art/characters/ori/frames"
SCENE = "scenes/player/player.tscn"
BACKUPS = ".godot/workbench-rollback"
# Explicitly allow known drivers; new/unknown clips require inspection before import.
DRIVERS = {k: "sprite-frames" for k in ("idle", "run")}
DRIVERS.update({k: "progress" for k in ("jump", "dash", "atk1", "atk2", "atk3", "atk4", "heavy1",
                                         "heavy2", "heavy3", "land", "gain", "hurt", "defeat")})
ACTION = re.compile(r'"frames":\s*\[(?P<frames>[^\]]*)\],\s*"loop":\s*(?:true|false),'
                    r'\s*"name":\s*&"(?P<name>\w+)",\s*"speed":\s*(?P<speed>[\d.eE+-]+)')
FRAME = re.compile(r'\{\s*"duration":\s*([\d.eE+-]+),\s*"texture":\s*ExtResource\("([^"]+)"\)\s*\}')
REF = re.compile(r'\[ext_resource[^\]\r\n]*?path="res://([^"]+)"[^\]\r\n]*?id="([^"]+)"[^\]]*\]')


def require(test, msg):
    if not test:
        raise ValueError(msg)


def located(root, name):
    dest = root / name
    require(dest.resolve() == dest and dest.is_relative_to(root), f"unexpected path: {name}")
    return dest


def token(value):
    require(isinstance(value, str) and re.fullmatch(r"[a-zA-Z0-9_-]{1,100}", value), "invalid ID")
    return value


def digest(data):
    return hashlib.sha256(data).hexdigest()


def dimensions(data):
    with Image.open(io.BytesIO(data)) as im:
        require(im.format == "PNG", "PNG required")
        im.load()
        return im.size


def positive(value):
    n = float(value)
    require(math.isfinite(n) and n > 0, "timing must be positive and finite")
    return n


def plan(root, batch, frames, timing):
    folder = located(root, f"docs/refs/ai/sheet_frames/{token(batch)}")
    durations = json.loads(located(root, str((folder / "durations.json").relative_to(root))).read_bytes())
    require(isinstance(durations, dict) and durations, "empty durations")
    scene = located(root, SCENE).read_bytes()
    text = scene.decode("utf-8")
    refs = {rid: path for path, rid in REF.findall(text)}
    clips = {}
    for m in ACTION.finditer(text):
        require(m["name"] not in clips, f"ambiguous clip: {m['name']}")
        clips[m["name"]] = m
    changes, replacements, notes = {}, [], []
    for name, info in durations.items():
        require(name in DRIVERS and name in clips, f"unknown action/driver: {name}")
        m = clips[name]
        members = list(FRAME.finditer(m["frames"]))
        require(not FRAME.sub("", m["frames"]).strip(" ,\r\n\t"), f"unsupported scene layout: {name}")
        seq = info["frames"]
        require(len(seq) == len(members) > 0, f"{name}: frame count mismatch ({len(seq)} vs {len(members)})")
        fps = positive(info["speed"])
        require(positive(info["fps"]) == fps, f"{name}: inconsistent fps")
        notes.append(f"{name}: {len(seq)} frames, driver={DRIVERS[name]}, speed {m['speed']} -> {fps:g}")
        if timing:
            require(DRIVERS[name] == "sprite-frames", f"{name}: progress-driven; holds are preview only; use --frames")
            replacements.append((*m.span("speed"), str(fps)))
        for i, (fr, member) in enumerate(zip(seq, members)):
            png = f"{name}_{i}.png"
            rel = f"{FRAME_DIR}/ori_{png}"
            require(fr["index"] == i and fr["file"] == png and refs.get(member[2]) == rel,
                    f"{name}[{i}]: sequence or scene target mismatch")
            src = located(root, str((folder / png).relative_to(root))).read_bytes()
            old = located(root, rel).read_bytes()
            source_size, target_size = dimensions(src), dimensions(old)
            require(source_size == target_size, f"{png}: source {source_size} != target {target_size}")
            hold = positive(fr["duration"])
            require(positive(fr["hold"]) == hold, f"{name}[{i}]: inconsistent hold")
            if frames and src != old:
                changes[rel] = (old, src)
            if timing:
                a, b = member.span(1)
                replacements.append((m.start("frames") + a, m.start("frames") + b, str(hold)))
        notes.append(f"  texture={target_size[0]}x{target_size[1]} px; holds={[f['hold'] for f in seq]}")
    for a, b, val in sorted(replacements, reverse=True):
        text = text[:a] + val + text[b:]
    new = text.encode("utf-8")
    if scene != new:
        changes[SCENE] = (scene, new)
    return changes, notes


def replace_file(path, data):
    with tempfile.NamedTemporaryFile(dir=path.parent, prefix=".workbench-", delete=False) as f:
        tmp = Path(f.name)
    try:
        tmp.write_bytes(data)
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def commit(root, changes):
    # Complete preflight before any writes. A recovery journal is durable before replacing any asset.
    for rel, (before, _) in changes.items():
        require(located(root, rel).read_bytes() == before, f"changed since preview: {rel}")
    if not changes:
        return None
    run = uuid.uuid4().hex
    journal = located(root, f"{BACKUPS}/{run}")
    journal.mkdir(parents=True, exist_ok=False)
    entries = []
    for n, (rel, (before, after)) in enumerate(changes.items()):
        (journal / str(n)).write_bytes(before)
        entries.append({"target": rel, "before": digest(before), "after": digest(after)})
    (journal / "plan.json").write_text(json.dumps(entries, indent=2), encoding="utf8")
    done = []
    try:
        for rel, (before, after) in changes.items():
            dst = located(root, rel)
            require(dst.read_bytes() == before, f"concurrent change: {rel}")
            replace_file(dst, after)
            done.append(rel)
    except BaseException:
        for rel in reversed(done):
            replace_file(located(root, rel), changes[rel][0])
        raise
    return run


def undo(root, run):
    folder = located(root, f"{BACKUPS}/{token(run)}")
    entries = json.loads(located(root, str((folder / "plan.json").relative_to(root))).read_bytes())
    changes = {}
    for n, entry in enumerate(entries):
        rel = entry["target"]
        require(rel == SCENE or re.fullmatch(FRAME_DIR + r"/ori_\w+_\d+\.png", rel), "invalid rollback target")
        old = located(root, str((folder / str(n)).relative_to(root))).read_bytes()
        now = located(root, rel).read_bytes()
        require(digest(old) == entry["before"], "invalid backup")
        if now == old:
            continue  # idempotent / recover an interrupted apply
        require(digest(now) == entry["after"], f"refusing to overwrite later change: {rel}")
        changes[rel] = (now, old)
    return changes


def main(argv=None, root=ROOT):
    ap = argparse.ArgumentParser(description=__doc__)
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("--id")
    src.add_argument("--rollback")
    ap.add_argument("--frames", action="store_true")
    ap.add_argument("--timing", action="store_true")
    ap.add_argument("--emit-thresholds", action="store_true", help="preview normalized hold intervals; never writes")
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--apply", action="store_true")
    mode.add_argument("--dry-run", action="store_true", help="preview (default)")
    args = ap.parse_args(argv)
    try:
        if args.rollback:
            require(not (args.frames or args.timing or args.emit_thresholds), "--rollback accepts no selectors")
            changes = undo(root, args.rollback)
        else:
            changes, notes = plan(root, args.id, args.frames or not args.timing, args.timing)
            print("\n".join(notes))
            if args.emit_thresholds:
                require(not args.apply, "threshold preview cannot apply")
                durations = json.loads((root / "docs/refs/ai/sheet_frames" / args.id / "durations.json").read_bytes())
                for k, v in durations.items():
                    holds = [f["hold"] for f in v["frames"]]
                    print(k, [round(sum(holds[:i])/sum(holds), 4) for i in range(len(holds)+1)])
                return 0
        for rel, (old, new) in changes.items():
            print(f"{rel}: {digest(old)[:12]} -> {digest(new)[:12]}")
        if args.apply:
            run = commit(root, changes)
            print("rollback ID:", run or "(unchanged)")
        else:
            print(f"PREVIEW: {len(changes)} changed files; zero writes. Use --apply to execute.")
        return 0
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print("BLOCKED:", exc, file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
