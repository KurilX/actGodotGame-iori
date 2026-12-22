"""Export an opt-in, checksum-verified game on the licensed build machine only."""
import argparse
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from maou_music import ROOT

TARGETS = {
    "web": ("Web (Maou Damashii)", "index.html"),
    "windows": ("Windows Desktop (Maou Damashii)", "actGame.exe"),
}


def run(*argv):
    subprocess.run(argv, cwd=ROOT, check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--godot", default="godot", help="Godot 4.7.2 editor executable")
    parser.add_argument("--target", choices=TARGETS, default="web")
    parser.add_argument("--pack-only", action="store_true", help="export only a PCK for local QA")
    args = parser.parse_args()
    # Do not create any release output, import, or run the exporter if any master fails.
    run(sys.executable, ROOT / "tools/maou_music.py", "verify")
    engine = shutil.which(args.godot)
    if engine is None:
        parser.error("Set --godot to the editor executable (use the console binary on Windows).")
    engine = str(Path(engine).resolve())
    base = (engine, "--headless", "--path", str(ROOT))
    run(*base, "--import")
    preset, entry = TARGETS[args.target]
    output_root = ROOT / "build/maou-release"
    output_root.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix=args.target + "-", dir=output_root))
    pack = folder / ("game.pck" if args.pack_only else Path(entry).with_suffix(".pck").name)
    if args.pack_only:
        run(*base, "--export-pack", preset, pack)
        expected = [pack]
    else:
        run(*base, "--export-release", preset, folder / entry)
        expected = [folder / entry, pack]
        if args.target == "web":
            js = folder / "index.js"
            run(sys.executable, ROOT / "tools/_patch_web_audio_119026.py", js)
            expected += [js, folder / "index.wasm"]
    missing = [p.name for p in expected if not p.is_file() or not p.stat().st_size]
    if missing:
        raise RuntimeError("Expected export files missing: " + ", ".join(missing))
    # Start from an empty directory: loose source files cannot hide omissions in the PCK.
    with tempfile.TemporaryDirectory(prefix=".pack-check-", dir=output_root) as isolated:
        probe = subprocess.run(
            [engine, "--headless", "--path", isolated, "--main-pack", pack,
             "--script", ROOT / "tools/verify_maou_export.gd", "--quit-after", "120"],
            cwd=isolated, capture_output=True,
        )
        print(probe.stdout.decode("utf-8", errors="replace"), end="")
        if probe.returncode or b"PASS licensed game pack" not in probe.stdout:
            print(probe.stderr.decode("utf-8", errors="replace"), file=sys.stderr, end="")
            raise RuntimeError("Game pack did not pass the isolated resource check.")
    print(f"Licensed game export: {folder}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except subprocess.CalledProcessError as exc:
        sys.exit(exc.returncode or 1)
