#!/usr/bin/env python3
"""Build Ori's non-attack cells from the editable 100px pose atlas (stdlib only).
The first idle cell is deliberately the identical authored attack hand-off.
Offsets use art pixels, not physics units; they never move the character body.
"""
from pathlib import Path
# Historical pose atlas below documents the previous revision; the live runtime has a single
# source for locomotion and combat. Redirect direct invocations to prevent mixed-version PNGs.
if __name__ == "__main__":
    import subprocess, sys
    sys.exit(subprocess.call(["node", str(Path(__file__).resolve().parents[1] / "ori_volume" / "build.cjs")]))
from struct import pack, unpack
from zlib import crc32, compress, decompress
from math import sin, pi

HERE = Path(__file__).resolve().parent
FRAMES = HERE.parent.parent / 'art/characters/ori/frames'
TRANSPARENT = (0, 0, 0, 0)
N = 300

def png(rows):
    def chunk(tag, data):
        return pack('>I', len(data))+tag+data+pack('>I',crc32(tag+data)&0xffffffff)
    data=b''.join(b'\0'+row for row in rows)
    return (b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',pack('>IIBBBBB',N,N,8,6,0,0,0))
            +chunk(b'IDAT',compress(data,9))+chunk(b'IEND',b''))

def decode_ready(data):
    """The project's canonical 300px RGBA attack endpoint, not a generated copy."""
    blocks=[]; p=8
    while p<len(data):
        size=unpack('>I',data[p:p+4])[0]; tag=data[p+4:p+8]; raw=data[p+8:p+8+size];p+=size+12
        if tag==b'IHDR':
            assert unpack('>IIBBBBB',raw)==(N,N,8,6,0,0,0)
        if tag==b'IDAT':blocks.append(raw)
    src=decompress(b''.join(blocks));rows=[];p=0;prev=bytes(4*N)
    for y in range(N):
        mode=src[p];p+=1;row=bytearray(src[p:p+4*N]);p+=4*N
        for i in range(4*N):
            a=row[i-4] if i>=4 else 0;b=prev[i];c=prev[i-4] if i>=4 else 0
            q=a+b-c;pa,pb,pc=abs(q-a),abs(q-b),abs(q-c)
            d=(0,a,b,(a+b)//2,a if pa<=pb and pa<=pc else b if pb<=pc else c)[mode]
            row[i]=(row[i]+d)&255
        rows.append(row);prev=row
    return rows

def atlas():
    keys={}; pal=[TRANSPARENT]; name=None
    for line in (HERE/'poses.txt').read_text().splitlines():
        if not line or line.startswith('#'):continue
        if line.startswith('palette '):
            pal.extend(tuple(bytes.fromhex(x))+(255,) for x in line.split()[1:]);continue
        if ' ' in line:
            name,x,y=line.split();x,y=int(x),int(y);keys[name]=[bytearray(100) for _ in range(100)];continue
        for j,c in enumerate(line):
            if c!='.':keys[name][y][x+j]=ord(c)-64
        y+=1
    return keys,pal

def emit(name,index,rows):
    (FRAMES/f'ori_{name}_{index}.png').write_bytes(png(rows))

def idle():
    original=(FRAMES/'ori_atk1_0.png').read_bytes()
    source=decode_ready(original)
    (FRAMES/'ori_idle_0.png').write_bytes(original)
    # Breath up through the chest, then settle. Hair tips lag the head.
    # Blink is brief and asymmetrical; neither boot nor the foot anchor moves.
    for i,(lift,sway,cloth,blink) in enumerate([
        (1,0,-1,0),(3,1,-2,0),(5,1,-1,0),(4,1,1,0),
        (2,0,2,1),(-1,-1,2,2),(-2,-1,1,0)],1):
        rows=[bytearray(N*4) for _ in range(N)]
        for y in range(90,296):
            # Smooth inverse mapping pins both boots and avoids seams at waist.
            weight=max(0,min(1,(272-y)/75))
            sy=max(0,min(N-1,round(y+lift*weight)))
            for x in range(91,213):
                tail=max(0,min(1,(abs(x-153)-25)/22))*max(0,1-abs(y-204)/51)
                sx=round(x-sway*weight-cloth*tail)
                v=source[sy][4*sx:4*sx+4]
                if blink and (142<=sx<=153 or 167<=sx<=177) and 172<=sy<=185:
                    # Draw a lowered lid inside the eye, never over fringe.
                    if sy<=171+blink*5:v=bytes((251,227,210,255))
                    if 171+blink*5<sy<=173+blink*5:v=bytes((42,42,65,255))
                    if blink==2 and sy>183:v=bytes((251,227,210,255))
                rows[y][4*x:4*x+4]=v
        emit('idle',i,rows)

# key, torso lean, horizontal stretch, vertical stretch, hair follow-through,
# toe lift (logical pixels), boot contact/ground offset, far-leg value swap.
# Key poses are independent designs, not idle resizes. In the run's second
# half the near/far legs trade lighting and weight, not the character's facing.
SEQ={
'run':[('length',1,1,.97,-1,0,0,0),('stride_a',2,.99,.98,1,1,-1,0),
       ('pass',0,.98,1.02,2,2,0,0),('stride_a',-2,.97,1.03,1,3,-3,1),
       ('length',-2,.96,1.01,-1,1,0,1),('pass',1,1,.96,-2,0,0,1),
       ('stride_a',0,1.03,1.01,-1,2,-1,1),('length',2,.97,.99,1,3,-2,0)],
'jump':[('takeoff',1,.97,1.02,-1,0,-1,0),('takeoff',-1,.98,.96,1,2,-2,0),
        ('apex',0,1.03,.96,2,1,-3,0),('apex',-2,1.01,1,3,-1,-1,0),
        ('reach',-1,1,1,2,0,0,0),('reach',1,.95,1.03,3,0,0,0)],
'land':[('reach',0,1,.96,1,0,0,0),('crouch',1,1.02,.92,2,0,0,0),
        ('crouch',2,1.03,.89,0,0,0,0),('crouch',0,1,.99,-2,0,0,0),
        ('watch',-1,.98,.91,-1,0,0,0),('watch',0,1,.98,0,0,0,0)],
'dash':[('crouch',1,.98,.9,-2,0,0,0),('dash',4,1.03,.93,-4,0,0,0),
        ('dash',3,1.05,.96,-3,0,0,0),('stride_a',2,.99,.96,-1,0,0,0)],
'gain':[('watch',0,.98,.96,0,0,0,0),('recoil',1,.95,.93,-1,0,0,0),
        ('offer',-1,.97,.97,1,0,0,0),('offer',0,1,1.02,2,0,0,0),
        ('offer',1,.98,1,0,0,0,0),('watch',0,1,.99,-1,0,0,0)],
'hurt':[('recoil',-3,.98,.99,3,1,-1,0),('recoil',-6,1.02,.96,5,2,-1,0),
        ('recoil',-3,1,.94,3,1,0,0),('crouch',0,.97,.95,1,0,0,0)],
'defeat':[('recoil',-4,1,.96,3,0,0,0),('crouch',-2,1,.94,2,0,0,0),
          ('down',-2,.98,1.02,1,0,0,0),('down',0,1.02,.95,-1,0,0,0),
          ('down',0,1,.98,0,0,0,0)]
}
def frame(key,pal,params):
    _,lean,wide,tall,hair,toe,floor,far=params
    rows=[]
    for y in range(100):
        line=bytearray()
        for x in range(100):
            t=max(0,min(1,(98-y)/58));tail=max(0,min(1,(43-x)/17))*max(0,1-abs(y-65)/24)
            boot=max(0,min(1,(y-83)/12))*max(0,min(1,(x-45)/10))
            sy=round(98+(y-98-floor+toe*boot)/tall)
            sx=round(50+(x-50-lean*t-hair*tail)/wide)
            c=key[sy][sx] if 0<=sx<100 and 0<=sy<100 else 0
            if far and sy>82 and c:
                shift={2:4,3:4,4:3,10:3,11:4,16:17,17:16} if sx<50 else {4:3,10:2,11:3,17:16}
                c=shift.get(c,c)
            line.extend(bytes(pal[c])*3)
        rows.extend([line]*3)
    return rows

def main():
    idle();keys,pal=atlas()
    for name,timeline in SEQ.items():
        for i,params in enumerate(timeline):emit(name,i,frame(keys[params[0]],pal,params))
    print('Built 47 transparent cells; attack art untouched.')
if __name__=='__main__':main()
