"""Immutable, transportable PNG sequences. No project destinations or gameplay imports."""
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import re
import tempfile
import unicodedata
import uuid
from zipfile import ZipFile, ZIP_STORED

from PIL import Image
import sheet_cutter

SCHEMA = "sequence-batch/v1"
ID = re.compile(r"[0-9a-f]{32}")
MAX_FRAMES = 512


def validate_layout(layout):
    groups = layout["groups"]
    if not groups or not 0 < float(layout["fps"]) <= 300:
        raise ValueError("empty groups or invalid fps")
    target = layout["target"]
    w, h = int(target["grid"]), int(target.get("grid_h") or target["grid"])
    if not (1 <= w <= 8192 and 1 <= h <= 8192) or not math.isfinite(float(target.get("base_scale", 1))):
        raise ValueError("invalid texture dimensions/scale")
    names = set()
    count = 0
    for group in groups:
        name = group["name"]
        if not re.fullmatch(r"[\w-][\w .-]{0,63}", name) or name.endswith((" ", ".")):
            raise ValueError("invalid clip name")
        key = unicodedata.normalize("NFC", name).casefold()
        if key in names:
            raise ValueError("duplicate clip name")
        names.add(key)
        frames = group["frames"]
        if not frames or any(not 1 <= int(f.get("hold", 1)) <= 60000 for f in frames):
            raise ValueError("empty clip or invalid hold")
        count += len(frames)
    if count > MAX_FRAMES or w*h*count > 64_000_000:
        raise ValueError("sequence exceeds 512 frames / 64 megapixels")
    return w, h, count


def publish(layout, source, root):
    w, h, count = validate_layout(layout)
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    batch_id = uuid.uuid4().hex
    with tempfile.TemporaryDirectory(dir=root, prefix=".making-") as tmp:
        out = Path(tmp) / "ready"
        result = sheet_cutter.render_layout(layout, source, out, dry=False)
        if len(result["frames"]) != count or any("error" in f for f in result["frames"]):
            raise ValueError("missing source frame or empty cut; no batch published")
        clips = []
        for name, clip in result["durations"].items():
            frames = []
            for f in clip["frames"]:
                fp = out / f["file"]
                with Image.open(fp) as im:
                    if im.size != (w, h):
                        raise ValueError("renderer dimensions differ from request")
                frames.append({"file": fp.name, "hold": f["hold"]})
            clips.append({"name": name, "fps": clip["fps"], "loop": clip["loop"], "frames": frames})
        manifest = {"schema": SCHEMA, "batch": batch_id, "source": Path(source).name,
                    "created": datetime.now(timezone.utc).isoformat(), "frameCount": count,
                    "width": w, "height": h, "target": "png-sequence", "clips": clips}
        (out / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf8")
        with ZipFile(out / "sequence.zip", "w", ZIP_STORED) as z:
            for fn in ["manifest.json", "durations.json", "_contact.png",
                       *(f["file"] for c in clips for f in c["frames"])]:
                z.write(out / fn, arcname=fn)
        out.rename(root / batch_id)
    return manifest, result["durations"]
