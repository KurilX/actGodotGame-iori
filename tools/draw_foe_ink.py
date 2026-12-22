"""Ink-and-thread bestiary. Run from repository root: python -B tools/draw_foe_ink.py
No network, fonts, source images or random seeds required to render. The silhouettes are
original pixel drawings, individually described, with reusable articulation/material primitives.
"""
from pathlib import Path
from math import sin,cos,pi
import json,struct,sys
from foe_ink_pixels import Raster,rgba,mix
from foe_ink_boss_rigs import forge,prism
ROOT=Path(__file__).resolve().parents[1]; A=ROOT/'art/thread'
STUDY=ROOT/'tools/foe_ink_layout.json'
# Region material base, light and thread accent; value ladder always returns to Ori's ink.
COLS=[
 ('7872a8','c1bfdc','c85a7e'),('55797d','a7c5aa','d2829c'),('965c57','d7a677','cf645e'),
 ('7685af','cedde0','b26d92'),('506e91','9ec7c8','cf8495'),('9d775f','e4c994','a05e82'),
 ('8a607a','d6a2a8','ce576c'),('637c87','bfcbd5','d09268'),('8a7890','d9c7a9','b85e72'),
 ('74679d','b9b1d6','8ab8ce'),('555981','aaa6c3','d8af83'),('938474','e5d7b5','bd5774')]
INK=rgba('12142a'); NAVY=rgba('1b2244'); VIO=rgba('4f3d74'); MILK=rgba('f2f8ec'); FACE=rgba('fbe3d2')
def palette(z):
    mid,lite,thread=map(rgba,COLS[z]);return dict(i=INK,d=NAVY,s=mix(NAVY,mid,.48),m=mid,h=lite,
        g=mix(lite,MILK,.68),k=mix(VIO,mid,.48),w=mix(lite,FACE,.70),a=thread,b=mix(thread,FACE,.65),
        v=VIO,n=rgba('7a5fa8'),p=rgba('a98fd6'),e=MILK)
class Pen:
    def __init__(self,z,phase,t=0):
        self.o=Raster(152,130);self.colors=palette(z);self.stage=phase; self.t=t
        self.c,self.f,self.r={'idle':(0,0,0),'tell':(1,0,0),'strike':(0,1,0),'drop':(.1,.12,.9),
            'coil':(.68,0,.15),'follow':(.05,.68,.18),'recover':(.13,.17,.55)}[phase]
        self.dx=round(5*self.c-8*self.f+2*self.r); self.dy=round(5*self.c+4*self.f+4*self.r+sin(t)*1.7)
    def P(self,c,*pts):
        self.o.poly([(round(x+16),round(y+10)) for x,y in pts],self.colors[c])
    def L(self,c,*pts):
        for (x,y),(u,v) in zip(pts,pts[1:]):
            self.o.line((round(x+16),round(y+10)),(round(u+16),round(v+10)),self.colors[c])
    def stamp(self,c,pts,x,y,sx=1,sy=None):
        if sy is None:sy=sx
        self.P(c,*[(x+u*sx,y+v*sy) for u,v in pts])
    def plate(self,x,y,w,h,kind='m',edge='h'):
        # Angular soft bevel, lower shadow steps broader than top glint, like Ori's hair.
        shape=[(-.49,-.13),(-.34,-.41),(-.06,-.53),(.28,-.43),(.48,-.15),(.51,.15),(.29,.39),(.04,.52),(-.31,.40),(-.52,.16)]
        self.stamp('i',shape,x,y,w,h)
        self.stamp('s',shape,x,y-1,w*.91,h*.89)
        self.stamp(kind,[(-.47,-.12),(-.29,-.39),(.02,-.46),(.29,-.33),(.42,-.06),(.29,.10),(.24,.23),(-.05,.19),(-.22,.32),(-.43,.13)],x,y,w,h)
        self.stamp(edge,[(-.39,-.16),(-.24,-.33),(-.04,-.39),(.21,-.33),(.05,-.25),(-.17,-.24),(-.30,-.11)],x,y,w,h)
    def leaf(self,p,q,width,c='m',light='h',bend=0):
        x,y=p;u,v=q;vx,vy=u-x,v-y;length=max(1,(vx*vx+vy*vy)**.5);nx,ny=-vy/length,vx/length
        def point(t,n):return (x+t*vx+(n+bend*sin(pi*t))*nx,y+t*vy+(n+bend*sin(pi*t))*ny)
        self.P('i',p,point(.19,-width*.75),point(.48,-width),point(.75,-width*.55),q,point(.57,width*.65),point(.22,width*.80))
        self.P(c,point(.08,0),point(.24,-width*.62),point(.48,-width*.75),point(.76,-width*.31),point(.93,0),point(.52,width*.33),point(.24,width*.51))
        self.P(light,point(.19,-width*.22),point(.32,-width*.61),point(.49,-width*.61),point(.68,-width*.32),point(.48,-width*.34))
    def spar(self,p,k,q,width,c='m'):
        self.leaf(p,k,width,c,'h');self.leaf(k,q,width*.69,c,'h')
    def stitch(self,x,y,s=1):
        self.stamp('i',[(-5,-2),(-2,-3),(0,-1),(4,-4),(5,-1),(3,1),(6,4),(2,3),(0,1),(-3,3),(-5,2)],x,y,s)
        self.stamp('a',[(-4,-2),(-1,-1),(0,0),(4,-3),(4,-1),(1,1),(4,3),(1,2),(0,1),(-3,2)],x,y,s)
        self.L('b',(x-s,y),(x,y-s))
    def gaze(self,x,y,s=1):
        self.stamp('i',[(-4,-3),(2,-3),(3,-1),(1,3),(-2,4),(-4,1)],x,y,s)
        self.stamp('e',[(-3,-2),(-1,-2),(-2,0),(-3,0)],x,y,s)
        self.stamp('n',[(0,0),(2,-1),(1,2),(-1,2)],x,y,s)
    def fin(self,x,y,n,side=1,size=1):
        """Serrated silk fold tapering back into a hooked point."""
        self.stamp('i',[(-2,-2),(3,-5),(13,-4),(24,-9),(19,-2),(23,-2),(14,4),(15,7),(6,7),(-2,3)],x,y,side*size,size)
        self.stamp('m',[(0,-2),(6,-3),(15,-4),(20,-6),(13,0),(17,-1),(10,4),(7,5),(1,2)],x,y,side*size,size)
        self.L('h',(x+3*side*size,y-2*size),(x+10*side*size,y-3*size))
# Each row is a different species grammar, not a recolour index.
# Ground: anatomy, ears/horns/lure, tail, primary proportions.
GROUND=[
 ('hare','ears','puff',32,27),('cap','sprout','none',35,31),('scarab','prongs','none',44,28),
 ('fox','fox','brush',41,22),('crab','claws','none',43,21),('scorpion','claws','sting',42,22),
 ('wolf','thorn','vine',44,26),('hound','gear','cable',43,24),('book','pages','mark',41,24),
 ('boar','crystal','spike',48,28),('cat','star','curl',36,26),('larva','silk','silk',51,21)]
