"""Validate generated topology, progress locks and ordinary no-upgrade jump reachability."""
from collections import Counter,deque
from itertools import combinations
import math, json
from pathlib import Path
from build_campaign_atlas import build,encode,OUTPUT
def flood(g,start):
    seen={start};q=deque([start])
    while q:
        for j in g[q.popleft()]:
            if j not in seen:seen.add(j);q.append(j)
    return seen
def reach(r):
    geom=r['geometry']; grid=r['grid'];bed={(c,y):v for c,y,v in geom['beds']}
    cells=set(bed);g={c:set() for c in cells}
    for a,b in geom['edges']:
        a,b=tuple(a),tuple(b)
        assert a in cells and b in cells and sum(abs(i-j) for i,j in zip(a,b))==1
        g[a].add(b);g[b].add(a)
        if a[1]!=b[1]:
            assert list(min(a,b)) in geom['shafts']
            assert abs(bed[a]-bed[b])/4<52
    assert flood(g,tuple(r['entry_cell']))==cells
    assert len(g)>12 and len(grid)>=5 and g[tuple(r['exit_cell'])]
    assert any(row.count('#')<=4 for row in grid)
    # No spawnable room has a straight lower through-way.
    y=max(c[1] for c in cells)
    assert not all((x,y) in cells and (x==0 or (x-1,y) in g[x,y]) for x in range(len(grid[0])))
    for pts in (r['anchors'].values(),r['lamps'],r['stations'],[r['mirror'],r['arena']]):
        for x,y in pts:
            assert any(q<=x<=q+w and abs(y-v)<.1 for q,v,w,h in geom['solids']+geom['rungs']),(r['id'],x,y)
    return len(geom['solids'])+len(geom['rungs'])
def check(data):
    rooms=data['rooms']; graph=[set() for _ in rooms]; directed=0;cross=0;samples=0;ratios=[];gates=Counter()
    assert len(rooms)==48
    for i,r in enumerate(rooms):
        ratio=r['walk']/r['old_walk'];ratios.append(ratio)
        assert 3.65<ratio<5.8,(i,ratio)
        assert len({c[1] for c in r['geometry']['beds']})>=5
        samples+=reach(r)
        ends=[r['anchors'][e['slot']] for e in r['doors']]
        assert all(math.dist(a,b)>34 for a,b in combinations(ends,2)),(i,'overlapping portals',ends)
        if i//4==9:assert min(math.dist(r['mirror'],a) for a in ends)>55,(i,'mirror at portal')
        for k,e in enumerate(r['doors']):
            gates[e['gate']]+=1;j=e['to']
            if j==48:assert i==47 and e['gate']=='boss';continue
            other=rooms[j]['doors'][e['entry']-10]
            assert other['to']==i and other['entry']==k+10,(i,k)
            graph[i].add(j);directed+=1;cross+=i//4!=j//4
        assert len(graph[i])>=3,(i,'not enough distinct neighbours')
    assert len(flood(graph,0))==48
    # Separately simulate the story after each chapter unlock. No seam may skip an unbeaten
    # mandatory chapter. After its prerequisites the current region can always reach its boss,
    # all four rooms of each visited region, and every earlier return.
    for z in range(12):
        g=[set() for _ in rooms]
        for i,r in enumerate(rooms):
            for e in r['doors']:
                j=e['to'];gate=e['gate'];reg=i//4
                if j==48:continue
                if gate in ('won','boss') and reg>=z:continue
                if gate=='region' and max(reg,j//4)>z:continue
                g[i].add(j)
        seen=flood(g,0)
        assert seen==set(range((z+1)*4)),(z,seen)
        if z:assert 0 in flood(g,z*4)
    villages=json.loads((OUTPUT.parent/'villages.json').read_text(encoding='utf8'))
    assert len(villages)==2
    vg=[set(g) for g in graph]+[set() for _ in villages]
    for k,v in enumerate(villages):
        ends=[v['zone']*4+v['room'],v['zone']*4+v['east_gate']['room']]
        assert len(set(ends))==2 and 0<v['entry_x']<v['east_gate']['x']<v['width']
        for i in ends:vg[48+k].add(i);vg[i].add(48+k)
    assert min(map(len,vg))>=2 and len(flood(vg,0))==50
    return dict(areas_including_villages=len(vg),links_including_villages=sum(map(len,vg))//2,rooms=len(rooms),links=directed//2,cross_region=cross//2,cycles=directed//2-len(rooms)+1,
        min_degree=min(map(len,graph)),max_degree=max(map(len,graph)),surfaces=samples,
        old_walk=sum(r['old_walk'] for r in rooms),new_walk=sum(r['walk'] for r in rooms),
        min_ratio=min(ratios),max_ratio=max(ratios),mechanisms=len(data['mechanisms']))
if __name__=='__main__':
    d=build();assert encode(d)==OUTPUT.read_text(encoding='utf8')
    print(json.dumps(check(d),indent=2))
