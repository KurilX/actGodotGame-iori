"""Build original, nearest-filtered hollow campaign materials. No image libraries.
Eight 48 px swatches × twelve distinct regional kits. Keep this source with the PNG:
it defines the art, not just the file packing. Use --check to validate the committed atlas.
"""
from pathlib import Path
import argparse
import json
import math
import random
import struct
import zlib
from functools import lru_cache

ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT / "art/thread/hollow_materials.png"
T = 48
W, H = T * 8, T * 12
INK = bytearray(W * H * 3)
KITS = ("porcelain", "root", "copper", "ice", "slate", "sandstone",
        "thorn", "pumice", "catalogue", "crystal", "orrery", "weave")

@lru_cache(None)
def tone(hex_color):
    return tuple(int(hex_color[i:i+2], 16) for i in (0, 2, 4))

def mix(a, b, t):
    return tuple(round(i+(j-i)*t) for i,j in zip(a,b))

class Tile:
    def __init__(self, z, role, colors):
        self.x, self.y = role*T, z*T
        dark, mid, light = colors
        self.rng = random.Random(31831+z*101+role*71)
        self.back = role in (2,3,6)
        if role in (0,1):
            self.palette = [mix(dark, mid, v) for v in (.02,.13,.29,.44,.57)]
        elif self.back:
            self.palette = [mix(dark, mid, v) for v in (.22,.30,.37,.43,.51)]
        else:
            self.palette = [mix(dark, mid, v) for v in (.22,.42,.61,.78,1)]
        self.palette += [mix(mid,light,.48), mix(mid,light,.8), light]
        self.fill(0,0,T,T,1)

    def px(self,x,y,k):
        i = ((self.y + y%T) * W + self.x + x%T)*3
        INK[i:i+3] = bytes(self.palette[k])

    def fill(self,x,y,w,h,k):
        for j in range(y,y+h):
            for i in range(x,x+w): self.px(i,j,k)

    def line(self, points, k, thickness=1):
        for (x,y),(u,v) in zip(points,points[1:]):
            n = max(abs(x-u),abs(y-v),1)
            for i in range(n+1):
                self.fill(round(x+(u-x)*i/n),round(y+(v-y)*i/n),thickness,thickness,k)

    def poly(self, points, k):
        for y in range(min(y for _,y in points),max(y for _,y in points)+1):
            xs=[]
            for (a,b),(c,d) in zip(points,points[1:]+points[:1]):
                if min(b,d)<=y<max(b,d):xs.append(a+(c-a)*(y-b)/(d-b))
            xs.sort()
            for x,u in zip(xs[::2],xs[1::2]):
                self.fill(math.ceil(x),y,math.floor(u)-math.ceil(x)+1,1,k)

    def masonry(self,w,h,style):
        for row in range(T//h):
            for col in range(T//w):
                x=col*w+(row%2)*w//2
                y=row*h
                self.fill(x,y,w-1,h-1,self.rng.choice((1,2,2,3)))
                self.fill(x+1,y+1,w-3,1,4)
                self.fill(x+1,y+h-3,w-3,2,0)
                if style==0:
                    # Glazed lap-joint, with hairline fork in the ceramic.
                    self.line([(x+4,y+3),(x+7,y+6),(x+6,y+8),(x+10,y+10)],1)
                    if not self.back and col%2==row%2:self.fill(x+3,y+3,6,1,4)
                elif style==1:
                    for p in (3,w-5):
                        self.fill(x+p,y+3,2,2,0)
                        self.px(x+p,y+2,4)
                    if row%2==1:self.line([(x+4,y+7),(x+w-5,y+7)],4)
                elif style==2:
                    self.line([(x+3,y+5),(x+w//2,y+3),(x+w-4,y+4)],0)
                    self.line([(x+3,y+6),(x+w//2,y+4),(x+w-4,y+5)],3)

    def material(self,z,role):
        back = self.back
        rng=self.rng
        if z==0:
            self.masonry(16,12,0)
            for i in range(4):
                x=4+(i%2)*24;y=(i//2)*24+5
                self.poly([(x,y+6),(x+2,y),(x+9,y),(x+12,y+6),(x+9,y+9),(x+2,y+9)],2)
                self.line([(x,y+6),(x+3,y+1),(x+9,y+1)],3)
        elif z==1:
            self.fill(0,0,T,T,0)
            for i in range(6):
                x=i*8;y=rng.randrange(T)
                pts=[(x-5,y-20),(x+4,y-10),(x,y),(x+5,y+10),(x+3,y+20),(x-5,y+28)]
                self.line(pts,2,3); self.line([(u-1,v) for u,v in pts],3)
                if i%2==0:
                    self.poly([(x-6,y+5),(x-1,y+1),(x+6,y+2),(x+9,y+6),(x+6,y+9),(x-4,y+9)],4)
                    self.fill(x-3,y+8,8,2,1)
            for _ in range(16):
                x,y=rng.randrange(T),rng.randrange(T)
                self.fill(x,y,1+rng.randrange(2),1,3 if back else 4)
        elif z==2:
            self.masonry(24,16,1)
            for y in (4,36):
                for x in (5,29):
                    self.fill(x,y,15,6,0)
                    for i in range(0,15,4):self.fill(x+i,y+1,2,4,3)
        elif z==3:
            self.fill(0,0,T,T,0)
            for i in range(6):
                x=(i%3)*16;y=(i//3)*24+(i%2)*4
                pts=[(x-3,y+10),(x+5,y-4),(x+16,y+3),(x+19,y+12),(x+11,y+23),(x,y+20)]
                self.poly(pts,2);self.poly([pts[0],pts[1],pts[2],(x+6,y+11)],4)
                self.line([pts[1],(x+6,y+11),pts[4]],1)
        elif z==4:
            for y in range(0,T,6):
                x=rng.randrange(20)
                self.line([(-8,y+2),(x,y),(x+9,y+1),(48,y+2)],3,2)
                self.line([(-8,y+4),(x,y+2),(x+9,y+3),(48,y+4)],0)
                self.fill(x+12,y+2,4,1,4)
            for x,y in [(4,5),(22,24),(38,40)]:
                self.line([(x-4,y+2),(x+3,y),(x+6,y-3)],2)
        elif z==5:
            self.masonry(24,12,2)
            for i in range(6):
                y=i*8
                self.line([(0,y+4),(10,y+4),(29,y),(38,y),(47,y+4)],3)
                self.line([(1,y+5),(12,y+5),(29,y+1),(38,y+1),(47,y+5)],1)
        elif z==6:
            self.masonry(16,16,0)
            for i in range(4):
                x=i*12+3
                vine=[(x,0),(x+2,9),(x,16),(x-5,22),(x-1,29),(x+6,39),(x,48)]
                self.line(vine,0,2);self.line([(u+1,v) for u,v in vine],3)
                for j in (11,26,40):
                    y=j+(i%2)*5
                    self.poly([(x-7,y-2),(x-3,y-4),(x+4,y),(x+2,y+2)],4)
        elif z==7:
            self.fill(0,0,T,T,2)
            for i in range(26):
                x,y=rng.randrange(T),rng.randrange(T);w=rng.randrange(2,9)
                self.poly([(x,y+1),(x+2,y-2),(x+w,y-1),(x+w-1,y+2),(x+3,y+3)],0)
                self.fill(x+2,y+3,w-2,1,4)
        elif z==8:
            # Plaster, converted to a slotted archive wall on the structural back layer.
            self.masonry(24,24,0)
            for i in range(2):
                for j in range(2):
                    x,y=i*24+3,j*24+4
                    self.fill(x,y,17,16,0)
                    self.fill(x+2,y+2,13,11,1)
                    for k in range(0,13,3):self.fill(x+2+k,y+6-(k%4),2,7+(k%4),3+(k%2))
                    self.fill(x+1,y+14,15,2,4)
        elif z==9:
            for i in range(6):
                x=(i%3)*16;y=(i//3)*24+i%2*3
                self.poly([(x-4,y+14),(x+6,y-5),(x+12,y-6),(x+16,y+8),(x+10,y+24),(x+1,y+22)],2)
                self.poly([(x-4,y+14),(x+6,y-5),(x+8,y+2),(x+2,y+19)],4)
                self.poly([(x+8,y+2),(x+12,y-6),(x+16,y+8),(x+10,y+24)],0)
                self.line([(x+1,y+15),(x+5,y+4),(x+9,y-1)],3)
        elif z==10:
            self.masonry(24,24,1)
            for x,y in ((11,11),(35,35)):
                for i in range(16):
                    a=i*math.pi/8
                    self.px(x+round(7*math.sin(a)),y+round(7*math.cos(a)),4)
                    if i%4==0:self.fill(x+round(8*math.sin(a)),y+round(8*math.cos(a)),2,2,3)
                self.line([(x-4,y+3),(x,y),(x+3,y-5)],3)
        else:
            for y in range(0,T,4):
                self.fill(0,y,T,2,2 if y%8 else 4)
                for x in range(0,T,8):
                    self.fill(x+(y%8)//2,y-1,3,5,0)
                    self.fill(x+1+(y%8)//2,y-1,1,3,3)

        if role in (4,):
            # Tile cap: palette changes, but the walkable upper edge stays legible.
            self.fill(0,0,T,2,5)
            self.fill(0,0,T,1,6 if z not in (0,2,10,11) else 5)
            self.fill(0,5,T,1,0)
            intervals=(8,12,16,8,12,16,12,12,24,12,12,8)
            for x in range(0,T,intervals[z]):
                self.fill(x,2,1,3,0); self.fill(x+2,2,3+(z%4),1,6)
        if role==5:
            self.fill(0,0,3,T,0)
            self.fill(3,0,1,T,3)
            self.fill(4,0,2,T,2)
            for y in range((z%3)*2,T,12):self.fill(0,y,4,1,4)
        if role==7:
            self.fill(0,0,T,7,0)
            self.fill(0,0,T,2,6)
            self.fill(0,2,T,2,4)
            spacing=(12,8,16,8,12,16,12,16,8,12,16,8)[z]
            for x in range(0,T,spacing):self.fill(x,3,5,2,2);self.fill(x+1,5,2,2,5)

def chunk(t,data):
    return struct.pack("!I",len(data))+t+data+struct.pack("!I",zlib.crc32(t+data)&0xffffffff)

def pixels():
    regions=json.loads((ROOT/"levels/thread.json").read_text(encoding="utf8"))
    for z,region in enumerate(regions):
        colors=[tone(c.lstrip("#")) for c in reversed(region["palette"])]
        for role in range(8): Tile(z,role,colors).material(z,role)
    header=struct.pack("!2I5B",W,H,8,2,0,0,0)
    rows=b"".join(b"\0"+INK[j*W*3:(j+1)*W*3] for j in range(H))
    return b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",header)+chunk(b"IDAT",zlib.compress(rows,9))+chunk(b"IEND",b"")

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check",action="store_true")
    args=parser.parse_args()
    data=pixels()
    if args.check:assert DEST.read_bytes()==data,"regenerate hollow material atlas"
    else:DEST.write_bytes(data)
    print(f"{W}x{H} / {len(KITS)} authored material families / {len(data):,} bytes")