FLY=['wick','spore','chick','owl','medusa','sunbug','butterfly','hawk','candle','shardbat','orbit','moth']
HEAVY=['turtle','stag','furnace','bellbear','coral','lancer','rose','windmill','scribe','rhino','orrery','mantis']
BOSS=['watch','queen','smith','crane','tide','jackal','duelist','rider','archivist','colossus','blackknight','weaver']
def pattern(p,x,y,kind,s=1):
    # A small, placed motif (never pixel noise or dithering).
    if kind in ('star','orbit','orrery','blackknight'):
        p.stamp('g',[(0,-6),(2,-2),(6,-1),(2,1),(0,6),(-2,1),(-6,-1),(-2,-2)],x,y,s)
    elif kind in ('gear','sunbug','furnace','windmill'):
        p.plate(x,y,10*s,10*s,'a','b');p.stamp('d',[(-2,-2),(1,-2),(2,0),(0,2),(-2,1)],x,y,s)
    elif kind in ('crystal','shardbat','rhino','colossus'):
        p.leaf((x,y+5*s),(x+2*s,y-7*s),3*s,'h','g')
    elif kind in ('spore','cap','queen','stag'):
        for dx,dy,rr in [(-3,0,2),(2,-2,1.6),(5,1,1)]:p.plate(x+dx*s,y+dy*s,rr*2*s,rr*s,'g','g')
    else:p.stitch(x,y,s)
def animal(p,z):
    kind,ear,tail,w,h=GROUND[z];cx,cy=57+p.dx,61+p.dy; ex,ey=cx-w*.36-5,cy-h*.28-4
    f,c,r=p.f,p.c,p.r;wave=sin(p.t)
    if kind=='cap':
        # Red-cap fungus has skirt feet and a broad asymmetric, chipped umbrella.
        for a in [-1,1]:p.spar((cx+a*5,cy+9),(cx+a*(9+4*c),cy+19),(cx+a*12-4*f,cy+22),5,'w')
        p.plate(cx,cy+4,23,28,'w','g');p.gaze(cx-5,cy+3,.79)
        p.stamp('i',[(-24,2),(-18,-5),(-14,-14),(-5,-23),(6,-25),(16,-19),(20,-12),(17,-8),(25,-3),(25,1),(16,6),(8,4),(-1,7),(-12,5)],cx,cy-7)
        p.stamp('m',[(-20,0),(-14,-7),(-11,-15),(-4,-21),(6,-23),(14,-17),(17,-12),(15,-8),(21,-4),(23,0),(12,0),(3,-2),(-7,2)],cx,cy-7)
        p.stamp('h',[(-15,-5),(-11,-15),(-3,-21),(5,-21),(1,-16),(-7,-13)],cx,cy-7);pattern(p,cx+5,cy-20,'cap');return
    if kind=='book':
        for a in [-1,1]:p.spar((cx+a*5,cy+7),(cx+a*11,cy+14),(cx+a*15-5*f,cy+18),3)
        for side in [1,-1]:
            x=cx; y=cy-4;d=side;up=16*c+8*f
            p.stamp('i',[(0,5),(2,-8),(18,-19-up),(25,-14-up),(20,5),(3,16)],x,y,d,1)
            p.stamp('w',[(2,2),(4,-7),(18,-16-up),(22,-14-up),(16,3),(4,11)],x,y,d,1)
            for k in [0,4]:p.L('m',(x+5*d,y+1+k),(x+16*d,y-6-up+k))
        p.plate(cx-4,cy+3,13,10,'v','n');p.gaze(cx-6,cy+3,.63);p.leaf((cx+8,cy+10),(cx+21,cy+20+4*wave),3,'a','b');return
    if kind=='larva':
        for j in range(5,-1,-1):
            x=cx+(j-2)*6; y=cy+sin(j*.9+p.t)*3
            p.leaf((x,y+2),(x-3+4*f,y+11-j*.2),3,'d','s');p.plate(x,y,14-j*.9,15-j*1.3,'w','g')
        ex=cx-16;ey=cy-3;p.plate(ex,ey,17,16,'w','g');p.gaze(ex-4,ey-2,.62)
        for d in [-1,1]:p.leaf((ex+d*3,ey-5),(ex+d*6-2*f,ey-13-3*c),1.8,'m','h')
        p.stitch(cx-8,cy+3,.64);return
    if tail not in ('none','silk'):
        x=cx+w*.35;y=cy
        if tail=='puff':p.plate(x+6,y-4,15,14,'w','g')
        elif tail=='sting':
            p.spar((x,y),(x+15+2*c,y-13),(x+10,y-29-5*c),5);p.leaf((x+10,y-29),(x-2-7*f,y-24+3*f),5,'a','b')
        elif tail in ('brush','vine','spike'):
            p.leaf((x,y+1),(x+21+4*f,y-19+6*c+3*wave),8 if tail!='spike' else 5,'m','h',-3)
            if tail=='vine':p.leaf((x+9,y-9),(x+10,y-18),3,'a','b')
            if tail=='brush':p.leaf((x+13,y-11),(x+23,y-19+6*c+3*wave),4,'w','g')
        else:
            p.spar((x,y),(x+15,y-6),(x+19,y-17+4*c+2*wave),3,'m')
            p.leaf((x+19,y-17),(x+12,y-20+2*c),3,'h','g')
    if kind in ('scarab','crab','scorpion'):
        for j in [1,0,-1]:
            for far in [1,0]:
                x=cx+j*9+far*3;y=cy+1-far*3
                p.spar((x,y),(x+j*5+4+far*2,y+5),(x+j*8-5*f,y+13-far*3+2*wave),3.3,'s' if far else 'm')
    else:
        for i in [1,3,0,2]:
            back=i%2; fore=i>=2;x=cx+(-1 if fore else 1)*w*.28+back*4
            k=(x+(4 if fore else 7)+(-2 if back else 1)*wave,cy+h*.35+3)
            end=(x-5-(8*f if fore else -5*f)+(4 if back else -1)*wave,cy+h*.67+3-back*3-2*c)
            p.spar((x,cy+4),k,end,5 if not back else 4,'s' if back else 'm');p.leaf(end,(end[0]-5,end[1]+1),2,'s','h')
    p.plate(cx,cy,w,h,'m','h')
    if kind in ('scarab','crab','scorpion'):
        p.plate(cx+2,cy-3,w*.94,h*.83,'s','h');p.L('m',(cx-7,cy-h*.34),(cx+2,cy-h*.11),(cx+9,cy+h*.18));p.plate(ex,ey+5,17,13,'m','h');p.gaze(ex-5,ey+3,.7)
        if ear=='claws':
            for offset in [4,-2]:
                x=ex-3-offset;y=ey+8+offset
                p.spar((x,y),(x-7,y+7),(x-15-8*f,y+2-8*c),3,'m')
                p.leaf((x-13-8*f,y+2-8*c),(x-19-8*f,y-7-8*c),4,'m','h')
                p.leaf((x-13-8*f,y+2-8*c),(x-22-8*f,y-1-8*c),3,'h','g')
        else:
            for k in [0,4]:p.leaf((ex-3+k,ey+4),(ex-8+k-5*f,ey-4-k-4*c),3,'h','g')
        pattern(p,cx+3,cy-6,'furnace' if kind=='scarab' else 'seam',.68);return
    p.plate(ex,ey,26 if kind!='hare' else 24,24,'m','h')
    p.stamp('w',[(-10,-1),(-4,0),(2,4),(5,5),(1,9),(-7,8),(-14,5),(-15,3)],ex,ey)
    p.stamp('i',[(-14,2),(-11,2),(-13,5),(-15,4)],ex,ey);p.gaze(ex-6,ey-2,.85)
    if ear in ('ears','fox','thorn','gear','star'):
        for idx in [1,0]:
            x=ex+1+idx*6;y=ey-7;length=(21 if ear=='ears' else 12)+idx*3
            tip=(x+(6 if ear=='ears' else 3)+4*c-5*f+idx*4,y-length+7*c)
            p.leaf((x,y),tip,4.6 if ear=='ears' else 5.8,'s' if idx else 'm','h')
            if ear!='gear':p.leaf((x,y-2),(tip[0]-1,tip[1]+4),2,'a','b')
        if ear=='gear':pattern(p,ex+8,ey,'gear',1.05)
    if ear in ('crystal','thorn'):
        for i in [0,1,2]:p.leaf((cx+(i-1)*7,cy-8),(cx+(i-1)*10+6,cy-19-i%2*4+4*c),4,'h' if ear=='crystal' else 'a','g' if ear=='crystal' else 'b')
    if ear=='star':pattern(p,ex+4,ey-9,'star',.60)
    p.stitch(ex+7,ey+6,.85)

