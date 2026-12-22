"""Two non-interchangeable boss rigs: squat forge master and separated rotating prism masses."""
from math import sin
def forge(p):
    f,c,r=p.f,p.c,p.r;x=57+3*c-5*f; y=51+4*c+2*f+sin(p.t)
    # Iron-shoe soles, bent knees: this figure squats, does not wear a robe.
    for j in (1,-1):
        t=(x+j*(18+5*f),y+24)
        p.plate(x+j*12,y+12,17,16,'s','m')
        p.spar((x+j*11,y+10),(x+j*(19+2*c),y+15),t,6,'m')
        p.stamp('i',[(-8,-4),(2,-5),(8,-1),(8,3),(-11,4),(-12,1)],*t)
        p.stamp('s',[(-7,-2),(1,-3),(6,0),(5,1),(-9,2)],*t);p.L('h',(t[0]-7,t[1]-1),(t[0]-2,t[1]-2))
    # Smokestacks rise from a dark block rather than from the head.
    for j in [2,1,0]:
        bx=x+10+j*3;by=y-13-j*3
        p.stamp('i',[(-3,8),(-4,-2),(-6,-3),(-6,-6),(2,-8),(6,-7),(6,-3),(4,-2),(5,8)],bx,by)
        p.stamp('m',[(-2,7),(-3,-2),(2,-4),(3,6)],bx,by);p.L('b',(bx-4,by-5),(bx+2,by-7))
    p.plate(x+3,y-1,45,33,'s','h');p.plate(x+10,y-9,29,23,'m','h')
    # Hanging apron occupies only the centre of the body; expose both outer thighs.
    p.stamp('i',[(-12,-4),(10,-5),(10,10),(6,15),(-5,19),(-12,15)],x,y)
    p.stamp('m',[(-10,-2),(7,-4),(7,9),(3,13),(-5,16),(-10,14)],x,y)
    p.L('h',(x-8,y+12),(x-5,y+14),(x+3,y+11))
    # Furnace hatch: riveted ivory door with clearly cut firebox slots.
    p.stamp('d',[(-9,-8),(-5,-12),(2,-13),(7,-9),(8,-3),(5,1),(-7,3),(-10,-1)],x+1,y+1)
    p.L('h',(x-8,y-6),(x-4,y-10),(x+3,y-11),(x+6,y-8))
    for j in [-1,0,1]:p.leaf((x+j*3,y-2),(x+j*3+1,y-7-(j==0)*2),1.15,'a','b')
    p.stitch(x+8,y+3,.77)
    # Exposed charcoal face with a lit left eye under an asymmetric metal visor.
    hx=x-8-2*f;hy=y-19+2*c
    p.plate(hx,hy,24,20,'s','m')
    p.stamp('w',[(-9,-4),(-3,-5),(4,-4),(7,-1),(6,4),(2,6),(-4,5),(-8,2)],hx,hy)
    p.stamp('i',[(-9,-4),(-6,-7),(2,-7),(8,-4),(10,-1),(3,-2),(-5,0),(-10,0)],hx,hy)
    p.L('h',(hx-8,hy-5),(hx-4,hy-7),(hx+2,hy-7));p.gaze(hx-4,hy+1,.65)
    p.stamp('s',[(-5,5),(-1,3),(3,4),(7,2),(6,7),(2,9),(-2,7)],hx,hy)
    # Forearm draws the distinct working hammer back over the head, then thrusts it low.
    elbow=(x-18+6*c,y-1-6*c);hand=(x-28+15*c-8*f,y-7-12*c+13*f+4*r)
    p.spar((x-13,y-9),elbow,hand,5.8,'m');px,py=hand
    tip=(px-10+11*c-6*f,py-11-7*c+3*f)
    p.leaf((px+3,py+6),tip,2.7,'s','h');tx,ty=tip
    p.stamp('i',[(-13,-6),(-7,-9),(0,-6),(8,-7),(13,-3),(12,4),(6,6),(-1,4),(-9,7),(-14,3)],tx,ty)
    p.stamp('m',[(-11,-5),(-7,-7),(-1,-4),(7,-5),(10,-2),(8,2),(2,2),(-2,1),(-9,4),(-11,2)],tx,ty)
    p.L('g',(tx-10,ty-4),(tx-6,ty-6),(tx-1,ty-4));p.L('a',(tx+2,ty-3),(tx+5,ty+1))
    p.plate(px,py,9,8,'s','h')
    # Far upper arm and broad leather bellows/door.
    p.plate(x+21,y-9,22,16,'m','h');p.spar((x+20,y-4),(x+25,y+2),(x+22-4*f,y+8),5.5,'s')
    for j in [0,1,2]:p.L('s',(x+13+j*3,y-11+j),(x+17+j*3,y-7+j))
