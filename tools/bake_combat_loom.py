"""Original Iori combat ink. Rebuild with stock Python 3; no art/runtime dependency."""
from math import sin, cos, pi, hypot, ceil
from pathlib import Path
import struct, zlib, hashlib, sys
ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "art" / "thread" / "loom_fx"
N, F = 48, 8
FAMILIES = ("rush", "vault", "weight", "ground", "weave", "arc")
ROWS = ["light","heavy","break","parry","wound"] + ["tell_"+f for f in FAMILIES] + ["cast_"+f for f in FAMILIES] + ["phase"] + ["crest_%02d"%n for n in range(12)]
PALETTES = [
    ("364b65","5a999a","b7f0db","ffedcb"), ("71394d","b76a4c","f3ae63","fff0c1"),
    ("893d58","c65569","ff94a3","ffe7b6"), ("365d79","5a9da8","9df5e4","fff5ca"),
    ("673b63","924b6b","df7981","ffd190")]
BOSS = ("41405c","8c7376","e3cfb4","fff1cc")
# Up-front shape, longer tapered tail. Unlike linear interpolation, the
# opening silhouette reads even if a short light contact only gets two ticks.
SPREAD=(0,.28,.48,.64,.76,.86,.94,1.0)
ENERGY=(.70,1,.92,.76,.60,.47,.32,.19)
def rgba(s): return bytes.fromhex(s)+b'\xff'
def png(raw,w,h):
    def chunk(t,p): return struct.pack(">I",len(p))+t+p+struct.pack(">I",zlib.crc32(t+p)&0xffffffff)
    scan=b''.join(b'\0'+raw[y*w*4:(y+1)*w*4] for y in range(h))
    return b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack(">2I5B",w,h,8,6,0,0,0))+chunk(b'IDAT',zlib.compress(scan,9))+chunk(b'IEND',b'')
class Ink:
    def __init__(self): self.pts={}
    def dot(self,x,y,k):
        x,y=round(x)+N//2, round(y)+N//2
        if 1<x<N-2 and 1<y<N-2: self.pts[x,y]=k
    def line(self,a,b,k,wide=1):
        dx,dy=b[0]-a[0],b[1]-a[1]
        n=max(1,ceil(max(abs(dx),abs(dy))*2))
        for j in range(n+1):
            x,y=a[0]+dx*j/n,a[1]+dy*j/n
            self.dot(x,y,k)
            if wide>1:
                if abs(dx)>abs(dy): self.dot(x,y+1,k)
                else: self.dot(x+1,y,k)
    def path(self,pts,k,w=1):
        for a,b in zip(pts,pts[1:]): self.line(a,b,k,w)
    def shard(self,tail,tip,width,k,spine=False):
        dx,dy=tip[0]-tail[0],tip[1]-tail[1]; d=max(1,hypot(dx,dy))
        ox,oy=dy/d*width,-dx/d*width
        x,y=tail[0]+dx*.23,tail[1]+dy*.23
        self.line(tail,tip,k)
        for j in range(max(1,ceil(width*3))+1):
            q=j/max(1,ceil(width*3))
            for sg in [-1,1]:
                p=x+sg*ox*q,y+sg*oy*q
                self.line(tail,p,k); self.line(p,tip,k)
        if spine: self.line((x,y),tip,3)
    def ring(self,x,y,rx,ry,a,b,k,w=1):
        pts=[(x+rx*cos(a+(b-a)*i/14),y+ry*sin(a+(b-a)*i/14)) for i in range(15)]
        self.path(pts,k,w)
def fly(c, angles, t, energy,reach,width,color=2,center=(0,0),bias=0):
    for i,a in enumerate(angles):
        v=(cos(a),sin(a)); r=(3+t*reach)*(.78+(i%3)*.10)
        u=max(0,r-(2+4*energy)*(1+.12*(i%2))); x,y=center
        c.shard((x+u*v[0]+bias*t,y+u*v[1]+2*t*t),(x+r*v[0]+bias*t,y+r*v[1]+2*t*t),width*energy,color if i%3 else 1,i%3==1 and energy>.55)
