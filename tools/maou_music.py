"""Install/verify the composer's official local-only loop files. No networking.
Use the visible download button at each source, in compliance with the site's quota.
"""
import argparse
import hashlib
from pathlib import Path
import shutil
import sys

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets/audio/maou"
TRACKS = {
    "07": ("深層で見た太陽", "1f20b1c9e391525124fc51c8b183363b5ac47fec9d81c343bace9b6b7b0803d6"),
    "08": ("旅路の音", "2f59155b465e109d0c1e903ec8d286bbc6f9138b962389f373c1c6d548f946ab"),
    "12": ("戦術的構想", "c251e442bc3dc96c02ad439dc974641941ee4c8a5a496558133da1d243d19229"),
    "13": ("新たな大地", "215a638d149acab2d2032c6f8e848959fe3acad3a9f2d4d48cbed3cd493c4abd"),
    "15": ("駆け抜ける戦場の嵐", "81fb0dbd4963f20efd6d5f0fec33e7d492fdd47720b10e9f841e33d1e1376efc"),
}

def name(i): return f"maou_loop_bgm_fantasy{i}.ogg"

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=["list", "install", "verify"])
    p.add_argument("download_folder", type=Path, nargs="?")
    opt = p.parse_args()
    if opt.action == "list":
        for i, (title, _) in TRACKS.items():
            print(f"{i}  {title}  https://maou.audio/bgm_fantasy{i}/  ->  {name(i)}")
        return 0
    if opt.action == "install" and not opt.download_folder: p.error("install requires a download folder")
    if opt.action == "verify" and opt.download_folder: p.error("verify uses the current project")
    src = opt.download_folder if opt.action == "install" else ASSETS
    failures = []
    for i, (_, checksum) in TRACKS.items():
        path = src / name(i)
        if not path.is_file():
            failures.append(f"Missing {path.name}: https://maou.audio/bgm_fantasy{i}/")
            continue
        with path.open("rb") as f:
            if f.read(4)!=b"OggS":
                failures.append(f"Not an Ogg stream: {path.name}")
                continue
            f.seek(0)
            if hashlib.sha256(f.read()).hexdigest()!=checksum:
                failures.append(f"Unexpected bytes: {path.name}. Use the official LOOP OGG, not the full mix.")
    if failures:
        print(*failures, sep="\n", file=sys.stderr)
        return 1
    if opt.action == "install":
        ASSETS.mkdir(parents=True, exist_ok=True)
        for i in TRACKS:
            source = src / name(i)
            target = ASSETS / name(i)
            if source.resolve()!=target.resolve(): shutil.copyfile(source, target)
    print("PASS: all five local loop masters match the approved source checksums.")
    return 0

if __name__ == "__main__": sys.exit(main())