def wing(p,x,y,side,form,span,up,far=False):
    d=side; fill='s' if far else 'm'; hi='m' if far else 'h'
    if form in ('butterfly','moth','spore','queen','weaver'):
        pts=[(0,0),(.18,-.52),(.52,-.91),(.95,-1.08),(1.04,-.76),(.92,-.27),(.64,-.03),(.80,.10),(.66,.46),(.40,.53),(.16,.28)]
        if form=='moth':pts[4:7]=[(.96,-.65),(.78,-.30),(.55,-.05)];pts[8:10]=[(.88,.59),(.55,.34)]
        if form=='spore':pts[3:6]=[(.74,-.99),(1.02,-.73),(.91,-.37)]
        def tr(u,v):return (x+d*u*span, y+v*span+u*up)
        p.P('i',*[tr(u,v) for u,v in pts]);p.P(fill,*[tr(.94*u,.89*v) for u,v in pts])
        p.P(hi,*[tr(u,v) for u,v in [(.17,-.28),(.46,-.73),(.83,-.93),(.60,-.55),(.46,-.28)]])
        p.P('k',*[tr(u,v) for u,v in [(.19,.00),(.53,-.24),(.84,-.32),(.58,-.09),(.23,.10)]])
        p.leaf(tr(.36,.18),tr(.64,.30),2,'a','b')
    elif form in ('shardbat','rider'):
        pts=[(0,0),(.32,-.73),(.67,-.94),(.97,-.55),(.76,-.42),(.70,-.17),(.53,-.29),(.32,.04),(.16,-.04)]
        def tr(u,v):return x+d*u*span,y+v*span+u*up
        p.P('i',*[tr(u,v) for u,v in pts]);p.P(fill,*[tr(u*.93,v*.89) for u,v in pts])
        for a,b in [((.35,-.58),(.68,-.82)),((.4,-.59),(.67,-.24)),((.38,-.59),(.29,-.06))]:p.L(hi,tr(*a),tr(*b))
    elif form in ('wick','sunbug'):
        p.leaf((x,y),(x+d*span,y-.91*span+up),span*.24,fill,'g' if not far else hi,span*.12)
        p.leaf((x+d*2,y+2),(x+d*.83*span,y+up*.5+span*.05),span*.17,fill,hi)
    else:
        # Three clearly stepped primaries rather than sawtooth outline noise.
        for j in [2,1,0]:
            p.leaf((x,y+j*2),(x+d*span*(1-.12*j),y-span*(.9-.27*j)+up),span*(.15+.015*j),fill,hi,-d*span*.09)
        p.plate(x+d*span*.32,y-span*.20+up*.28,span*.49,span*.25,fill,hi)
def fringe(p,x,y,num=4,sz=1):
    for j in range(num):
        i=j-(num-1)*.5;lean=sin(j*.9+p.t)*3
        p.spar((x+i*5*sz,y),(x+(i*6+lean)*sz,y+(7+abs(i))*sz),(x+(i*7+lean+4*p.f)*sz,y+(13+3*sin(j))*sz),1.8*sz,'h')
def flyer(p,z):
    kind=FLY[z];x,y=52+p.dx,52+p.dy;up=p.c*7-p.f*12+sin(p.t)*6+3*p.r
    if kind=='medusa':
        fringe(p,x,y+5,6);p.plate(x,y,39+10*p.f-4*p.c,26-5*p.f+4*p.c,'m','h')
        p.stamp('h',[(-17,1),(-11,-4),(-5,-4),(1,-7),(6,-6),(3,-2),(-7,0),(-13,4)],x,y)
        p.stamp('w',[(-16,2),(-10,5),(-5,3),(0,6),(7,4),(13,5),(16,1),(9,8),(-7,10)],x,y)
        p.gaze(x-7,y+3,.8);p.stitch(x+3,y+9,.7);return
    if kind=='candle':
        fringe(p,x+1,y+8,3);p.plate(x,y+2,19,26,'w','g')
        p.leaf((x,y-6),(x-4-8*p.f,y-26+3*p.c),7,'a','b',-2)
        p.leaf((x,y-6),(x+2-5*p.f,y-18),3,'h','g');p.gaze(x-5,y+1,.7)
        for d in [-1,1]:p.leaf((x+d*7,y+5),(x+d*19,y-1+up),3.4,'k','p')
        p.stitch(x+3,y+7,.68);return
    if kind=='orbit':
        for i in [1,-1]:
            pts=[(x+cos(t*pi/8)*(21+3*p.f),y+sin(t*pi/8)*(7+6*p.c)+i*cos(t*pi/8)*(7+7*p.f)+up*.13) for t in range(17)]
            p.L('s',*pts);p.L('h',*pts[8:15])
        p.plate(x,y,24,21,'m','h');p.plate(x-2,y,17,12,'w','g');p.gaze(x-3,y,1.15)
        for xx,yy in [(-19,5),(19,-4),(3,-16)]:pattern(p,x+xx,y+yy,'star',.6)
        return
    bird=kind in ('hawk','owl','chick')
    wing(p,x+4,y+1,1,kind,20 if kind!='hawk' else 26,up-3,True)
    if bird:
        p.leaf((x+6,y+5),(x+20,y+16+up*.25),4.8,'s','m')
        p.plate(x,y+4,23,18,'m','h')
        p.leaf((x-4,y+8),(x+4,y+12),4,'w','g')
        p.plate(x-6,y-3,17 if kind!='owl' else 23,19 if kind=='owl' else 16,'m','h')
        p.leaf((x-13,y-1),(x-21-3*p.f,y+2),3.3,'a','b');p.gaze(x-10,y-4,.81)
        if kind=='owl':
            for i in [-1,1]:p.leaf((x-5+i*5,y-8),(x-4+i*10,y-17+3*p.c),3.4,'s','h')
        else:p.fin(x,y-10,1,1,.55 if kind=='chick' else .78)
        wing(p,x+1,y+3,1,kind,24,up+2);p.stitch(x-6,y+7,.7);return
    wing(p,x-3,y,-1,kind,17 if kind=='wick' else 21,up+1)
    p.plate(x+1,y+2,16 if kind!='sunbug' else 22,22,'m','h');p.plate(x-4,y-6,13,13,'w','g')
    p.gaze(x-6,y-7,.66)
    for i in [-1,1]:
        p.spar((x-3+i*3,y-10),(x-5+i*5,y-15),(x-4+i*7,y-17+up*.16),1.6,'s')
    if kind=='wick':p.plate(x+3,y+8,12,12,'a','b');p.plate(x+2,y+7,6,5,'g','g')
    elif kind=='spore':p.plate(x-4,y-11,17,8,'m','h');pattern(p,x-4,y-12,'spore',.55)
    elif kind=='shardbat':p.leaf((x+3,y+9),(x+5,y+19),4,'h','g')
    else:pattern(p,x+2,y+5,'sunbug' if kind=='sunbug' else 'mask',.7)