def frame(key,n):
    c=Ink(); t=SPREAD[n]; e=ENERGY[n]
    if key=="light":
        # A directional piercing needle, not a radial explosion.
        c.shard((-9+11*t,4-4*t),(5+15*t,-2-4*t),1.7*e,2,n<5)
        c.path([(-4-t*8,-3),(-6-t*11,0),(-3-t*8,2)],1)
        fly(c,[-1.15,-.57,.38],t,e,17,.85)
    elif key=="heavy":
        # Flat hammer face, asymmetric chips carrying the stroke forward.
        x=-4+8*t; h=8*e
        c.path([(x-4,-h),(x+1,-h+1),(x+4,0),(x,h),(x-4,h)],2,2)
        c.shard((x-6,3),(12+9*t,-3-3*t),3*e,1,n<4)
        fly(c,[-1.43,-.95,-.25,.44,.95,2.75],t,e,21,2.1)
    elif key=="break":
        # Two severed halves of a threaded knot pull in opposite directions.
        for s in [-1,1]:
            x=s*(2+14*t); h=8*e+1
            c.path([(x,-h),(x+s*(3+3*e),0),(x,h)],2,2 if n<5 else 1)
            c.path([(x,1),(x-s*3,2+2*t),(x-s*6,4*t)],1)
        fly(c,[-2.2,-.83,.87,2.35],t,e,22,1.2)
    elif key=="parry":
        # A shield-like bobbin opens above and below the reflected projectile.
        r=5+13*t
        for s in [-1,1]:
            c.path([(-4,s*r),(-9,s*r*.48),(-9,s*2)],2,2 if n<5 else 1)
            c.shard((1,s*2),(9+10*t,s*(5+8*t)),1.5*e,2,n<4)
        if n<5: c.path([(-2,-4),(2,0),(-2,4),(-5,0),(-2,-4)],3)
    elif key=="wound":
        # Gravity takes the broken threads down; no screen-wide red flash.
        for i in range(3):
            x=-4+4*i; y=-5+4*i; drift=-12*t+i*2
            c.path([(x+drift,y+3*t),(x-2+drift,y+2+4*t),(x+drift,y+4+11*t)],2 if i!=1 else 1,2 if n<4 else 1)
        fly(c,[.35,1.2,2.0],t,e,12,1.0)
    elif key.startswith("crest_"):
        # Twelve chapter emblems, drawn at the caster, never at a false landing.
        z=int(key[-2:]); r=(7+2*t) if n<4 else 9+11*t
        if z==0:  # broken porcelain bell
            c.path([(-r,5),(-r*.65,2),(-r*.5,-6),(0,-r),(r*.55,-6),(r*.68,2),(r,5),(-r,5)],2);c.path([(-1,-6),(2,-3),(-1,0),(1,3)],1);c.dot(1,8,3)
        elif z==1:  # mushroom gills, with climbing mycelium
            c.ring(0,1,r,r*.7,-pi,0,2,2);c.path([(-r,1),(0,-1),(r,1)],1);c.path([(0,0),(-1,7),(-5,10)],2);c.path([(0,1),(2,6),(5,8)],3)
        elif z==2:  # ajar furnace + ingot
            c.path([(-r,-6),(-r,6),(0,10),(r,6),(r,-6)],2,2);c.path([(-6,-2),(-2,-4),(3,0),(1,3),(-6,-2)],3);c.path([(2,1),(5,-4),(4,-10)],1)
        elif z==3:  # three swinging frost chimes
            for i in [-1,0,1]:
                x=i*(r*.67);y=2*abs(i);c.path([(x,-9+y),(x,1+y),(x-2,5+y),(x+2,5+y),(x,1+y)],2 if i else 3)
        elif z==4:  # receding tide / scalloped foam
            for i in [-1,0,1]: c.ring(i*r*.65,0,4,5,-pi+.1,-.1,2)
            c.path([(-r,6),(-3,5),(0,2),(4,4),(r,3)],1,2)
        elif z==5:  # eclipsed sun between opposing blades
            c.ring(0,0,6,6,-2.8,2.1,2,2)
            for k in [-1,1]: c.shard((k*r,-k*6),(k*(r-3),k*5),2,3)
        elif z==6:  # crossed binding cord
            for k in [-1,1]: c.path([(0,0),(k*r,-6),(k*(r-2),1),(0,0),(k*5,8)],2,2)
        elif z==7:  # three staggered wind vanes
            for i in [-1,0,1]:
                x=i*4;y=i*5;c.path([(-r+x,y+1),(x,y),(x+5,y-4)],2 if i!=0 else 3)
        elif z==8:  # burning folio
            c.path([(-r,-5),(-3,-3),(0,0),(5,-5),(r,-6),(r-2,3),(2,6),(0,8),(-3,5),(-r,3),(-r,-5)],2);c.shard((1,-2),(4,-r-2),2,3)
        elif z==9:  # bevelled prism
            c.path([(0,-r),(r*.7,-2),(0,r),(-r*.7,-2),(0,-r)],2,2 if n<5 else 1);c.path([(-r*.7,-2),(1,-3),(r*.7,-2)],1);c.path([(0,-r),(1,-3),(0,r)],3)
        elif z==10:  # incomplete escapement and clock hands
            c.ring(0,0,r,r,-2.9,2.3,2);c.path([(-4,4),(0,0),(1,-r+2)],3,2)
            for i in range(4): c.dot(r*cos(i*pi/2),r*sin(i*pi/2),3)
        else:  # warp, weft and falling needle
            for k in [-1,0,1]: c.path([(k*5,-r+3),(k*5,r-2)],1)
            c.path([(-9,1),(-5,-1),(0,2),(5,-1),(9,1)],2,2);c.shard((r*.65,-r),(-2,7),1.5,3)
    elif key=="phase":
        for i in range(4):
            a=pi*.5*i; r=6+14*t
            c.ring(0,0,r,r*.88,a+.14,a+.72,2,2 if n<5 else 1)
            c.shard((cos(a)*r,sin(a)*r),(cos(a+.17)*(r+3),sin(a+.17)*(r+3)),1.5*e,3)
    else:
        act,fam=key.split("_"); tell=act=="tell"
        # Negative space and silhouette encode move family without color.
        if tell:
            r=16-8*t
            if fam=="rush":
                for i in range(2): c.path([(-r+i*9,-6),(1-r+i*9+7,0),(-r+i*9,6)],2-i,2)
            elif fam=="vault":
                c.ring(0,6,r,r,-pi,-.25,2,2); c.path([(r-6,2),(r,4),(r+1,-2)],3)
            elif fam=="weight":
                c.path([(-8,-r),(-8,1),(0,6),(8,1),(8,-r)],2,2); c.path([(-6,8),(6,8)],1)
            elif fam=="ground":
                c.path([(-r,5),(-r*.5,5),(-3,-4),(1,3),(4,-2),(7,5),(r,5)],2,2)
            elif fam=="weave":
                for s in [-1,1]: c.path([(0,-r),(s*(r-1),0),(0,r)],2 if s>0 else 1,2)
                c.dot(0,0,3)
            else:
                c.ring(0,0,r,r,-2.8,-.23,2,2); c.shard((r,-4),(r+1,3),1.5,3)
        elif fam=="rush":
            for i in [-1,0,1]:
                c.shard((-15+12*t,i*(6+t*3)),(8+12*t,i*(1+t*2)),2*e,2 if i==0 else 1,n<5 and i==0)
        elif fam=="vault":
            c.ring(-1,6,8+t*13,8+t*12,-pi+.24,-.3,2,2 if n<6 else 1)
            fly(c,[-2.45,-1.72,-.64],t,e,16,1.4)
        elif fam=="weight":
            c.shard((0,-16+10*t),(0,7+7*t),2.4*e,2,n<5)
            for s in [-1,1]:
                c.path([(s*3,8),(s*(5+5*t),8),(s*(10+9*t),2-t*2)],1,2)
            fly(c,[-2.65,-2.05,-1.05,-.46],t,e,20,1.5,center=(0,8))
        elif fam=="ground":
            for s in [-1,1]:
                c.path([(s*1,7),(s*6,6),(s*(9+4*t),2),(s*(11+5*t),5),(s*(13+8*t),3)],2,2)
            fly(c,[-2.4,-1.25,-.65],t,e,18,1.7,center=(0,5))
        elif fam=="weave":
            for i in range(4):
                a=i*pi/2+.35
                x,y=cos(a)*(5+t*12),sin(a)*(5+t*12)
                c.path([(x-3*e,y),(x,y-4*e),(x+3*e,y),(x,y+4*e),(x-3*e,y)],2 if i%2 else 1)
        else:
            r=8+13*t
            c.ring(0,0,r,r*.83,-2.7+t*.6,.6+t*.8,2,2 if n<5 else 1)
            c.ring(0,0,r-4,r*.83-3,-1.8+t*.8,.4+t*.8,1)
    return c
