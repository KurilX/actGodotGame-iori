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
# Room-specific terrain cross sections, west to east. Vault layouts are separate from ground.
# Compact, flat duel forecourts lead out into terraced sanctums after each encounter.
CONTOURS = [
 ('002453120','012442350','003521130','000003210'),
 ('002316420','014245310','002563210','000002430'),
 ('000254310','013632150','004134520','000003421'),
 ('013654120','025463210','002646210','000002431'),
 ('003211340','012304420','004101450','000001320'),
 ('000324530','003532410','002541630','000004210'),
 ('012441350','002563240','013153410','000002340'),
 ('003546210','025342650','003256430','000003450'),
 ('013532140','024613520','003415620','000004320'),
 ('002562350','023614450','004126530','000003421'),
 ('014253610','013651420','003614520','000002510'),
 ('002456310','025314650','012654320','000004531'),
]
# Gallery plans: independent entry/exit positions in each room, not random noise.
# Each is a low traverse that climbs from the floor, a roof path reached from the traverse,
# and a floor-level opening for dropping back rather than walking dead-end corridors.
VAULTS = [
 ('A','B','D','F'),('C','A','E','G'),('D','F','B','H'),('E','C','H','B'),
 ('F','G','A','C'),('H','E','C','D'),('B','H','F','A'),('G','D','B','E'),
 ('C','F','G','H'),('E','B','D','F'),('D','A','H','G'),('H','G','E','C')]
# Lower galleries (fractional endpoints), then one high bridge section.
SPAN = {'A':(.06,.54,.61,.96,.24,.78),'B':(.04,.38,.44,.92,.14,.73),
        'C':(.12,.62,.70,.95,.34,.88),'D':(.03,.43,.53,.97,.20,.76),
        'E':(.07,.36,.43,.98,.18,.68),'F':(.11,.48,.56,.91,.29,.86),
        'G':(.04,.57,.65,.95,.15,.82),'H':(.09,.42,.49,.94,.25,.77)}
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

def terrain(z,r,n):
    def sample(s,i):
        u=i*(len(s)-1)/(n-1); k=int(u)
        return round(int(s[k])*(1-u+k)+int(s[min(k+1,len(s)-1)])*(u-k))
    raw=CONTOURS[z][r]
    # All ground steps can be jumped both ways without any unlocked skill.
    f=[0]*n
    for i in range(1,n):
        f[i]=max(f[i-1]-1,min(f[i-1]+1,sample(raw,i)))
    if r==3: f[:min(6,n)]=[0]*min(6,n)
    for i in range(1,n): f[i]=max(f[i-1]-1,min(f[i-1]+1,f[i]))
    f[0]=f[1]=0
    ys=[BASE-24*h for h in f]
    q=SPAN[VAULTS[z][r]]
    ledges=[]; low_y={}
    for lane,(a,b) in enumerate(zip(q[::2],q[1::2])):
        lo=max(1,round(a*(n-1))); hi=min(n-2,max(lo+2,round(b*(n-1))))
        if z==0 and r==0 and lane==0: lo=max(3,lo)  # free jump/dummy/village frontage
        heights=[]
        for i in range(lo,hi+1):
            k=min(i-lo,hi-i)
            if lane<2:
                y=ys[i]-min(132 if lane==1 else 108,40+28*k)
            else:
                # Both ends touch the lower gallery or have their own ascent.
                support=low_y.get(i,ys[i]); y=support-min(114,40+23*k)
            heights.append(y)
        # Limit both ascent directions to 36px. Connection to an end must stay within
        # a normal jump even where the main contour is rising steeply.
        for _ in range(2):
            for i in range(1,len(heights)): heights[i]=max(heights[i],heights[i-1]-36)
            for i in range(len(heights)-2,-1,-1): heights[i]=max(heights[i],heights[i+1]-36)
        for j,y in enumerate(heights):
            i=lo+j
            if lane<2: low_y[i]=y

            left=i*STEP+(5 if j else 9); width=STEP-(10 if 0<j<len(heights)-1 else 18)
            ledges.append([left,y,width,lane+1])
    return ''.join(map(str,f)),ledges

def build():
    zones=json.loads(SOURCE.read_text(encoding='utf8'))
    rooms=[]
    for z,region in enumerate(zones):
        for r,strip in enumerate(region['maps']):
            old=baseline(z,r,strip)
            best=None
            for n in range(13,70):
                floor,ledges=terrain(z,r,n)
                new=n*STEP+sum(p[2] for p in ledges)
                d=abs(new-old*4)
                if best is None or d<best[0]: best=(d,n,floor,ledges,new)
            _,n,floor,pads,new=best
            surface=lambda p:[p[0]+p[2]//2,p[1]]
            def ground(i): return [i*STEP+STEP//2,BASE-int(floor[i])*24]
            def pick(t,lane):
                select=[p for p in pads if p[3] in lane]
                return surface(min(select,key=lambda p:abs((p[0]+p[2]/2)/(n*STEP)-t)))
            left,right=ground(0),ground(n-1)
            anchors={'west':left,'east':right,'fork':pick(.20,(1,)),'gallery':pick(.63,(2,)),
                     'roof':pick(.43,(3,)),'seam1':pick(.77,(3,)),'seam2':pick(.30,(1,))}
            # Nodes used by the mechanism must be on real surfaces; signs stay clear of portals.
            first=ground(max(2,round((n-1)*(.58 if r==3 else .25))))
            twin=ground(min(n-3,max(round((n-1)*.77),first[0]//STEP+3)))
            lamps=[pick(.31,(1,)),pick(.70,(3,))]
            # The mirror is never the same landing as a world exit.
            raw_candidates=[surface(q) for q in pads if q[3] in (2,3)]
            mirror=max(raw_candidates,key=lambda pos:min(math.dist(pos,other) for other in anchors.values()))
            rooms.append(dict(mirror=mirror,id=z*4+r,floor=floor,ledges=pads,
                name=region['rooms'][r],old_walk=old,walk=new,anchors=anchors,
                stations=[first,twin],lamps=lamps,doors=[]))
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
    return dict(version=1,step=STEP,base=BASE,height_unit=24,mechanisms=MECH,rooms=rooms)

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