def shell(p,x,y,w,h,kind):
    p.plate(x,y,w,h,'m','h')
    for j in [-1,0,1]:
        xx=x+j*w*.22;yy=y-abs(j)*1.2
        p.stamp('s',[(-.45,-.02),(-.20,-.43),(.11,-.50),(.46,-.17),(.22,.20),(-.14,.41)],xx,yy,w*.31,h*.62)
        p.stamp('h',[(-.38,-.08),(-.17,-.35),(.08,-.41),(.18,-.28),(-.06,-.22),(-.21,-.02)],xx,yy,w*.31,h*.62)
    pattern(p,x+1,y-2,kind,.85)
def heavy(p,z):
    kind=HEAVY[z];x,y=55+p.dx,55+p.dy;f,c=p.f,p.c
    if kind in ('lancer','scribe','furnace','coral','rose','windmill','orrery'):
        armored(p,kind,False);return
    if kind=='mantis':
        for s in [1,-1]:
            p.spar((x+s*3,y+8),(x+s*17,y+17),(x+s*21+4*f,y+25),3,'m')
            p.spar((x+s*4,y+4),(x+s*18,y+8),(x+s*23,y+17),3,'m')
        p.leaf((x,y+4),(x+22,y+12-4*c),8,'m','h')
        p.leaf((x+4,y+6),(x-8,y-13),7,'h','g');p.plate(x-9,y-14,20,13,'m','h');p.gaze(x-14,y-14,.7)
        for k in [1,0]:
            hand=(x-11-k*5-13*f,y-4-10*c+k*5);p.spar((x-4,y-4),(x-9+7*c,y+6),hand,4,'m')
            p.leaf(hand,(hand[0]-14+8*c,hand[1]-15+19*f),5,'w','g',-3)
        p.stitch(x+8,y+7,.7);return
    w,h=(46,25) if kind=='turtle' else (42,30) if kind in ('rhino','bellbear') else (38,24)
    for j in [1,3,0,2]:
        far=j%2;front=j>=2;xx=x+(-1 if front else 1)*w*.32+far*3;yy=y+h*.26-2*far
        end=(xx-4-(7*f if front else -5*f)+sin(p.t)*2*(1 if front else -1),y+h*.59+5-far*3-2*c)
        p.spar((xx,yy),(xx+3,yy+7),end,5.2,'s' if far else 'm');p.leaf(end,(end[0]-5,end[1]+1),2.4,'w','g')
    if kind=='turtle':shell(p,x,y-2,w,h+3,'turtle')
    else:p.plate(x,y,w,h,'m','h')
    ex,ey=x-w*.43,y-2
    if kind=='bellbear':p.plate(ex,ey,23,22,'m','h');p.plate(ex+5,ey-9,10,9,'s','m');p.plate(x+7,y-13,20,17,'h','g');p.stamp('s',[(-8,2),(7,1),(8,3),(-9,5)],x+7,y-11)
    elif kind=='stag':
        p.plate(ex,ey,20,20,'s','h')
        for j in [1,0]:
            xx=ex+3+j*5;yy=ey-6;p.spar((xx,yy),(xx-j*2,yy-10),(xx-8-j*2,yy-18+5*c),3,'w')
            p.leaf((xx,yy-10),(xx+5,yy-17),2.5,'h','g')
        shell(p,x+4,y-2,37,24,'stag')
    else:
        p.plate(ex,ey,21,16,'m','h');p.stamp('w',[(-10,-1),(-4,1),(4,3),(5,6),(-2,9),(-11,6)],ex,ey)
        if kind=='rhino':
            p.leaf((ex-7,ey),(ex-19-5*f,ey-15+5*c),6,'h','g')
            for k in range(3):p.leaf((x+(k-1)*8,y-8),(x+(k-1)*10+3,y-18-k%2*4),4,'h','g')
    p.gaze(ex-5,ey-3,.83);p.stitch(ex+7,ey+5,.8)

# Garment/drape, mantle cut, headdress, tool, stance. IDs also drive bespoke detailing.
DRESS={
 'watch':('robe','cape','moon','lantern',-1),'queen':('petal','veil','cap','spores',0),
 'smith':('apron','pauldron','kiln','hammer',1),'jackal':('kilt','cape','hound','crook',1),
 'duelist':('split','petals','rose','sabre',-1),'rider':('split','wing','helm','lance',1),
 'archivist':('robe','pages','paper','book',0),'colossus':('stone','shards','prism','fist',2),
 'blackknight':('plate','cape','eclipse','glaive',1),'weaver':('ribbon','ribbons','hair','spindle',-1),
 'lancer':('split','veil','wrap','lance',1),'scribe':('robe','pages','scroll','book',0),
 'furnace':('stone','pauldron','kiln','fist',2),'coral':('kilt','fronds','coral','trident',0),
 'rose':('plate','petals','rose','sabre',0),'windmill':('stone','rotor','helm','fist',1),
 'orrery':('robe','orbits','eclipse','orb',0),'warden':('split','cape','mask','key',1)}
def halo(p,x,y,rx,ry,tilt=0):
    points=[(x+rx*cos(i*pi/12),y+ry*sin(i*pi/12)+tilt*cos(i*pi/12)) for i in range(25)]
    p.L('s',*points);p.L('h',*points[12:21]);p.L('g',*points[15:19])
