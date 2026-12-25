"""Bake authored 6-cel clips without a network call. Original final shaded Ori cels
are articulation keys; preserve native proportions, palette & pivot. Six time samples
per route: entry, wind-up, contact, extension, release, recovery. 100px logical
sprites are displayed at the same 80px as the original 300px sources.
"""
from pathlib import Path
from PIL import Image
import json, math, hashlib
ROOT=Path(__file__).resolve().parents[2]
data=json.loads((ROOT/'levels/needle_routes.json').read_text('utf8'))
out=ROOT/'art/characters/ori/needle_forms'; out.mkdir(exist_ok=True)
frames=ROOT/'art/characters/ori/frames'
sources=['atk1_1','atk1_3','atk2_3','heavy2_4','heavy1_2','heavy1_4','heavy3_2','heavy3_4']
def load(name): return Image.open(frames/('ori_'+name+'.png')).convert('RGBA').resize((100,100),Image.Resampling.NEAREST)
poses=[load(n) for n in sources]
idle=load('idle_0'); jump=[load('jump_'+str(i)) for i in range(6)]
atlas=None; seen=set()
def pose(key,dx,fold,tilt,air,t):
    # Piecewise articulation: protect the face and tuft as a rigid mass,
    # displace the waist separately from the planted foot; in midair tuck
    # the two legs differently. No uniform resize/rotate of the character.
    im=Image.new('RGBA',(100,100)); read=key.load(); put=im.load()
    # Inverse sample every output row. Forward splatting leaves transparent
    # scanlines whenever the head and waist move away from one another.
    for side in range(2):
        shift=[]; mapped=[]
        for y in range(100):
            waist=max(0,min(1,(y-69)/19)); lower=max(0,min(1,(y-83)/16))
            shift.append(round(dx*(1-lower)+tilt*max(0,(74-y)/42)))
            tuck=fold*(.66 if side==0 else 1.0)*lower if air else 0
            mapped.append(y-tuck-max(0,fold*.26)*(1-waist))
        for py in range(100):
            if py<mapped[0] or py>mapped[-1]: continue
            y=min(range(100),key=lambda sy: abs(mapped[sy]-py))
            for x in (range(52) if side==0 else range(52,100)):
                px=x+shift[y]
                if 0<=px<100 and read[x,y][3]: put[px,py]=read[x,y]
    return im
clipdata=list(data['routes'])+[{'id':'hop','profile':'vault','word':'L','lane':'air','accent':0}]
for i,row in enumerate(clipdata):
    if i%10==0: atlas=Image.new('RGBA',(600,1000))
    p=data['profiles'][row['profile']]; air=row['lane']!='ground'; depth=len(row['word']); a=row['accent']
    # Preceding key physically flows into the next key: e.g. upward contact ->
    # shoulder-high return, thrust -> forward follow-through, downcut -> low recovery.
    prep=p['prep']; hit=p['impact']; back=[2,0,0,6,4,2,3,4][hit]
    start=(jump[1] if air else idle) if depth==1 else poses[(2*depth+(row['word'][-2]=='H')*3+prep)%8]
    keys=[start,poses[prep],poses[hit],poses[hit],poses[back],(jump[4] if air else poses[back])]
    if row['id']=='hop': keys=[jump[0],jump[1],jump[2],jump[3],jump[4],jump[5]]
    lean=max(-5,min(6,round(p['lunge']/7)))
    shifts=[0,-int(lean*.5),lean,lean+round(a/4),round(lean*.5),0]
    tilts=[0,-2 if lean>=0 else 2,2+round(a/3),3+round(a/3),1,0]
    folds=[1,4,8,10,6,2] if air else [0,4,0,0,3,0]
    clip=[]
    for j,key in enumerate(keys):
        img=pose(key,shifts[j],folds[j]+(depth//2 if j in (1,3) else 0),tilts[j],air,j)
        clip.append(img.tobytes())
        atlas.paste(img,(j*100,(i%10)*100))
    h=hashlib.sha256(b''.join(clip)).hexdigest()
    assert h not in seen,row['id']; seen.add(h)
    if i%10==9 or i==len(clipdata)-1: atlas.save(out/f'forms_{i//10}.png',optimize=True)
print(f'{len(seen)} distinct six-frame clips baked into {math.ceil(len(clipdata)/10)} lossless pages.')