def prism(p):
    f,c,r=p.f,p.c,p.r;x=55+4*c-5*f;y=50+4*c+2*r;wave=sin(p.t)
    def gem(cx,cy,w,h,lean=0,mat='m'):
        # Three faceted planes + a broken specular, no horizontal armour bands.
        def pts(a):return [(cx+u*w+v*lean,cy+v*h) for u,v in a]
        p.P('i',*pts([(-.54,-.05),(-.34,-.36),(.04,-.55),(.44,-.31),(.56,.11),(.24,.40),(-.11,.55),(-.45,.29)]))
        p.P('s',*pts([(-.48,-.04),(-.30,-.33),(.04,-.49),(.38,-.29),(.49,.1),(.20,.35),(-.10,.49),(-.39,.27)]))
        p.P(mat,*pts([(-.46,-.05),(-.28,-.32),(.04,-.47),(.17,-.20),(.11,.03),(-.16,.20),(-.39,.25)]))
        p.P('h',*pts([(-.43,-.05),(-.27,-.30),(.03,-.45),(-.07,-.23),(-.24,-.14)]))
        p.P('k',*pts([(.19,-.21),(.37,-.26),(.46,.09),(.19,.29),(.10,.08)]))
        p.L('g',*pts([(-.32,-.22),(-.22,-.30),(-.10,-.35)]))
    # Fused crystal feet and floating knees separated by a one/two-pixel dark air gap.
    for j in [1,-1]:
        tx=x+j*(15+5*f);ty=y+25
        gem(tx+2,ty,19,19,-j*4);gem(tx+j*2,ty+9,21,10,-j*5)
    gem(x+1,y+7,32,19,4);gem(x,y-6,40,28,-3)
    # Core with a luminous vertical lattice reflected in each neighbouring plane.
    gem(x-4,y-8,14,20,-2,'h');p.leaf((x-6,y-3),(x-3,y-15),2.2,'w','g')
    # Two asymmetric groups, not a knight with a different hat.
    for j in [2,1,0]:
        gem(x+17+j*6,y-17-j*4,12+j*2,23-j*2,6+j,'m' if j<2 else 'h')
    gem(x-20+6*c-8*f,y-12-5*c+8*f,18,18,-5)
    for d in [1,-1]:
        hand=(x+d*(29+4*f)-(10*f if d<0 else 0)+(8*c if d<0 else 0),y+4+(7*f-11*c if d<0 else -5*c))
        gem(*hand,23 if d<0 else 18,22,-d*3)
        for j in [1,0,-1]:
            gem(hand[0]+j*4-3*f,hand[1]+7+(j%2)*2,6,9,-1)
    # Suspended mask below the top shard: no clothing and no common person-shaped spine.
    hx=x-6-2*f;hy=y-28+3*c
    gem(hx,hy,23,21,-3)
    p.stamp('d',[(-8,-1),(-4,-2),(2,-2),(5,0),(1,3),(-4,4),(-8,2)],hx,hy)
    p.L('g',(hx-6,hy+1),(hx-3,hy),(hx+1,hy))
    for j in [-1,0,1]:gem(hx+1+j*7,hy-10-(1-abs(j))*4,5,9,-j*2,'h')