def crown(p,x,y,what,sc=1):
    if what=='cap':
        p.stamp('i',[(-25,1),(-18,-7),(-9,-14),(0,-19),(10,-15),(17,-9),(26,-3),(22,3),(11,5),(4,2),(-6,5),(-15,4)],x,y,sc)
        p.stamp('m',[(-21,0),(-13,-8),(-1,-16),(8,-13),(15,-7),(22,-2),(14,0),(5,-2),(-5,1)],x,y,sc)
        p.stamp('h',[(-17,-3),(-8,-10),(0,-15),(5,-13),(-4,-7)],x,y,sc);pattern(p,x+5,y-6,'cap',sc);return
    if what in ('rose','coral','prism'):
        for j in [-2,-1,0,1,2]:
            length=(11+5*(1-abs(j)/2))*sc
            p.leaf((x+j*3*sc,y+2*sc),(x+j*8*sc,y-length+abs(j)*sc),3.6*sc,'a' if what=='rose' else 'h','b' if what=='rose' else 'g')
            if what=='coral' and j!=0:p.leaf((x+j*5*sc,y-5*sc),(x+(j*6+3)*sc,y-10*sc),1.8*sc,'m','h')
        return
    if what in ('moon','eclipse','mask'):
        if what!='mask':halo(p,x+2,y-3,14*sc,12*sc)
        for j in [-1,1]:
            p.spar((x+j*5*sc,y+3*sc),(x+j*12*sc,y-3*sc),(x+j*10*sc,y-11*sc),3.1*sc,'h')
            if what=='eclipse':p.leaf((x+j*11*sc,y-4*sc),(x+j*18*sc,y-6*sc),2.7*sc,'s','h')
        if what=='moon':p.stitch(x+9*sc,y+4*sc,sc)
        return
    if what in ('helm','hound'):
        for j in [1,-1]:
            p.leaf((x+j*5*sc,y+2*sc),(x+j*(11 if what=='hound' else 14)*sc,y-(18 if what=='hound' else 9)*sc),4*sc,'s','h')
        if what=='helm':p.fin(x+3*sc,y-3*sc,1,1,sc*.72)
        return
    if what in ('paper','scroll','wrap'):
        p.stamp('i',[(-10,-1),(-11,-5),(-3,-8),(2,-14),(11,-13),(9,-3),(5,2)],x,y,sc)
        p.stamp('w',[(-8,-2),(-4,-6),(0,-7),(3,-12),(9,-11),(7,-5),(4,-1)],x,y,sc)
        p.L('a',(x+2*sc,y-6*sc),(x+6*sc,y-8*sc))
        return
    if what=='kiln':
        for j in [-1,1]:
            p.stamp('i',[(-2,5),(-3,-4),(-5,-5),(-5,-8),(2,-10),(5,-8),(5,-5),(3,-4),(4,5)],x+j*7*sc,y-1*sc,sc,sc*(1 if j<0 else 1.45))
            p.L('a',(x+(j*7-3)*sc,y-8*sc),(x+(j*7+2)*sc,y-9*sc))
        return
    if what=='hair':
        p.L('p',(x-3*sc,y+1*sc),(x-6*sc,y-7*sc),(x-1*sc,y-12*sc),(x+4*sc,y-11*sc))
        p.L('h',(x+1*sc,y-1*sc),(x+6*sc,y-9*sc),(x+12*sc,y-8*sc))
        p.stitch(x+10*sc,y+3*sc,sc)
