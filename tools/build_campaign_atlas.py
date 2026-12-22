"""Hand-authored field atlas. Compile the same collision/door data used by Godot and the offline atlas.
Run from any working directory: python tools/build_campaign_atlas.py [--check].
The old elevation strips stay as a stable benchmark for comparing new *walkable* lengths.
"""
from pathlib import Path
import argparse, json, math

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'levels/thread.json'
OUTPUT = ROOT / 'levels/campaign_atlas.json'
STEP, BASE = 88, 288
from hollow_geometry import compile_room
# id, display, short player-facing teach cue.
MECH = [('bell','残钟桥','踏钟台，光桥长明'),('spore','菌伞','踏上菌伞，借力高跳'),
        ('lift','铜炉','踏下铜台，炉桥上升'),('ice','薄冰','踏过薄冰，碎后再生'),
        ('tide','潮台','乘潮台，随水升落'),('sand','双沙井','停在沙井，穿到对岸'),
        ('vine','花梯','踏上花根，枝头成梯'),('wind','风眼','在风中跳，借风上升'),
        ('fold','折页桥','踏书印，书页转向'),('mirror','双镜','停在镜前，与镜中换位'),
        ('clock','时轮','踏时针，短暂停住转台'),('loom','双线织桥','触及两处线结，织成高桥')]
# Seams join regions after the later region is legitimately unlocked; these are independent
# from the chronological boss exits. Slots are allocated from the actual gallery surfaces.
SEAMS = [(0,2,1,1),(0,1,2,2),(1,2,3,1),(2,1,4,2),(2,2,5,1),(4,1,6,2),
         (3,2,7,1),(5,2,8,1),(7,2,9,1),(6,1,10,2),(8,2,11,1)]
def baseline(z,r,strip):
    n=len(strip); base=n*STEP
    if r!=3: base+=68*len(range(5,n-1,4))
    if r==0: base+=70
    if r==1: base+=62*min(9,n-4)
    if r==3 and z: base+=128+(80 if z%2 else 0)
    return base

def build():
    zones=json.loads(SOURCE.read_text(encoding='utf8'))
    rooms=[]
    for z,region in enumerate(zones):
        for r,strip in enumerate(region['maps']):
            old=baseline(z,r,strip)
            f=compile_room(z,r,old)
            f["name"]=region["rooms"][r]
            if z in (0,1) and r in (0,1):
                x=132
                c=min(f["geometry"]["beds"],key=lambda c:(abs((c[0]+.5)*f["geometry"]["cell"][0]-x),abs(c[1]-f["entry_cell"][1])))
                f["anchors"]["village"]=[x,c[2]]
            rooms.append(f)
    def join(a,slot,b,back,gate_a='open',gate_b='open'):
        da,db=rooms[a]['doors'],rooms[b]['doors']; ia,ib=len(da),len(db)
        da.append(dict(slot=slot,to=b,entry=10+ib,gate=gate_a))
        db.append(dict(slot=back,to=a,entry=10+ia,gate=gate_b))
    for z in range(12):
        h=z*4
        join(h,'fork',h+2,'west')
        join(h,'east',h+1,'west','knots')
        join(h+1,'east',h+3,'west','seals','boss')
        join(h+2,'east',h+1,'gallery','trial')
        join(h+2,'roof',h+3,'gallery','ribbon_seals','boss')
        join(h,'roof',h+3,'roof','won','boss')
        if z<11: join(h+3,'east',h+4,'west','boss','open')
    for a,r,b,s in SEAMS:
        ra,rb=a*4+r,b*4+s
        def seam(i):return 'seam2' if any(d['slot']=='seam1' for d in rooms[i]['doors']) else 'seam1'
        join(ra,seam(ra),rb,seam(rb),'region','region')
    rooms[-1]['doors'].append(dict(slot='east',to=48,entry=0,gate='boss'))
    return dict(version=2,step=STEP,base=BASE,mechanisms=MECH,rooms=rooms)

def encode(data):
    # One small diff hunk per room; no hand-editing generated output.
    head={k:v for k,v in data.items() if k!='rooms'}
    return json.dumps(head,ensure_ascii=False,separators=(',',':'))[:-1]+',"rooms":[\n'+',\n'.join(json.dumps(r,ensure_ascii=False,separators=(',',':')) for r in data['rooms'])+'\n]}\n'
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--check',action='store_true'); args=p.parse_args()
    data=build(); out=encode(data)
    if args.check: assert OUTPUT.read_text(encoding='utf8')==out,'atlas stale: run tools/build_campaign_atlas.py'
    else: OUTPUT.write_text(out,encoding='utf8')
    print(len(data['rooms']),'rooms,',sum(len(r['doors']) for r in data['rooms']),'portal endpoints')
