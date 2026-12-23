"""Offline export gate for the HD-2D landmark library; run under Blender 4.5 LTS.
Reimports the actual shipping GLBs, tests geometry/pivots/materials and fallback renders.
Usage: blender -b -t 2 --python-exit-code 2 -P tools/hd2d/check_landmarks.py
"""
import json
import struct
from pathlib import Path
import bpy

ROOT=Path(__file__).resolve().parents[2]
LIB=ROOT/"art/hd2d/landmarks"


def check_asset(z):
    path=LIB/("zone_%02d.glb"%z); png=path.with_suffix(".png")
    data=path.read_bytes()
    magic,version,size,jlen,jtype=struct.unpack_from("<4sIIII",data)
    assert (magic,version,size,jtype)==(b"glTF",2,len(data),0x4e4f534a)
    info=json.loads(data[20:20+jlen])
    assert len(info["meshes"])==1 and not info.get("images") and not info.get("animations")
    assert not any("uri" in b for b in info["buffers"])
    assert len(info["meshes"][0]["primitives"])<=5 and len(data)<=90000
    bpy.ops.wm.read_factory_settings(use_empty=True)
    assert "FINISHED" in bpy.ops.import_scene.gltf(filepath=str(path))
    objs=[o for o in bpy.context.scene.objects if o.type=="MESH"]
    assert len(objs)==1
    ob=objs[0]; mesh=ob.data; mesh.calc_loop_triangles()
    assert not any(t.area<1e-9 for t in mesh.loop_triangles),(z,"degenerate triangles")
    v=[ob.matrix_world @ x.co for x in mesh.vertices]
    lo=[min(p[a] for p in v) for a in range(3)]
    hi=[max(p[a] for p in v) for a in range(3)]
    dims=[b-a for a,b in zip(lo,hi)]
    assert 1.2<dims[0]<6 and 1<dims[1]<4 and 2.9<dims[2]<6,(z,dims)
    assert abs(lo[2])<.09,(z,lo[2])
    assert 200<len(mesh.loop_triangles)<1600
    im=bpy.data.images.load(str(png)); assert list(im.size)==[256,256]
    rgba=list(im.pixels); alpha=rgba[3::4]
    solid=[i for i,a in enumerate(alpha) if a>.91]
    coverage=len(solid)/len(alpha)
    assert .07<coverage<.72 and alpha[0]<.002 and alpha[-1]<.002,(z,coverage)
    gry=sorted(.2126*rgba[4*i]+.7152*rgba[4*i+1]+.0722*rgba[4*i+2] for i in solid)
    l10,l90=gry[len(gry)//10],gry[len(gry)*9//10]
    assert l90-l10>.05,(z,l10,l90)
    print("PASS %02d: triangles=%d primitives=%d dims=%s grey_p10_p90=%.3f/%.3f silhouette=%.1f%%"%(
        z,len(mesh.loop_triangles),len(info["meshes"][0]["primitives"]),
        ",".join("%.2f"%n for n in dims),l10,l90,100*coverage))


if __name__=="__main__":
    for zone in range(1,13): check_asset(zone)
    print("12/12 real GLB reimports and 12/12 transparent plates passed.")