def armored(p,kind,big=True):
    skirt,mantle,hat,tool,build=DRESS[kind]; c,f,r=p.c,p.f,p.r
    x=53+p.dx+(4 if build==2 else 0);y=40+p.dy; stride=8+build*2+7*f;wide=17+build*2
    if kind=='weaver':wide=15
    # Far equipment and cloak are behind the face and front hand.
    if mantle in ('orbits','ribbons') or kind in ('blackknight','watch'):
        halo(p,x+4,y+4,23 if kind!='weaver' else 27,17,-8 if kind=='orrery' else -4)
    if mantle=='wing':
        wing(p,x+6,y+1,1,'rider',32,-8+10*c-12*f);wing(p,x-4,y+1,-1,'rider',20,-1+5*c)
    if mantle=='rotor':
        for a in [0,1,2,3]:
            ang=a*pi/2+p.t*.13-.35;px=x+9;py=y-3
            p.leaf((px,py),(px+cos(ang)*24,py+sin(ang)*24),5,'m','h',-3)
    for j in [1,-1]:
        xx=x+j*4;yy=y+22
        knee=(xx+j*(stride*.67)-2*f,yy+12-3*c+(2 if j>0 else 0))
        toe=(x+j*stride-5*f+(3 if j>0 else -2)*sin(p.t),y+48-2*(j>0)-5*c)
        p.spar((xx,yy),knee,toe,5,'s' if j>0 else 'm');p.leaf(toe,(toe[0]-7,toe[1]+2),3,'d','h')
    # Back drape swings away from active shoulder; front and back hems don't merge.
    if mantle in ('cape','veil','pages','petals','ribbons','fronds','shards'):
        for j in range(4):
            bx=x+3+j*2;by=y-1+j;xx=x+12+j*(5 if mantle!='ribbons' else 8)+6*f;yy=y+37+((j*7)%13)-3*j-5*c
            if mantle in ('ribbons','fronds','pages'):
                p.spar((bx,by),(xx-5,yy-15),(xx+(6 if j%2 else -3),yy),3.1 if mantle=='ribbons' else 4.5,
                       'a' if mantle=='ribbons' and j%2==0 else 's' if j%2 else 'm')
                if mantle=='pages':p.L('h',(xx-2,yy-10),(xx+1,yy-7))
            else:
                p.leaf((bx,by),(xx,yy),7 if mantle!='shards' else 5,'s' if j%2 else 'm','h',-2.7)
    # Rear hand and structural overcoat; split tails have visible negative space.
    p.spar((x+8,y),(x+wide+2,y+8+5*c),(x+wide+7+3*f,y+17-5*c),5,'s')
    if skirt in ('stone','plate'):
        p.plate(x,y+13,wide*1.45,28,'s','h')
        for j in [2,1,0]:
            yy=y+17+j*7;ww=wide*(.78+.14*j)
            p.stamp('i',[(-1,-.3),(-.46,-.58),(.56,-.52),(1,-.21),(.80,.38),(.18,.56),(-.19,.39),(-.69,.52)],x,yy,ww,10)
            p.stamp('m',[(-.87,-.2),(-.42,-.39),(.48,-.35),(.87,-.13),(.59,.07),(.2,.25),(-.31,.16),(-.63,.26)],x,yy,ww,10)
    else:
        spread=wide*(1.16 if skirt in ('petal','robe','ribbon') else .91)
        p.stamp('i',[(-.5,0),(.5,-.05),(.63,.37),(1,.94),(.46,1.03),(.12,.86),(-.19,.99),(-.44,.92),(-1,1.04),(-.71,.54)],x,y+3,spread,39-3*c)
        p.stamp('s',[(-.44,.04),(.47,.01),(.55,.43),(.87,.9),(.43,.96),(.12,.79),(-.20,.92),(-.46,.84),(-.88,.96),(-.61,.49)],x,y+3,spread,38-3*c)
        for j in [-1,0,1]:
            xx=x+j*spread*.57;yy=y+39+2*(j%2);p.leaf((x+j*3,y+11),(xx+f*3,yy),
            4 if skirt!='petal' else 6,'w' if (j==0 and skirt in ('robe','apron')) else 'm','h',j*2)
    # Structured bodice / lapel with a single vermilion binding; ivory face carries a quiet eye.
    p.plate(x,y+3,wide*1.46,24,'m','h')
    p.stamp('w',[(-8,-6),(-3,-5),(1,-1),(7,-6),(6,-1),(2,7),(-2,8),(-5,1)],x,y)
    p.stamp('k',[(-7,11),(-1,12),(8,9),(10,12),(4,15),(-6,15)],x,y)
    p.stitch(x+2,y+1,.90)
    for j in [1,-1]:
        xx=x+j*(wide*.64); yy=y-2+(2 if j<0 else -1)
        if mantle in ('pauldron','shards','rotor') or skirt=='plate':
            p.plate(xx,yy,14 if build!=2 else 20,12,'m','h')
            if mantle=='shards':p.leaf((xx,yy),(xx+j*7,yy-14),4,'h','g')
        elif mantle=='petals':p.leaf((xx-j*3,yy),(xx+j*11,yy+9),5,'a','b',-1)
        else:p.leaf((xx-j*4,yy-2),(xx+j*5,yy+9),4.5,'s','h')
    hx=x-3-2*f;hy=y-13-2*c
    p.plate(hx,hy,22 if build<2 else 25,23,'m','h')
    if kind=='weaver':
        p.plate(hx-2,hy+2,16,16,'w','g')
        for j in [-1,1]:p.leaf((hx+j*6,hy-6),(hx+j*12+4*f,hy+18+4*(j>0)),4.8,'n','p')
        for j in [0,1,2]:p.leaf((hx+j*4-6,hy-8),(hx+j*3-9,hy+1+(j%2)*3),3.6,'n','p')
        p.gaze(hx-5,hy+3,.72)
    elif kind=='jackal':
        p.leaf((hx-4,hy+1),(hx-18,hy+4),5,'w','g');p.gaze(hx-7,hy,.83)
    elif kind in ('colossus','furnace','windmill','rider','blackknight'):
        p.stamp('i',[(-11,-2),(-6,-5),(4,-4),(9,-1),(4,3),(-4,4),(-10,2)],hx,hy)
        p.leaf((hx-8,hy),(hx+3,hy-2),1.7,'b','g');p.leaf((hx+5,hy+3),(hx+1,hy+10),3,'m','h')
    else:
        p.stamp('w',[(-9,-4),(-4,-5),(2,-2),(7,-3),(6,4),(1,10),(-3,8),(-8,4)],hx,hy)
        p.gaze(hx-5,hy,.82)
        if kind in ('watch','warden'):p.L('a',(hx+1,hy-2),(hx-1,hy+2),(hx+2,hy+4))
    crown(p,hx,hy-7,hat)
    # Hand changes level & elbow opens before strike; weapons are animated independently of torso.
    shoulder=(x-wide*.50,y+1);elbow=(x-15+7*c-5*f,y+10-7*c+3*r)
    palm=(x-22+12*c-12*f+4*r,y+9-15*c+5*f+5*r)
    p.spar(shoulder,elbow,palm,4.7,'m');px,py=palm
    if tool in ('lance','sabre','glaive','trident','crook','key'):
        tx=px-6-17*f+13*c;ty=py-28+19*f-7*c
        p.leaf((px+3,py+10),(tx,ty),2.1,'m','h')
        if tool in ('glaive','sabre'):
            p.leaf((px-3,py-4),(tx-10,ty-5),4.5,'w','g',-4)
        elif tool=='trident':
            for j in [-1,0,1]:p.leaf((tx,ty+4),(tx+j*6,ty-6+abs(j)*3),2,'h','g')
        elif tool=='crook':p.spar((tx,ty+3),(tx-8,ty-5),(tx-13,ty+2),3,'h')
        elif tool=='key':p.stamp('h',[(-7,1),(-6,-5),(-2,-7),(2,-5),(2,-2),(-2,-1),(-1,2)],tx,ty)
        else:p.leaf((tx+2,ty+6),(tx-2,ty-7),3.4,'w','g')
        p.stitch(px+1,py-6,.67)
    elif tool=='hammer':
        tx=px-7-8*f+6*c;ty=py-20+16*f;p.leaf((px+1,py+4),(tx,ty),2.7,'m','h')
        p.plate(tx,ty,25,14,'s','h');pattern(p,tx,ty,'furnace',.7)
    elif tool in ('book','lantern','spores','orb','spindle'):
        lx=px-1-5*f;ly=py-5-4*c
        if tool=='book':
            for d in [-1,1]:p.stamp('w',[(0,1),(1,-5),(7,-8),(10,-6),(8,2),(1,5)],lx,ly,d,1)
            p.L('a',(lx,ly+3),(lx-2,ly+7))
        elif tool=='spores':
            for j in range(3):p.plate(lx+(j-1)*6,ly-4-(j%2)*8,6,5,'h','g')
        elif tool=='spindle':
            p.leaf((lx+4,ly+5),(lx-12-5*f,ly-16+10*f),2.3,'w','g')
            p.L('a',(lx-8,ly-10),(lx-16,ly-5),(lx-11,ly+4),(lx-3,ly+3))
        else:
            p.L('h',(lx,ly-4),(lx-4,ly+3));p.plate(lx-5,ly+6,15,18,'m','h');p.plate(lx-6,ly+5,6,10,'b','g')
    else:
        p.plate(px-2,py,17 if kind=='colossus' else 13,15,'m','h');pattern(p,px-3,py-1,'crystal' if kind=='colossus' else 'gear',.68)
    p.plate(px,py,7,7,'w' if build<2 else 'm','g')
def lord(p,z):
    kind=BOSS[z]
    if kind=='smith':forge(p);return
    if kind=='colossus':prism(p);return
    if kind=='crane':
        x,y=54+p.dx,55+p.dy;c,f=p.c,p.f
        for d in [1,-1]:
            k=(x+d*(8+3*f),y+14);p.spar((x+d*5,y+2),k,(k[0]-2-d*3,y+35-3*c),2.6,'s');p.leaf((k[0]-2-d*3,y+35-3*c),(k[0]-9-d*3,y+35-3*c),1.8,'h','g')
        wing(p,x+1,y-3,1,'hawk',31,-8+12*c-11*f,True);p.plate(x,y,34,24,'w','g')
        neck=(x-13,y-14-6*c);p.spar((x-8,y),neck,(x-8-8*f,y-28+3*f),5,'w')
        ex,ey=x-10-8*f,y-29+3*f;p.plate(ex,ey,18,14,'w','g');p.leaf((ex-6,ey),(ex-23-4*f,ey+2),2.7,'h','g');p.gaze(ex-5,ey-1,.7)
        p.fin(ex+1,ey-6,1,1,.80);p.stitch(ex+5,ey+4);wing(p,x+3,y-3,1,'hawk',34,2+12*c-9*f)
        p.plate(x+7,y+8,10,12,'a','b');return
    if kind=='tide':
        x,y=52+p.dx,42+p.dy;up=p.c*6-p.f*10
        for i in range(7):
            j=i-3;mid=(x+j*(5+2*p.f)+sin(i+p.t)*3,y+20+3*cos(i));end=(x+j*(8+3*p.f)+sin(i+p.t)*6,y+35+(i%2)*8+up*.35)
            p.spar((x+j*4,y+4),mid,end,3.6 if i%2 else 5,'m' if i%2 else 's')
        for d in [1,-1]:p.leaf((x+d*10,y-2),(x+d*29,y+17+up),7,'m','h',-d*5)
        p.plate(x,y,52,33,'m','h');p.stamp('w',[(-19,0),(-8,-2),(1,1),(14,-2),(19,0),(14,7),(6,9),(0,7),(-9,10),(-16,5)],x,y)
        p.gaze(x-10,y+2,.88);p.stitch(x+6,y+10,1.4);crown(p,x+2,y-13,'coral',.87);halo(p,x+3,y-7,30,10,-4);return
    armored(p,kind)

