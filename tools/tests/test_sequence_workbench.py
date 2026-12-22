"""Safety/format contracts tested only in temporary folders."""
import hashlib
import json
from pathlib import Path
import sys
from zipfile import ZipFile

from PIL import Image
import pytest

TOOLS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOOLS))
import _apply_sheet_frames as adapter
import sequence_batch as batches
import sheet_studio_server as studio
import sheet_cutter


def bundle(root, side=300):
    src = root / "docs/refs/ai/kframes/demo"
    src.mkdir(parents=True)
    seq = []
    for i in range(6):
        p = src / f"walk_{i}.png"
        im = Image.new("RGBA", (side, side))
        for xy in ((0, 0), (side-1, side-1), (side//3+i, side//3)):
            im.putpixel(xy, (200, i*30, 40, 255))
        im.save(p)
        seq.append({"file": p.name, "index": i, "hold": i+1, "duration": i+1})
    (src / "durations.json").write_text(json.dumps({"walk": {"fps": 12, "speed": 12, "loop": True, "frames": seq}}))
    return src


def fixture(root):
    src = root / "docs/refs/ai/sheet_frames/demo"
    src.mkdir(parents=True)
    dst = root / adapter.FRAME_DIR
    dst.mkdir(parents=True)
    refs, actions, durations = [], [], {}
    for a in ("idle", "atk1"):
        frames, seq = [], []
        for i in range(2):
            fn = f"{a}_{i}.png"
            Image.new("RGB", (300, 300), (0,i,0)).save(dst / ("ori_"+fn))
            Image.new("RGB", (300, 300), (210,0,i)).save(src / fn)
            refs.append(f'[ext_resource type="Texture2D" path="res://{adapter.FRAME_DIR}/ori_{fn}" id="{a}_{i}"]')
            frames.append('{"duration": 1.0,\n"texture": ExtResource("'+a+'_'+str(i)+'")}')
            seq.append({"file":fn,"index":i,"hold":i+2,"duration":i+2})
        durations[a]={"frames": seq,"fps":12,"speed":12}
        actions.append('"frames": ['+", ".join(frames)+'],\n"loop": true,\n"name": &"'+a+'",\n"speed": 8.0')
    scn=root/adapter.SCENE
    scn.parent.mkdir(parents=True)
    scn.write_text("\n".join(refs+actions),encoding="utf8")
    (src/"durations.json").write_text(json.dumps(durations))
    return src, durations


def snapshot(root):
    return {p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in root.rglob("*") if p.is_file()}


@pytest.mark.parametrize("case", ["preview","size","absent","count","target","driver","order","hold","unexpected-action"])
def test_preflight_writes_nothing(tmp_path,case):
    src,d=fixture(tmp_path)
    opts=["--id","demo","--apply","--frames"]
    if case=="preview":opts=["--id","demo"]
    if case=="size":Image.new("RGB",(80,80)).save(src/"atk1_1.png")
    if case=="absent":(src/"atk1_1.png").unlink()
    if case=="count":d["atk1"]["frames"].pop()
    if case=="target":
        p=tmp_path/adapter.SCENE;p.write_text(p.read_text().replace('ExtResource("atk1_0")','ExtResource("idle_0")'))
    if case=="driver":opts.append("--timing")
    if case=="order":d["atk1"]["frames"].reverse()
    if case=="hold":d["atk1"]["frames"][1]["duration"]=float("nan")
    if case=="unexpected-action":d["other"]=d.pop("atk1")
    (src/"durations.json").write_text(json.dumps(d))
    old=snapshot(tmp_path)
    assert adapter.main(opts,tmp_path)==(0 if case=="preview" else 2)
    assert snapshot(tmp_path)==old


def test_apply_undo_and_protect_later_edits(tmp_path):
    src,d=fixture(tmp_path); del d["atk1"]
    (src/"durations.json").write_text(json.dumps(d))
    old=snapshot(tmp_path)
    assert adapter.main(["--id","demo","--frames","--timing","--apply"],tmp_path)==0
    journal=next((tmp_path/adapter.BACKUPS).iterdir()).name
    applied=snapshot(tmp_path)
    assert applied[adapter.SCENE]!=old[adapter.SCENE]
    assert adapter.main(["--rollback",journal],tmp_path)==0
    assert snapshot(tmp_path)==applied
    dest=tmp_path/adapter.FRAME_DIR/"ori_idle_0.png"
    saved=dest.read_bytes();dest.write_bytes(b"later manual edit")
    assert adapter.main(["--rollback",journal,"--apply"],tmp_path)==2
    assert dest.read_bytes()==b"later manual edit"
    dest.write_bytes(saved)
    assert adapter.main(["--rollback",journal,"--apply"],tmp_path)==0
    assert all(snapshot(tmp_path)[k]==v for k,v in old.items())


@pytest.mark.parametrize("size",[80,300])
def test_source_roundtrip_atomic_batch(tmp_path, monkeypatch, size):
    monkeypatch.setattr(studio,"ROOT",tmp_path)
    source=bundle(tmp_path,size)
    layout=studio.default_layout(studio.analyze(source))
    target=tmp_path/"batches"
    m,d=batches.publish(layout,source,target)
    m2,_=batches.publish(layout,source,target)
    assert m["batch"]!=m2["batch"] and m["frameCount"]==6
    assert m["width"]==m["height"]==size
    assert [f["hold"] for f in m["clips"][0]["frames"]]==list(range(1,7))
    with ZipFile(target/m["batch"]/"sequence.zip") as z:
        assert not z.testzip() and json.loads(z.read("manifest.json"))==m
        assert not any(i.startswith(("/", "\\")) for i in z.namelist())
    for f in m["clips"][0]["frames"]:
        with Image.open(source/f["file"]) as a, Image.open(target/m["batch"]/f["file"]) as b:
            assert a.tobytes()==b.tobytes()
    (source/"walk_3.png").unlink(); old=set(target.iterdir())
    with pytest.raises(ValueError):batches.publish(layout,source,target)
    assert set(target.iterdir())==old
    with pytest.raises(ValueError):sheet_cutter.analyze_bundle(source)
