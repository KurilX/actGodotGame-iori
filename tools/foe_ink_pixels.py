"""Small, deterministic pixel-art drawing primitives and RGBA PNG I/O. Standard library only."""
import math, struct, zlib
from pathlib import Path

def chunk(kind, data):
    return struct.pack('>I',len(data))+kind+data+struct.pack('>I',zlib.crc32(kind+data)&0xffffffff)

class Raster:
    def __init__(self,w,h,fill=(0,0,0,0)):
        self.w,self.h=w,h
        self.r=[list([fill]*w) for _ in range(h)]
    def put(self,x,y,c):
        if 0<=x<self.w and 0<=y<self.h:self.r[y][x]=c
    def line(self,p,q,c):
        x,y=p; X,Y=q
        dx,dy=abs(X-x),-abs(Y-y);sx=1 if x<X else -1;sy=1 if y<Y else -1;e=dx+dy
        while True:
            self.put(x,y,c)
            if x==X and y==Y:break
            v=2*e
            if v>=dy:e+=dy;x+=sx
            if v<=dx:e+=dx;y+=sy
    def poly(self,pts,c):
        if len(pts)<2:return
        edges=list(zip(pts,pts[1:]+pts[:1]))
        for y in range(max(0,min(p[1] for p in pts)),min(self.h,max(p[1] for p in pts)+1)):
            sy=y+.5
            xs=sorted(x+(sy-a)*(xx-x)/(b-a) for (x,a),(xx,b) in edges if min(a,b)<=sy<max(a,b))
            for l,r in zip(xs[::2],xs[1::2]):
                lo=max(0,math.ceil(l-.5));hi=min(self.w-1,math.floor(r-.5))
                if hi>=lo:self.r[y][lo:hi+1]=[c]*(hi-lo+1)
        for a,b in edges:self.line(a,b,c)
    def size(self,w,h):
        o=Raster(w,h)
        for y in range(h):
            row=self.r[min(self.h-1,int((y+.5)*self.h/h))]
            o.r[y]=[row[min(self.w-1,int((x+.5)*self.w/w))] for x in range(w)]
        return o
    def box(self):
        xy=[(x,y) for y,row in enumerate(self.r) for x,c in enumerate(row) if c[3]>=64]
        if not xy:return 0,0,1,1
        xx,yy=zip(*xy);return min(xx),min(yy),max(xx)+1,max(yy)+1
    def crop(self,xy):
        x,y,X,Y=xy;o=Raster(X-x,Y-y);o.r=[r[x:X] for r in self.r[y:Y]];return o
    def paste(self,other,x,y):
        for j,row in enumerate(other.r):
            if not 0<=j+y<self.h:continue
            for i,v in enumerate(row):
                if v[3] and 0<=i+x<self.w:self.r[j+y][i+x]=v
    def save(self,path):
        raw=b''.join(b'\0'+bytes(k for c in row for k in c) for row in self.r)
        path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
        path.write_bytes(b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',self.w,self.h,8,6,0,0,0))+chunk(b'IDAT',zlib.compress(raw,9))+chunk(b'IEND',b''))
    @classmethod
    def read(cls,path):
        raw=Path(path).read_bytes();w,h,dep,typ,_,_,inter=struct.unpack('>IIBBBBB',raw[16:29])
        if dep!=8 or inter or typ not in (6,2):raise ValueError((path,dep,typ,inter))
        i=8;parts=[]
        while i<len(raw):
            n=int.from_bytes(raw[i:i+4],'big')
            if raw[i+4:i+8]==b'IDAT':parts.append(raw[i+8:i+n+8])
            i+=12+n
        b=zlib.decompress(b''.join(parts));ch=4 if typ==6 else 3;stride=ch*w;p=0;prev=bytearray(stride);o=cls(w,h)
        for y in range(h):
            f=b[p];p+=1;r=bytearray(b[p:p+stride]);p+=stride
            for j in range(stride):
                a=r[j-ch] if j>=ch else 0;c=prev[j-ch] if j>=ch else 0;d=prev[j]
                if f==0:break
                if f==1:v=a
                elif f==2:v=d
                elif f==3:v=(a+d)//2
                else:
                    e=a+d-c;aa,dd,cc=abs(e-a),abs(e-d),abs(e-c)
                    v=a if aa<=dd and aa<=cc else d if dd<=cc else c
                r[j]=(r[j]+v)&255
            o.r[y]=[tuple(r[j:j+ch]) + (() if ch==4 else (255,)) for j in range(0,stride,ch)];prev=r
        return o

def rgba(s):
    n=int(s,16);return n>>16,(n>>8)&255,n&255,255
def mix(a,b,t):
    return tuple(round(x*(1-t)+y*t) for x,y in zip(a,b))