def ornament(p,kind):
    """Actor-specific silhouette layer; each chapter has a different dominant material."""
    c,f=p.c,p.f;x=53+p.dx;y=40+p.dy
    if kind in ('smith','colossus'):x+=4
    hx=x-3-2*f;hy=y-13-2*c
    if kind in ('watch','archivist','queen','duelist','warden'):
        # A face framed by asymmetrical locks/porcelain plates instead of a floating face oval.
        for j in [1,0]:
            px=hx+6+j*2;py=hy-2
            p.leaf((px,py),(px+5+j*3+3*f,py+13+j*4),3.4,'n' if kind in ('watch','warden') else 'm','h')
        p.stamp('m',[(-9,-4),(-6,-7),(0,-8),(6,-5),(4,-1),(2,-2),(1,1),(-1,-3),(-4,0),(-3,-4),(-7,-1)],hx,hy)
        p.L('h',(hx-7,hy-5),(hx-3,hy-7),(hx,hy-7))
    if kind=='watch':
        # Open cage: visible handle, little roofs and a light well separate from the hand.
        px=x-22+12*c-12*f+4*p.r;py=y+9-15*c+5*f+5*p.r
        lx=px-5;ly=py+12
        p.L('h',(px-2,py+1),(lx-5,ly-3),(lx,ly-7),(lx+5,ly-3))
        p.stamp('i',[(-8,-3),(0,-7),(7,-3),(6,0),(4,9),(0,12),(-5,9),(-6,0)],lx,ly)
        p.stamp('h',[(-6,-3),(0,-5),(6,-3),(3,-2),(-4,-1)],lx,ly)
        p.stamp('a',[(-4,0),(3,0),(3,6),(0,8),(-3,6)],lx,ly)
        p.stamp('g',[(-1,0),(1,0),(1,6),(-1,7)],lx,ly)
        p.L('m',(lx-4,ly+8),(lx,ly+10),(lx+4,ly+7))
        p.stamp('h',[(-2,0),(2,-2),(5,-2),(1,1),(0,4),(-3,5)],x+13,y+26)
    elif kind=='queen':
        # Long diaphanous undercap veil, two smaller mushroom tierlets and loose spores.
        for j in [-1,1]:
            sx=hx+j*10;sy=hy-5
            p.leaf((sx,sy),(sx+j*12,sy+19+4*c),3.5,'m','h',j*2)
            p.plate(x+j*15,y+12,12,6,'m','h');pattern(p,x+j*15,y+11,'spore',.60)
        for k in range(3):p.plate(x+20+k*4,y+1-(k%2)*5,3,3,'h','g')
    elif kind=='smith':
        # Smelter silhouette: apron, clear firebox and a broad, toothed hammer head.
        p.stamp('i',[(-8,-1),(6,-2),(9,17),(1,23),(-9,18)],x,y+12)
        p.stamp('m',[(-6,0),(4,-1),(6,15),(1,20),(-6,16)],x,y+12)
        p.stamp('d',[(-6,-3),(0,-5),(6,-3),(6,3),(2,6),(-5,5)],x,y+11)
        for j in [-1,0,1]:p.L('b' if not j else 'a',(x+j*3,y+10),(x+j*3,y+14-(j%2)))
        p.stamp('h',[(-8,-1),(-2,-3),(6,-2),(4,0),(-6,2)],hx,hy-3)
    elif kind=='jackal':
        # Broad striped funerary hood framing a long, flat muzzle.
        for d in [-1,1]:
            cx=hx+d*9
            p.stamp('s',[(-3,-4),(2,-5),(7,10),(9,19),(2,15),(-1,5)],cx,hy,d,1)
            for k in [3,8,13]:p.L('h',(cx+d*(k*.30),hy+k),(cx+d*(3+k*.27),hy+k+2))
        p.leaf((hx-4,hy+1),(hx-18,hy+5),4,'m','h');p.gaze(hx-6,hy-.3,.78)
    elif kind=='duelist':
        # Fanned rose bustle; not a second knight wearing the same cape.
        for j in [2,1,0]:
            p.leaf((x+10,y+14),(x+28+j*6+4*f,y+15+j*6),5.1,'a' if j!=1 else 'm','b',-2)
        for d in [-1,1]:p.leaf((hx+8,hy-4),(hx+8+d*6,hy-9),2.7,'a','b')
    elif kind=='rider':
        for j in [2,1,0]:p.leaf((x+13+j*2,y-4+j*3),(x+36-j*2+5*f,y-19+j*8+3*c),4,'m','h',-2)
        p.stitch(x+12,y-3,1.1)
    elif kind=='archivist':
        # Layered, legible folios with ribbons; the source's faces remain quiet/flat.
        for j in [2,1,0]:
            px=x+14+j*4;py=y+9+j*3
            p.stamp('i',[(-3,-8),(4,-10),(7,6),(1,12),(-3,8)],px,py)
            p.stamp('w',[(-2,-7),(3,-8),(5,6),(1,9),(-1,7)],px,py)
            p.L('m',(px,py-3),(px+2,py-4));p.L('m',(px,py),(px+2,py-1))
    elif kind=='colossus':
        # Offset shoulder crystal and separate floating masonry, not another robe.
        for j in [2,1,0]:
            p.leaf((x+9+j*3,y+j*3),(x+19+j*6,y-19+j*5),5,'m','g')
        p.plate(x-15,y+5,16,13,'s','h');p.leaf((x-13,y+4),(x-17,y-4),3,'h','g')
        p.stamp('w',[(-4,-4),(2,-8),(6,-4),(1,3),(-2,4)],x,y+9)
    elif kind=='blackknight':
        p.leaf((hx+3,hy-7),(hx+25+5*f,hy-14+4*c),4,'m','h',-4)
        halo(p,x+17,y+3,10,13,3);pattern(p,x+16,y+4,'orbit',1.1)
        p.leaf((x+3,y+4),(x-5,y+22),2.2,'h','g')
    elif kind=='weaver':
        for j in [0,1]:
            xx=x+12+j*4; yy=y+6+j*7
            p.L('a',(xx,yy),(xx+14,yy-9),(xx+25,yy-6),(xx+27+5*f,yy+3),(xx+18,yy+9))
        p.stitch(hx+10,hy-2,1.25)
    if kind in ('queen','weaver','archivist','watch'):
        # A single bright hem stitch echoes the value hierarchy of Ori's cuffs.
        p.L('h',(x-6,y+27),(x-8,y+33),(x-12,y+37))
