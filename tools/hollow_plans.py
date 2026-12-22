"""Authored room spines. Digits are (column,row), north at top. Each pair of points
excavates a connected run; semicolons start adjoining loops/alcoves. No random rooms."""
PLANS = [
# Moon pottery: shattered west court, twin bell lofts, descending cistern, kiln nave.
["03 23 21 51 54 74;23 25 45 41;31 30 50;54 56 66",
 "04 14 11 41 43 63 60 70;14 34 31;43 45 65 63",
 "02 32 35 55 51 71;32 30 50 51;15 35;12 14",
 "03 53 51 71;33 35 65 61;51 50 60"],
# Fungal wood: roots divide under climbing caps, below-ground network rejoins canopy.
["04 24 22 42 40 60 63 73;24 26 56 52 42;63 65",
 "03 13 10 40 43 63 61 71;13 15 35 31 41;43 46 56",
 "05 25 21 41 44 64 62 72;21 20 40;44 46 66 64;25 35",
 "02 42 45 65 61 71;22 20 50 53 63;45 46"],
# Foundry: dense overhead service gantries and furnace sumps.
["02 22 25 45 41 61 64 74;22 20 40 41;45 46 66",
 "05 35 31 51 54 74;15 12 32;31 30 60 62 52;54 56",
 "04 14 11 51 53 73;14 34 32 52;53 55 65 60 50",
 "04 54 51 71;24 26 46 44;51 50 30 32 52"],
# Frost saddle: sawtooth ridgeline interleaved with sheltered fall paths.
["05 15 13 33 31 51 50 60 62 72;15 16 46 43 33;51 53 63 62",
 "04 24 22 42 40 50 53 73;24 25 65 63;42 43 53",
 "02 22 24 44 41 61 65 75;22 20 50 51;44 46 66 65",
 "04 54 52 72;14 11 41 44;52 50 60"],
# Tidal gallery: long waterline interrupted by weirs, lower wells and sluice pools.
["03 23 26 56 52 72;23 21 41 44 54;52 50 60;16 26",
 "02 32 35 55 51 71;12 10 40 42 32;55 56 66",
 "05 15 11 51 53 73;15 45 43 63 61;31 30",
 "03 53 56 66 62 72;23 21 51 53;21 20"],
# Sunwheel: dune hollows fan into deep and high ring vaults.
["02 22 25 55 51 71;22 20 40 43 53;55 56 36",
 "05 35 32 52 50 70;15 11 41 42 32;52 54 64",
 "03 13 10 40 44 64 62 72;13 15 35 34 44;64 66",
 "03 53 50 70;23 25 65 60;25 26"],
# Red orchard: stemlike heart shafts lead to curled orchards at either side.
["04 34 30 50 52 72;14 16 46 43 33;52 55 65;32 12",
 "03 23 25 55 51 71;23 21 41 44 54;31 30 60 61",
 "05 25 20 50 53 73;25 45 42 52;53 56 66",
 "04 54 51 71;24 20 40 42 52;54 56 36"],
# Storm islands: interrupted spans and offset diving towers.
["03 13 11 41 44 64 61 71;13 15 35 31;44 46 56",
 "05 25 22 42 40 60 63 73;25 26 56 52 42;12 22",
 "02 32 35 65 61 71;12 14 44 42 32;61 60 50",
 "04 54 52 72;34 31 61 65 55;31 30"],
# Unwritten library: shelf mazes around reading wells and binding presses.
["04 24 21 51 55 75;24 26 46 43 53;21 20 40",
 "02 42 45 65 61 71;12 10 50 52 42;25 45",
 "05 15 11 41 44 64 62 72;15 35 32 42;41 40 60",
 "03 53 56 66 61 71;23 20 40 43;61 60"],
# Crystal abyss: descending prisms paired with ascending mirror crescents.
["02 22 24 44 46 66 61 71;22 20 50 54 44;61 60",
 "05 25 21 51 54 74;25 26 66 64 54;41 40 60",
 "03 13 16 46 42 62 60 70;13 11 41 42;62 64",
 "02 52 55 65 61 71;22 24 44 42;52 50"],
# Rail tower: long switchback ascents with offset switching sidings.
["06 26 22 42 40 60 63 73;26 46 43 63;22 21 11",
 "04 14 10 40 43 63 61 71;14 16 46 43;63 65",
 "05 35 31 51 54 74;15 12 32;51 50 60 62;54 56",
 "05 55 51 71;25 22 42 45;51 50 30"],
# Dawn loom: over/under warp crossings, cut weft return paths and final spool.
["04 24 21 41 45 65 62 72;24 26 46 45;41 40 60 62",
 "02 32 35 55 51 71;12 10 50 51;35 36 66 63 53",
 "05 15 12 42 40 60 63 73;15 45 43 63;32 31 51 50",
 "03 53 51 71;23 25 65 61;51 50 40;35 36 56"],
]
MOTIFS=["碎月钟井","伞冠与菌根","坩埚检修廊","霜鞍裂隙","涌潮闸井","沙轮回廊","赤花枝轴","风岛跳台","错页书井","双棱镜渊","折返轨塔","经纬机芯"]
# Hand-placed regions, staggered in both axes. Room origins share an affine world coordinate system.
REGIONS=[(0,1),(1,0),(0,2),(2,0),(1,2),(0,3),(2,2),(3,0),(1,3),(3,1),(3,2),(2,3)]
def excavate(plan):
    cells=set();edges=set()
    for segment in plan.split(';'):
        pts=[(int(a[0]),int(a[1])) for a in segment.split()]
        for (x,y),(u,v) in zip(pts,pts[1:]):
            assert x==u or y==v,(plan,(x,y),(u,v))
            dx,dy=(u>x)-(u<x),(v>y)-(v<y)
            cells.add((x,y))
            while (x,y)!=(u,v):
                p=(x+dx,y+dy); edges.add(tuple(sorted(((x,y),p))));cells.add(p);x,y=p
    return cells,edges
