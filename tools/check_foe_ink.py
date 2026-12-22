"""Bestiary art audit, including source canvas dimensions, alpha, frame duplicates and grounding.
Usage: python -B tools/check_foe_ink.py [--manifest .godot/foe-ink-review/roster.json].
Optional --base BASE compares the original fixed canvases with the specified Git revision.
"""
import argparse,hashlib,json,subprocess,struct,sys
from collections import defaultdict
from pathlib import Path
from draw_foe_ink import ROOT,A,entries
from foe_ink_pixels import Raster
def audit(base=None):
    rows=[];errors=[];groups=defaultdict(list);masks=defaultdict(list)
    base_sizes={}
    if base:
        paths=[p.relative_to(ROOT).as_posix() for p,*_ in entries() if 'foe_motion' not in p.parts]
        refs=[base+':'+s for s in paths]
        data=subprocess.run(['git','cat-file','--batch'],cwd=ROOT,input=('\n'.join(refs)+'\n').encode(),stdout=subprocess.PIPE,check=True).stdout
        pos=0
        for path in paths:
            e=data.index(b'\n',pos);parts=data[pos:e].split()
            if len(parts)!=3:errors.append('base does not contain '+path);pos=e+1;continue
            size=int(parts[2]);pos=e+1;base_sizes[path]=struct.unpack('>II',data[pos+16:pos+24]);pos+=size+1
    for path,z,r,phase,t,old,(w,h),target in entries():
        rel=path.relative_to(ROOT).as_posix();im=Raster.read(path);cols={c for rr in im.r for c in rr}
        if (im.w,im.h)!=(w,h) or (rel in base_sizes and base_sizes[rel]!=(im.w,im.h)):errors.append('canvas: '+rel)
        if {c[3] for c in cols}!={0,255}:errors.append('alpha: '+rel)
        if not(4<len(cols)<=24):errors.append('palette: '+rel)
        box=im.box();b=target[3]
        if b-box[3]>2 or b<box[3]:errors.append('lost foot anchor: '+rel)
        tag='classic:'+old if old else 'z%02dr%d'%(z,r)
        motion=path.stem.rsplit('_',2)[1] if old else 'keys'
        digest=hashlib.sha256(path.read_bytes()).hexdigest()
        groups[(tag,motion)].append((rel,digest))
        if not old and phase=='idle':
            silhouette=im.crop(box).size(28,28)
            mask=bytes(c[3] for row in silhouette.r for c in row)
            masks[mask].append(rel)
        rows.append(dict(asset=rel,identity=tag,pose=phase if not old else path.stem,canvas=[w,h],bounds=list(box),
                         palette_colors=len(cols)-1,alpha='binary',sha256=digest))
    for (tag,motion),frames in groups.items():
        hashes=[h for _,h in frames]
        if len(set(hashes))==1 and len(hashes)>1:errors.append('no movement: '+tag+' '+motion)
        if motion=='keys' and len(set(hashes))<len(hashes):errors.append('duplicate authored keys: '+tag+' '+str(len(hashes)-len(set(hashes))))
    for v in masks.values():
        if len(v)>1:errors.append('identical standing masks '+str(v))
    if len(rows)!=416 or len({r['identity'] for r in rows})!=52:errors.append('wrong roster/pose count')
    return rows,errors
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--base');p.add_argument('--manifest',type=Path);args=p.parse_args()
    rows,err=audit(args.base)
    if args.manifest:
        args.manifest.parent.mkdir(parents=True,exist_ok=True);args.manifest.write_text(json.dumps(rows,indent=1)+'\n',encoding='utf-8')
    print('%d sprite frames / %d distinct enemies / %d audit errors'%(len(rows),len({r['identity'] for r in rows}),len(err)))
    for s in err:print(s)
    sys.exit(bool(err))