def fall(p,k):
    # Floor key poses: progressively folded cloak, dropped key and porcelain mask.
    x,y=55,69;ratio=k/5
    if k<=2:
        armored(p,'warden');ornament(p,'warden')
        if k==2:p.leaf((x+2,y),(x+24,y+9),5,'s','h')
        return
    p.leaf((x-14,y-5),(x+36,y+5),11-k*.6,'s','m',1)
    for j in range(3):
        p.leaf((x+4,y-8+j*3),(x+24+j*6,y+4-j),3.8,'m','h')
    p.plate(x-8,y-5+(k-3),20,12-k*.6,'w','h');p.L('i',(x-14,y-6+k-3),(x-9,y-5+k-3))
    p.leaf((x-15,y),(x-26,y+4),2,'h','g');p.stitch(x+2,y-3,.75)

def classic(p,which):
    x,y=53+p.dx,55+p.dy;f,c=p.f,p.c
    if which=='warden':armored(p,'warden');return
    if which=='lanternbug':
        for d in [1,-1]:wing(p,x+d*2,y-3,d,'wick',17,3+6*c-7*f+sin(p.t)*4,d==1)
        p.spar((x-3,y+5),(x-6,y+13),(x-9-3*f,y+13),2.4,'s')
        p.spar((x+2,y+5),(x+5,y+12),(x+3,y+16),2.2,'s')
        p.plate(x,y+1,20,26,'m','h');p.plate(x,y+3,14,17,'a','b');p.leaf((x-2,y-2),(x-3,y+7),2,'w','g')
        p.plate(x-3,y-10,16,13,'m','h');p.gaze(x-7,y-11,.72)
        p.spar((x,y-15),(x+2,y-21),(x+7,y-20),1.65,'h');return
    if which=='mossling':
        for d in [1,-1]:
            p.spar((x+d*4,y+2),(x+d*9,y+11),(x+d*(11+3*f),y+15),3.3,'s')
        p.plate(x,y,30,24,'s','m');p.plate(x-3,y+2,21,13,'w','g');p.gaze(x-7,y+1,.78)
        for j in [-2,-1,0,1,2]:
            p.leaf((x+j*3,y-5),(x+j*8+3*f+sin(p.t+.41*j)*2.4-sin(.41*j)*2.4,y-16-5*(1-abs(j)/2)+3*c+(cos(p.t)-1)*(j+2)*.48),4,'m','h',-1)
        p.stitch(x+7,y+4,.78);return
    # Low stone guardian, paired forefeet and layered forehead slabs.
    for j in [1,-1]:
        k=(x+j*11,y+10);p.spar((x+j*7,y+1),k,(x+j*(13+3*f),y+19),5,'s')
    p.plate(x,y-1,35,29,'s','h')
    for j in range(3):p.leaf((x-9+j*8,y-5),(x-13+j*8+sin(p.t)*2,y-16-(j%2)*5+3*c+(cos(p.t)-1)*.9),5,'m','h')
    p.plate(x-3,y-3,24,16,'m','h');p.gaze(x-9,y-3,.85);pattern(p,x+5,y-4,'crystal',.73)
    for j in [1,-1]:
        e=(x+j*17-(8*f if j<0 else 0)+(cos(p.t)-1)*(1.4 if j<0 else -.6),y+9-5*c+sin(p.t)*(3 if j<0 else -2))
        p.spar((x+j*10,y-1),(x+j*16,y+4),e,5,'m');p.plate(*e,11,11,'s','h')
def rawdraw(z,role,phase,t=0,old=None):
    p=Pen(z,phase,t)
    if old:
        classic(p,old)
        if old=='warden':ornament(p,'warden')
    else:
        (animal,flyer,heavy,lord)[role](p,z)
        if role==3 and BOSS[z] not in ('crane','tide','smith','colossus'):ornament(p,BOSS[z])
    return p.o
def output(path,im,canvas,box,z,role,phase,old=None):
    W,H=canvas;l,u,r,b=box
    src=im.crop(im.box()); ww,hh=r-l,b-u
    # Retain each original frame rectangle and grounding; no automatic horizontal stretching.
    # The input and output sprite grids differ from Ori's 300px source but not its displayed grid.
    stride=1  # one game pixel, even on 116px bosses, just like Ori at 0.266667x
    scale=min((ww-2*stride)/src.w,(hh-2*stride)/src.h)
    mw=max(2,round(src.w*scale/stride));mh=max(2,round(src.h*scale/stride));small=src.size(mw,mh)
    rim=Raster(mw+2,mh+2)
    for y,row in enumerate(small.r):
        for x,c in enumerate(row):
            if c[3]:
                for a,d in ((-1,0),(1,0),(0,-1),(0,1)):rim.put(x+1+a,y+1+d,INK)
    rim.paste(small,1,1);sil=rim.size(min(ww,rim.w*stride),min(hh,rim.h*stride))
    out=Raster(W,H);out.paste(sil,l+(ww-sil.w)//2,b-sil.h);out.save(path)
def dims(p):return struct.unpack('>II',p.read_bytes()[16:24])
def entries():
    for z in range(12):
        for r in range(4):
            if r==3: names=['lords','pose0','pose1','pose2']
            else:names=['mob%d'%r,'m%dp0'%r,'m%dp1'%r]
            base=A/(names[0]+('_%02d.png'%z))
            for prefix,phase in zip(names,('idle','tell','strike','drop')):
                path=A/(prefix+('_%02d.png'%z));w,h=dims(path)
                yield path,z,r,phase,0,None,(w,h),(0,0,w,h)
            for phase in ('coil','follow','recover'):
                path=A/'foe_motion'/('z%02d_r%d_%s.png'%(z,r,phase));w,h=dims(base)
                yield path,z,r,phase,0,None,(w,h),(0,0,w,h)
    lay=json.loads(STUDY.read_text(encoding='utf-8'))
    from collections import Counter
    count=Counter(k.rsplit('_',1)[0] for k in lay)
    for k,box in lay.items():
        path=ROOT/k;who,act,i=path.stem.rsplit('_',2);i=int(i);n=count[k.rsplit('_',1)[0]];q=i/max(1,n-1)
        t=2*pi*i/n
        if act in ('idle','walk','run'):phase='idle' if act=='idle' else ['idle','follow','recover','coil'][int(i*4/n)]
        elif act=='hurt':phase=['drop','recover','coil','idle'][min(3,int(q*3))]
        elif act=='dead':phase='drop'
        else:phase=('coil','tell','strike','follow','recover')[min(4,int(q*4.65))]
        yield path,{'mossling':1,'lanternbug':0,'stonepaw':9,'warden':0}[who],{'mossling':0,'lanternbug':1,'stonepaw':2,'warden':3}[who],phase,t,who,dims(path),box
def main():
    args=set(sys.argv[1:]); n=0
    if args-{'--first'}:raise SystemExit('usage: draw_foe_ink.py [--first]')
    for path,z,r,phase,t,old,canvas,box in entries():
        if '--first' in args and (z or old):continue
        img=rawdraw(z,r,phase,t,old)
        if old and path.stem.startswith('warden_dead'):
            # The body folds from its standing centreline to a low, stable heap, not a squash of the collider.
            k=int(path.stem.rsplit('_',1)[1]); p=Pen(z,phase,t);fall(p,k);img=p.o
        output(path,img,canvas,box,z,r,phase,old);n+=1
    print('Rendered %d original keyed sprites.'%n)
if __name__=='__main__':main()
