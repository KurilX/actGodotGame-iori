"""Compile authored excavations into the exact solids, footholds, portals and navigation
probes consumed by Godot and the offline map. This is not an elevation-strip generator."""
from collections import deque
import math
from hollow_plans import PLANS,MOTIFS,REGIONS,excavate
H=144
def edge(a,b):return tuple(sorted((a,b)))
def graph(cells,edges):
    g={c:[] for c in cells}
    for a,b in edges:g[a].append(b);g[b].append(a)
    return g
def distances(g,s):
    d={s:0};prev={};q=deque([s])
    while q:
        a=q.popleft()
        for b in sorted(g[a]):
            if b not in d:d[b]=d[a]+1;prev[b]=a;q.append(b)
    return d,prev
def compile_room(z,r,old):
    cells,edges=excavate(PLANS[z][r])
    nx=max(c[0] for c in cells)+1; ny=max(c[1] for c in cells)+1
    left=min(cells,key=lambda c:(c[0],-c[1]))
    g0=graph(cells,edges);before,_=distances(g0,left)
    right=max((c for c in cells if c[0]==nx-1),key=lambda c:before[c])
    # Flare one side of a shaft into a two-storey room. The high balcony stops short:
    # its inner edge is an actual free drop onto a wide lower shelf, with a return
    # by the preexisting side shaft. The outer balcony is never used as a solid full floor.
    choices=[]
    for a,b in sorted(edges):
        x,y=a
        if x!=b[0]:continue
        for side in (-1,1):
            u=(x+side,y);v=(x+side,y+1)
            if u in cells or v in cells or not 0<=u[0]<nx or u[0]==0 or u[0]==nx-1:continue
            choices.append((before[a]//3, ((x*7+y*3+z+r)%9),a,b,u,v,side))
    _,_,a,b,u,v,flank=max(choices)
    cells.update((u,v)); edges.update([edge(a,u),edge(b,v)])
    atrium={'top':list(u),'bed':list(v),'side':flank,'shaft':list(a)}
    g=graph(cells,edges);d,parents=distances(g,left)
    assert len(d)==len(cells),(z,r,'detached room')
    shafts=sorted((a for a,b in edges if a[0]==b[0]),key=lambda c:(c[1],c[0]))
    # Number/width of landings scale to the released chapter's measured walkable length,
    # not the bounding box of empty space. Include three real shelf rungs per shaft.
    nr=2 if r==3 else 3
    shelf=36 if r==3 else 52
    H=126 if r==3 else 144
    w=max(72 if r==3 else 100,round((old*4-len(shafts)*nr*shelf)/(len(cells)-.30)))
    # Entry cell is graded to retain a clear first combat court. Corridors beyond climb small stairs.
    top=288-ny*H
    def altitude(c):
        x,y=c
        return top+(y+1)*H+(0 if c==left or (z in (0,1) and r in (0,1) and y==left[1] and x<=1) or (r==3 and y==left[1]) else (0,8,-6,12,-4)[(x+z*2+y)%5])
    def centre(c):return c[0]*w+w//2
    def post(c,side=-1):
        if tuple(atrium['top'])==c: side=atrium['side']
        return [round(centre(c)+side*w*.30),altitude(c)]
    # Pick a long detour whose two ends already touch opposite sides of solid stone.
    # Never remove a compulsory edge; success opens a new optional edge.
    opts=[]
    for c in sorted(cells):
        b=(c[0]+1,c[1])
        if b in cells and edge(c,b) not in edges:
            dd,_=distances(g,c)
            if dd[b]>=3:opts.append((dd[b],c,b))
    shortcut={}
    locked=None
    if opts:
        _,ca,cb=max(opts)
        locked=edge(ca,cb)
        far=cb if d[cb]>d[ca] else ca
        sgn=1 if far==cb else -1
        bx=cb[0]*w; bottom=max(altitude(ca),altitude(cb))+10
        shortcut={'wall':[bx-7,bottom-112,14,112],'lever':[bx+sgn*min(39,w//3),altitude(far)],'far':list(far),'near':list(ca if far==cb else cb),'detour':max(opts)[0]}
    solids=[];rungs=[];parts=[];bedrock=[]
    def solid(x,y,ww,h,rock=False):
        if ww>0 and h>0:
            item=[int(x),int(y),int(ww),int(h)]
            solids.append(item)
            if rock:bedrock.append(item)
    for y in range(ny):
        for x in range(nx):
            c=(x,y);up=(x,y-1);below=(x,y+1);p=x*w
            if c not in cells:
                # Enclosing rock starts at the bed of the actual room above. Fill every
                # unused quadrant, not just its top face; don't leave a secret lower freeway.
                a=altitude(up)+16 if up in cells else top+y*H
                end=top+(y+1)*H+18 if below not in cells else top+(y+1)*H-4
                solid(p,a,w,end-a,True);continue
            foot=altitude(c);cx=centre(c)
            if c==tuple(atrium['top']):
                lip=round(w*.70)
                start=p+w-lip if flank>0 else p
                solid(start,foot,lip,16)
            elif c in shafts:
                hole=min(w-38,100)
                l=cx-hole//2; rr=l+hole
                solid(p,foot,l-p,16);solid(rr,foot,p+w-rr,16)
                # A grating is a one-way top lip: walk the landing or hold down+jump to descend.
                rungs.append([l-1,foot,hole+2,6])
                by=altitude(below)
                for k in range(1,nr+1):
                    h=round(foot+(by-foot)*k/(nr+1))
                    swing=round((hole-shelf)*.24)*(1 if (k+x+z)%2 else -1)
                    rungs.append([cx-shelf//2+swing,h,shelf,6])
            else:solid(p,foot,w,16)
            if (x+1,y) in cells and edge(c,(x+1,y)) not in edges:
                if edge(c,(x+1,y))==locked:
                    y0=top+y*H-16
                    solid(p+w-7,y0,14,shortcut['wall'][1]-y0,True)
                else:solid(p+w-9,top+y*H-8,18,H+28,True)
            if y==0:solid(p,top-22,w,22,True)
            # If an upper neighbour is void it may end before a lifted floor; close the border.
            parts.append([x,y,foot])
    # Closed perimeter; the portals are indicated thresholds reached before stone.
    solid(-20,top-30,20,ny*H+100,True);solid(nx*w,top-30,20,ny*H+100,True)
    grid=[''.join('#' if (x,y) in cells else '.' for x in range(nx)) for y in range(ny)]
    anchors={'west':[24,altitude(left)],'east':[nx*w-24,altitude(right)]}
    chosen=[(left,anchors['west']),(right,anchors['east'])]
    facing={}
    for slot,weight in [('fork',(0,2)),('roof',(0,-3)),('gallery',(2,0)),('seam1',(-2,-1)),('seam2',(2,2))]:
        def fitness(q):
            c,p=q; xx=(c[0]-(nx-1)/2)/nx;yy=(c[1]-(ny-1)/2)/ny
            separation=min(math.dist(p,b) for _,b in chosen)
            return weight[0]*xx+weight[1]*yy+min(separation/300,1.8)+.04*d[c]+(.25 if len(g[c])==1 else 0)
        options=[(c,post(c,s)) for c in sorted(cells) for s in [-1,1] if all(c!=k for k,_ in chosen)]
        q=max(options,key=fitness);chosen.append(q);anchors[slot]=q[1]
    # Put real interaction pads on landings, reserve broad headroom at the lift/wind shaft.
    vertical=sorted((b for a,b in edges if a[0]==b[0]),key=lambda c:(-d[c],c))
    station=next((c for c in vertical if c not in (left,right)),vertical[0])
    def remote(start,deny):
        dd,_=distances(g,start)
        return max((c for c in cells if c not in deny),key=lambda c:(dd[c],c))
    twin=remote(station,[left,right,station]);mir=remote(twin,[left,right,twin,station])
    # A mirror must never share a sill. Both portals and paired mirrors wait for a
    # stationary actor, so an overlapping glow is a deterministic wrong destination.
    destinations=[q for c in sorted(cells) for q in [post(c,-1),post(c,1)] if
        all(math.dist(q,t)>55 for t in [*anchors.values(),[centre(station),altitude(station)],post(twin,1)])]
    mirror_point=max(destinations,key=lambda q:(math.dist(q,[centre(station),altitude(station)]),q))
    lamps=[post(max(cells,key=lambda c:(d[c]+(ny-1-c[1])*.7,c))),post(max(cells,key=lambda c:(c[1]*3+d[c]*.7,c)),1)]
    if lamps[0]==lamps[1]:lamps[1]=post(twin,1)
    # Main probe is west-to-east; a second expedition reaches the most distant opposite
    # altitude, and returns exactly to its start. Waypoints lie inside real empty cells.
    def trail(c):
        seq=[c]
        while seq[-1]!=left: seq.append(parents[seq[-1]])
        return [list(p) for p in reversed(seq)]
    high=max(cells,key=lambda c:(abs(c[1]-left[1])*2+d[c],c))
    # Standard enemy spawn cells, excluding mechanisms and the arrival threshold. Boss uses
    # the dedicated 5-cell uninterrupted horizontal nave, not a random perch.
    spawn=sorted(cells,key=lambda c:(d[c],c))
    arena=(3,left[1]) if (3,left[1]) in cells else left
    zonepos=REGIONS[z]; arrangement=[(0,1),(1,1),(0,0),(1,0)][r]
    world=[zonepos[0]*5700+arrangement[0]*2740+(zonepos[1]%2)*410+(r%2)*50,
           zonepos[1]*2570+arrangement[1]*1130+((zonepos[0]+r)%2)*160]
    wlength=int(w*(len(cells)-.30)+len(shafts)*nr*shelf)
    return dict(id=z*4+r,grid=grid,world=world,motif=MOTIFS[z],old_walk=old,walk=wlength,
        geometry=dict(cell=[w,H],origin=[0,top],width=nx*w,height=ny*H,solids=solids,rock=bedrock,rungs=rungs,
            atrium=atrium,shortcut=shortcut,shafts=[list(c) for c in shafts],edges=[[list(a),list(b)] for a,b in sorted(edges)],beds=sorted(parts),probe=[trail(right),trail(high)]),
        anchors=anchors,lamps=lamps,stations=[[centre(station),altitude(station)],post(twin,1)],mirror=mirror_point,
        spawn_points=[post(c,-1 if j%2 else 1) for j,c in enumerate(spawn)],arena=post(arena),
        entry_cell=list(left),exit_cell=list(right),doors=[])