def bake():
    w,h=N*F,N*len(ROWS); A,B=bytearray(w*h*4),bytearray(w*h*4)
    for row,key in enumerate(ROWS):
        pal=list(map(rgba,PALETTES[row] if row<5 else BOSS)); ink=rgba("30253d")
        for n in range(F):
            p=frame(key,n).pts
            def put(buf,x,y,col):
                i=4*((row*N+y)*w+n*N+x);buf[i:i+4]=col
            for x,y in p:
                for xx,yy in [(x-1,y),(x+1,y),(x,y-1),(x,y+1)]:
                    if (xx,yy) not in p: put(A,xx,yy,ink)
            for (x,y),k in p.items():
                put(A,x,y,pal[k])
                if k==3 or (k==2 and (x+2*y)%13==0):
                    put(B,x,y,bytes((250,220,174,120 if k==3 else 65)))
    return {"color.png":png(A,w,h),"light.png":png(B,w,h)}
if __name__=="__main__":
    check="--check" in sys.argv
    if not check: OUT.mkdir(parents=True,exist_ok=True)
    for name,data in bake().items():
        dest=OUT/name
        if check: assert dest.read_bytes()==data, f"stale atlas: {name}"
        else: dest.write_bytes(data)
        print(name,len(data),hashlib.sha256(data).hexdigest()[:16])
