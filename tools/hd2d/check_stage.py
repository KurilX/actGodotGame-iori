"""Check actual reimport, material budget, grid joint, and view holes. Blender 4.5 LTS."""
import json
import struct
from pathlib import Path
import bpy

ROOT=Path(__file__).resolve().parents[2]
for z in range(1,13):
    path=ROOT/"art/hd2d/stage"/("zone_%02d.glb"%z)
    data=path.read_bytes()
    magic,version,total,json_size,json_type=struct.unpack_from("<4sIIII",data)
    assert (magic,version,total,json_type)==(b"glTF",2,len(data),0x4e4f534a)
    manifest=json.loads(data[20:20+json_size])
    assert len(manifest["meshes"])==1 and not manifest.get("images")
    assert len(manifest["meshes"][0]["primitives"])<=4 and len(data)<60000
    assert not any("uri" in b for b in manifest["buffers"])
    bpy.ops.wm.read_factory_settings(use_empty=True)
    assert "FINISHED" in bpy.ops.import_scene.gltf(filepath=str(path))
    objs=[o for o in bpy.context.scene.objects if o.type=="MESH"]
    assert len(objs)==1
    ob=objs[0];mesh=ob.data;mesh.calc_loop_triangles()
    assert not any(t.area<1e-10 for t in mesh.loop_triangles),(z,"zero area triangle")
    vv=[ob.matrix_world@p.co for p in mesh.vertices]
    bb=[(min(p[i] for p in vv),max(p[i] for p in vv)) for i in range(3)]
    assert abs(bb[0][0]+.5)<.002 and abs(bb[0][1]-.5)<.002,(z,"horizontal joint",bb)
    assert abs(bb[2][0])<.002 and abs(bb[2][1]-1)<.011,(z,"floor/ceiling datum",bb)
    assert -.25<bb[1][0]<-.12 and abs(bb[1][1])<.002,(z,"depth limit",bb)
    # Proof that arches etc. let rays actually pass and that the facade hits at multiple depths.
    ctx=bpy.context.evaluated_depsgraph_get()
    hits=[]
    for i in range(20):
        for j in range(20):
            hit,pos,*_=bpy.context.scene.ray_cast(ctx,(-.475+i*.05,-1,.025+j*.05),(0,1,0))
            if hit:hits.append(pos.y)
    hole=1-len(hits)/400
    assert .065<hole<.72 and max(hits)-min(hits)>.045,(z,"insufficient apertures/depth",hole)
    print("STAGE PASS %02d: %d triangles; %d bytes; %.3f m deep; %.1f%% open viewing rays"%(
        z,len(mesh.loop_triangles),len(data),-bb[1][0],100*hole),flush=True)
print("12/12 architectural GLB reimports passed.")
