"""Author Iori's chapter-spanning, tileable spatial architecture (Blender 4.5 LTS).

blender -b --factory-startup -t 2 --python-exit-code 2 -P tools/hd2d/build_stage.py
Run with -- --proof DIRECTORY (not inside Godot's art tree) for three stage blockout renders.
"""
import argparse
import json
import math
import random
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector

ROOT=Path(__file__).resolve().parents[2]
ZONES=json.loads((ROOT/"levels/thread.json").read_text(encoding="utf-8"))
OUT=ROOT/"art/hd2d/stage"
RECESS,STRUCTURE,EDGE,LIGHT=range(4)
TAU=math.tau


def rgb(s):
    return tuple(int(s[i:i+2],16)/255 for i in (0,2,4))


def mix(a,b,t):
    return tuple(x*(1-t)+y*t for x,y in zip(a,b))


def linear(x):
    return x/12.92 if x<=.04045 else ((x+.055)/1.055)**2.40


def shades(z):
    light,mid,dark=map(rgb,ZONES[z]["palette"])
    return (mix(dark,mid,.44),mix(dark,mid,.87),mix(mid,light,.32),mix(mid,light,.90))


def materials(z):
    mats=[]
    for i,c in enumerate(shades(z)):
        m=bpy.data.materials.new(["01_Cavity","02_FrontFace","03_SplitEdge","04_SeamLight"][i])
        m.use_nodes=True
        p=m.node_tree.nodes.get("Principled BSDF")
        c=(*[linear(x) for x in c],1)
        p.inputs["Base Color"].default_value=c
        m.diffuse_color=c
        p.inputs["Roughness"].default_value=.81 if i!=3 else .62
        if i==3:
            p.inputs["Emission Color"].default_value=c
            p.inputs["Emission Strength"].default_value=.25
        mats.append(m)
    return mats


class Stage:
    def __init__(self):
        self.v=[];self.f=[];self.m=[]

    def part(self,vs,fs,m):
        n=len(self.v);self.v.extend(vs)
        self.f.extend(tuple(n+j for j in f) for f in fs)
        self.m.extend(m if isinstance(m,list) else [m]*len(fs))

    def face(self,outline,back,front,m,edge=None):
        """Round-trip coordinates: module X horizontal, Godot +Y up and +Z forward."""
        n=len(outline)
        self.part([(x,-d,z) for d in (back,front) for x,z in outline],
                  [tuple(range(n)),tuple(range(n,2*n))]+
                  [(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)],
                  [m,m]+[m if edge is None else edge]*n)

    def box(self,l,r,b,t,back,front,m,c=0):
        c=min(c,(r-l)*.23,(t-b)*.23)
        ps=[(l,b),(r,b),(r,t),(l,t)]
        if c>0:
            ps=[(l+c,b),(r-c,b),(r,b+c),(r,t-c),(r-c,t),(l+c,t),(l,t-c),(l,b+c)]
        self.face(ps,back,front,m)

    def rod(self,a,b,r1,r2,m,n=6):
        a,b=Vector(a),Vector(b)
        delta=(b-a).normalized()
        u=delta.cross(Vector((0,0,1)) if abs(delta.z)<.9 else Vector((0,1,0))).normalized()
        v=delta.cross(u).normalized()
        vs=[tuple(p+r*(u*math.cos(i*TAU/n)+v*math.sin(i*TAU/n)))
            for p,r in ((a,r1),(b,r2)) for i in range(n)]
        self.part(vs,[tuple(range(n)),tuple(range(n,2*n))]+
                  [(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)],m)

    def band(self,c,z,rx,rz,d,front,back,m,n=10,start=0.,stop=math.pi):
        """Extrude genuine voussoir arch faces; the open window traverses mesh depth."""
        for j in range(n):
            a=start+(stop-start)*(j+.012)/n; b=start+(stop-start)*(j+.988)/n
            ps=[(c+r*math.cos(v),z+q*math.sin(v))
                for r,q,v in [(rx,rz,a),(rx,rz,b),(rx-d,rz-d,b),(rx-d,rz-d,a)]]
            self.face(ps,back,front,m if j%3 else min(EDGE,m+1),STRUCTURE)

    def make(self,label,mats):
        geo=bpy.data.meshes.new(label)
        geo.from_pydata(self.v,[],self.f)
        for m in mats:geo.materials.append(m)
        for p,m in zip(geo.polygons,self.m):p.material_index=m
        bm=bmesh.new();bm.from_mesh(geo);bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces));bm.to_mesh(geo);bm.free()
        geo.validate();geo.update()
        o=bpy.data.objects.new(label,geo);bpy.context.collection.objects.link(o)
        return o


def stage(z):
    g=Stage(); b=g.box;f=g.face;t=g.rod;a=g.band
    rng=random.Random(1700+z)
    # Joint datum shared with each adjacent bay. Backward surfaces recess into the
    # previous visual plane; no gameplay plane, open a view between each profiled bay.
    g.box(-.5,.5,0,.033,0,.14,RECESS)
    g.box(-.5,.5,.036,.058,.024,.165,STRUCTURE)
    g.box(-.5,.5,.956,1,0,.09,RECESS)
    if z==0:
        # Moon court: oxidized porcelain lintels recede through a second rib.
        a(0,.47,.44,.44,.078,.191,.02,STRUCTURE,13)
        a(.028,.438,.37,.408,.029,.057,.008,RECESS,12)
        for s in (-1,1):
            # Heavy bonded masonry continued at both seams rather than two pedestals.
            l,r=sorted((s*.378,s*.50))
            b(l,r,.058,.493,.018,.187,STRUCTURE)
            for k,h in enumerate((.10,.21,.32,.43,.489)):
                b(l,r,h,h+.017,.03,.194,EDGE if k in (0,4) else RECESS,.004)
            f([(s*.50,.87),(s*.26,.929),(s*.18,.956),(s*.50,.956)],.022,.142,STRUCTURE,RECESS)
            b(min(s*.292,s*.259),max(s*.292,s*.259),.85,.878,.07,.149,EDGE,.004)
        b(-.104,-.03,.892,.962,.036,.177,STRUCTURE,.018)
        b(.09,.14,.893,.961,.036,.177,STRUCTURE,.010)
    elif z==1:
        # Root vault: interlocking angular roots both through and behind the canopy.
        for s in (-1,1):
            f([(s*.50,.31),(s*.44,.50),(s*.42,.72),(s*.30,.88),(s*.12,.956),
               (s*.24,.99),(s*.46,.93),(s*.5,.84)],.014,.191,STRUCTURE,RECESS)
            for j in range(4):
                xx=.47-j*.068; yy=.26+j*.125
                t((s*xx,-.103,yy),(s*(xx-.065),-.143,yy-.15),.033,.011,EDGE)
            for j in range(6):
                x=s*(.084+.062*j);y=.91-.08*j
                t((x,-.10,y+.035),(x-.011,-.16,y-.10),.014,.003,STRUCTURE)
                b(x-.016,x-.006,y-.103,y-.087,.156,.164,LIGHT,.004)
        a(-.06,.60,.38,.365,.052,.049,.012,RECESS,9)
    elif z==2:
        # Copper works, broad rear shell on two depths. Header pipes actually cross tile edges.
        f([(-.5,.06),(-.5,.36),(-.27,.39),(-.20,.24),(.23,.24),(.29,.38),(.5,.36),(.5,.06)],.03,.143,STRUCTURE,RECESS)
        f([(-.5,.957),(.5,.957),(.5,.72),(.32,.68),(.22,.75),(-.10,.78),(-.30,.71),(-.5,.75)],.038,.163,STRUCTURE,RECESS)
        for h,r,d in ((.918,.034,.147),(.82,.026,.154),(.124,.032,.15)):
            t((-.5,-d,h),(.5,-d,h),r,r,STRUCTURE,8)
            for x in (-.39,.18,.32):t((x-.012,-d,h),(x+.012,-d,h),r+.009,r+.009,EDGE,8)
        for x in (-.44,-.35,.33,.46):
            f([(x-.023,.205),(x+.018,.205),(x+.035,.76),(x-.01,.79)],.005,.131,RECESS,STRUCTURE)
        for x in (-.41,-.35,-.29,.31,.37,.43):
            b(x-.009,x+.008,.187,.227,.138,.148,LIGHT,.005)
        # Open slot gives the real midground steel portal a different rhythm.
        for x in (-.23,.25):
            b(x-.032,x+.032,.23,.728,.012,.067,RECESS,.012)
            t((x,-.039,.327),(x,-.05,.678),.044,.032,STRUCTURE)
    elif z==3:
        # Snow terraces: sloping roof, layered eaves, hanging icicles belonging to the ceiling.
        ps=[(-.5,.797),(-.32,.83),(-.19,.898),(-.04,.968),(.21,.898),(.34,.806),(.5,.797),(.5,.754),(.28,.75),(.09,.831),(-.1,.86),(-.32,.774),(-.5,.762)]
        f(ps,.008,.19,STRUCTURE,RECESS)
        for h in (.80,.845):
            a(-.04,h,.42,.13,.034,.048,.013,RECESS,8)
        for j in range(9):
            x=-.44+j*.108;h=.81+.09*max(0,1-abs(x)*3); drop=.041+rng.random()*.105
            f([(x-.02,h),(x+.025,h),(x-.009,h-drop)],.105,.174,EDGE)
        for x in (-.39,.38):
            b(x-.048,x+.048,.056,.765,.026,.116,STRUCTURE,.012)
            b(x-.058,x+.058,.13,.157,.094,.151,EDGE,.006)
    elif z==4:
        # Tidal gallery: receding bulkheads and open drain bars.
        for s in (-1,1):
            f([(s*.5,.05),(s*.5,.96),(s*.29,.96),(s*.39,.55),(s*.34,.05)],.025,.183,STRUCTURE,RECESS)
            f([(s*.34,.063),(s*.41,.063),(s*.45,.79),(s*.41,.79)],.17,.194,EDGE)
        for y in (.187,.199,.271,.283):
            b(-.5,.5,y,y+.007,.021,.101,EDGE)
        for x in (-.29,-.17,.01,.16,.306):
            t((x,-.063,.062),(x+.041,-.065,.318),.015,.015,RECESS)
        a(0,.59,.38,.36,.071,.103,.013,STRUCTURE,7)
        b(-.34,.34,.037,.111,.032,.15,STRUCTURE,.006)
    elif z==5:
        # Sun-carved sandstone chamber. Broken diagonal planes across the upper seam.
        f([(-.5,.50),(-.5,.976),(-.1,.976),(-.32,.59),(-.36,.24),(-.5,.08)],.03,.16,STRUCTURE,RECESS)
        f([(.5,.057),(.5,.934),(.29,.91),(.34,.56),(.25,.27)],.01,.181,STRUCTURE,RECESS)
        a(.03,.48,.45,.42,.065,.121,.014,EDGE,11,.20,2.95)
        a(.03,.48,.31,.29,.018,.05,.008,RECESS,12)
        for y in (.157,.193,.824,.889):
            for s in (-1,1):
                x0,x1=sorted((s*.49,s*(.35+.05*math.sin(y*20))))
                b(x0,x1,y,y+.008,.151,.192,RECESS)
    elif z==6:
        # Garden pergola reclaimed by branching roots crossing from ceiling to floor.
        for x in (-.46,.44):
            b(x-.035,x+.036,.061,.946,.018,.134,STRUCTURE,.008)
            b(x-.04,x+.045,.12,.15,.041,.165,EDGE,.006)
        for h,d in ((.86,.141),(.94,.155)):
            b(-.50,.50,h,h+.025,.028,d,STRUCTURE)
        for ps in [
            [(-.44,.16),(-.36,.3),(-.32,.54),(-.18,.694),(.02,.86),(.28,.94)],
            [(.45,.056),(.39,.19),(.445,.42),(.348,.55),(.30,.73),(.44,.945)],
            [(-.452,.855),(-.27,.775),(-.07,.83),(.12,.77),(.32,.844),(.451,.855)]]:
            for j,(p,q) in enumerate(zip(ps,ps[1:])):
                r=.043-(j%3)*.008;t((p[0],-.16,p[1]),(q[0],-.139,q[1]),r,r*.81,STRUCTURE,5)
                f([(q[0]-.048,q[1]-.015),(q[0],q[1]-.055),(q[0]+.045,q[1]+.02),
                   (q[0]+.01,q[1]+.037)],.09,.188,EDGE,STRUCTURE)
    elif z==7:
        # Storm port: densely braced dock facade, diagonal tension members overlap depths.
        for x in (-.45,-.15,.15,.45):
            b(x-.032,x+.032,.057,.958,.027,.172,STRUCTURE,.01)
            b(x-.042,x+.042,.16,.192,.027,.182,EDGE,.004)
        for x in (-.45,-.15,.15):
            t((x,-.096,.18),(x+.29,-.103,.80),.017,.017,STRUCTURE,4)
            t((x,-.046,.78),(x+.29,-.062,.32),.011,.011,RECESS,4)
        b(-.5,.5,.797,.839,.025,.182,STRUCTURE)
        b(-.5,.5,.879,.908,.051,.161,EDGE)
        for x in (-.25,.10,.35):
            b(x,x+.043,.777,.788,.1,.143,LIGHT,.002)
    elif z==8:
        # Era of the unbound library: stacked paper bays whose beams cross tile edges.
        b(-.5,.5,.31,.342,.009,.158,STRUCTURE)
        b(-.5,.5,.65,.687,.009,.165,STRUCTURE)
        for x,h in ((-.47,.945),(.47,.956),(-.17,.90),(.225,.92)):
            b(x-.025,x+.025,.059,h,.011,.178,STRUCTURE,.006)
        for i in range(23):
            x=rng.uniform(-.44,.42);z0=(.068,.345,.689)[i%3]
            hi=rng.uniform(.085,.22);w=rng.uniform(.012,.032);d=rng.uniform(.049,.127)
            b(x,min(x+w,.48),z0,z0+hi,.02,d,STRUCTURE if i%4 else EDGE,.002)
            if i%3==0:b(x,min(x+w,.48),z0+hi*.23,z0+hi*.23+.005,d-.006,d+.003,EDGE)
        for x,y in [(-.27,.615),(.14,.296),(.33,.928)]:
            b(x-.028,x+.05,y,y+.01,.116,.173,LIGHT,.003)
    elif z==9:
        # Crystal rift: entire wall plane fractures, with a diagonal clear view through stone.
        f([(-.5,.06),(-.5,.96),(-.05,.96),(-.13,.79),(-.06,.55),(-.32,.26),(-.31,.06)],.018,.15,STRUCTURE,RECESS)
        f([(.5,.056),(.5,.96),(.25,.96),(.28,.75),(.14,.50),(.155,.38),(.06,.236),(.11,.056)],.019,.177,STRUCTURE,RECESS)
        for ps in [[(-.5,.79),(-.13,.79),(-.06,.55),(-.34,.63)],
                   [(.5,.78),(.28,.75),(.14,.50),(.31,.58)],
                   [(.5,.339),(.155,.38),(.06,.236),(.29,.207)]]:
            f(ps,.14,.210,EDGE,STRUCTURE)
        for x,y0,y1 in ((-.28,.265,.53),(.102,.145,.373),(.22,.50,.73)):
            f([(x-.012,y0),(x+.003,y0+.022),(x-.018,y1-.067),(x+.021,y1)],.006,.069,LIGHT)
        b(-.5,.5,.068,.088,.009,.04,RECESS)
    elif z==10:
        # Observatory colonnade: three dimensional braces support rings across voids.
        a(0,.49,.455,.426,.061,.169,.029,STRUCTURE,12)
        a(0,.483,.397,.364,.016,.064,.018,EDGE,15,0,TAU)
        for x in (-.43,.43):
            b(x-.066,x+.066,.06,.51,.034,.173,STRUCTURE,.017)
            for h in (.12,.394,.47):b(x-.069,x+.069,h,h+.012,.04,.182,EDGE)
        t((-.47,-.043,.16),(.47,-.09,.83),.022,.016,RECESS)
        for j in range(7):
            r=math.radians(25+21*j); x=.389*math.cos(r);h=.49+.354*math.sin(r)
            b(x-.007,x+.007,h-.008,h+.008,.062,.07,LIGHT,.002)
    elif z==11:
        # Loom chamber: genuine linewise warp, cloth baffles as broad shaped panels.
        for x in (-.45,.45):
            b(x-.041,x+.041,.058,.967,.038,.172,STRUCTURE,.012)
        for z0 in (.18,.88):
            t((-.50,-.158,z0),(.5,-.158,z0),.037,.037,EDGE,10)
            for x in (-.36,.36):t((x-.038,-.158,z0),(x+.038,-.158,z0),.044,.044,STRUCTURE)
        for j in range(13):
            x=-.40+j*.067;t((x,-.14,.18),(x,-.14,.88),.0034,.0034,EDGE,4)
            if j<11:
                yy=.22+j*.04
                f([(x-.029,yy),(x+.041,yy+.023),(x+.041,.181),(x-.029,.181)],.037,.089,STRUCTURE if j%5 else EDGE)
        f([(-.48,.884),(-.24,.85),(-.08,.94),(.17,.92),(.39,.97),(.5,.97),(.5,1),(-.5,1)],.008,.08,RECESS)
    return g


def aim(obj,dest):
    obj.rotation_euler=(Vector(dest)-obj.location).to_track_quat("-Z","Y").to_euler()


def character():
    # Existing in-game idle frame as an unmodified alpha-cutout scale reference.
    img=bpy.data.images.load(str(ROOT/"art/characters/ori/frames/ori_idle_0.png"))
    w,h=img.size
    alpha=list(img.pixels)[3::4]
    active=[i for i,a in enumerate(alpha) if a>.4]
    left,right=min(i%w for i in active),1+max(i%w for i in active)
    bottom,top=min(i//w for i in active),1+max(i//w for i in active)
    scale=.29/(top-bottom)
    l,r=-.32-(right-left)*scale/2,-.32+(right-left)*scale/2
    mesh=bpy.data.meshes.new("Original sprite proof")
    mesh.from_pydata([(l,-.28,.02),(r,-.28,.02),(r,-.28,.31),(l,-.28,.31)],[],[(0,1,2,3)])
    uv=mesh.uv_layers.new().data
    for i,p in enumerate([(left/w,bottom/h),(right/w,bottom/h),(right/w,top/h),(left/w,top/h)]):uv[i].uv=p
    ob=bpy.data.objects.new("Original authoring reference sprite",mesh)
    bpy.context.collection.objects.link(ob)
    m=bpy.data.materials.new("Existing Iori pixels");m.use_nodes=True;mesh.materials.append(m)
    nt=m.node_tree;nt.nodes.clear()
    p=nt.nodes.new("ShaderNodeTexImage");p.image=img;p.interpolation="Closest"
    e=nt.nodes.new("ShaderNodeEmission");e.inputs["Strength"].default_value=.52
    t=nt.nodes.new("ShaderNodeBsdfTransparent");mix=nt.nodes.new("ShaderNodeMixShader");o=nt.nodes.new("ShaderNodeOutputMaterial")
    nt.links.new(p.outputs["Color"],e.inputs[0]);nt.links.new(p.outputs["Alpha"],mix.inputs[0])
    nt.links.new(t.outputs[0],mix.inputs[1]);nt.links.new(e.outputs[0],mix.inputs[2])
    nt.links.new(mix.outputs[0],o.inputs["Surface"])


def proof(z,assets,wdir):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    # Two belts with different pitches, cut open in places. Each instance is the actual GLB.
    assert "FINISHED" in bpy.ops.import_scene.gltf(filepath=str(assets/("zone_%02d.glb"%(z+1))))
    root=next(o for o in bpy.context.scene.objects if o.type=="MESH")
    for depth,z0,spacing,stretch in [(1.43,-.30,1.46,(1.46,1.31,1.54)),
                                     (.64,-.24,1.59,(1.59,1.28,1.55))]:
        for i in range(6):
            if depth<1 and i==2: continue
            x=(i-2.5)*spacing+(.29 if depth>1 else 0.)
            o=root.copy();bpy.context.collection.objects.link(o)
            o.location=(x,depth,z0 + (.047*math.sin(1.8*i) if z==9 else 0))
            o.scale=stretch
            if z==9 and i%2==0:o.rotation_euler.z=math.pi;o.location.y-=.18
    bpy.data.objects.remove(root,do_unlink=True)
    mats=materials(z)
    terrain=random.Random(476+z)
    far=Stage()
    for j in range(18):
        x=-6.7+j*.76; high=.28+terrain.random()*.91
        if z==0:
            # Bridged rooftops in the void seen through the tall porcelain openings.
            far.face([(x-.39,-.8),(x+.36,-.8),(x+.32,high),
                      (x+.11,high+.10),(x-.28,high+.16),(x-.34,high*.85)],-3.65,-2.41,RECESS,STRUCTURE)
            if j%3==0:far.box(x-.12,x-.06,high-.24,high-.15,-2.45,-2.403,LIGHT,.004)
        elif z==2:
            far.box(x-.24,x+.35,-.81,high,-3.43,-2.63,RECESS,.029)
            far.box(x-.275,x+.38,high-.06,high,-3.44,-2.62,STRUCTURE,.029)
            if j%3==0:far.box(x-.14,x+.15,high*.55,high*.55+.022,-2.67,-2.62,LIGHT,.004)
        else:
            far.face([(x-.31,-.79),(x+.59,-.72),(x+.21,high*.53),(x+.36,high),
                      (x-.01,high+.38),(x-.27,high*.54)],-3.47,-2.48,RECESS,STRUCTURE)
            if j%3==0:far.face([(x+.04,high-.21),(x+.14,high-.20),(x+.20,high)],-2.51,-2.45,EDGE)
    far.make("Separation through far openings",mats)
    g=Stage()
    # Play deck top at Y=0 in Godot; broad shadows and a stair-stepped supporting wall under it.
    g.box(-4.6,4.6,-.23,-.022,-.28,.61,RECESS)
    g.box(-4.54,4.54,-.043,.01,-.302,.682,STRUCTURE)
    g.box(-4.57,4.57,-.060,-.036,.670,.74,EDGE)
    g.box(-4.55,4.55,-.118,-.066,.64,.719,STRUCTURE)
    for j in range(29):
        x=-4.45+j*.316
        g.box(x,x+.287,-.034,-.007,-.22,.647,STRUCTURE if j%4 else RECESS)
        g.box(x+.016,x+.260,-.062,-.048,.661,.730,EDGE)
        # Recess markings (sub-millimetric compared with collision top); deliberately not stairs.
        for col in range(2):
            slab=x+.008+terrain.random()*.08
            size=.118+terrain.random()*.12
            dep=(-.19 if col else .10)+terrain.random()*.032
            if j%4!=2:
                g.box(slab,slab+size,.0103,.011,dep,dep+.008,RECESS,.0019)
                g.box(slab+size,slab+size+.009,.0103,.011,dep-.062,dep,RECESS,.0019)
        if z==2 and j%5==0:
            for ii in range(6):
                ss=x+.014+ii*.032
                g.box(ss,ss+.022,.0103,.011,.38,.387,EDGE,.002)
        if z==9 and j%4==0:
            g.face([(x+.12,-.037),(x+.24,-.067),(x+.194,-.11),(x+.082,-.09)],.719,.725,RECESS)
    for j in range(13):
        x=-4.41+j*.71
        g.face([(x,-.59),(x+.28,-.58),(x+.28,-.142),(x+.04,-.128)],.13,.531,RECESS)
    # Span above the play plane: real projecting jambs and roof planes, with a sightline left open.
    if z==0:
        for x in [-3.1,-1.97,2.05,3.58]:
            g.box(x-.126,x+.126,.018,1.52,-.52,-.255,STRUCTURE,.022)
            for h in (.035,.15,1.16,1.40):g.box(x-.168,x+.168,h,h+.043,-.55,-.201,EDGE,.01)
        g.band(-.48,1.05,1.48,.57,.172,.11,-.425,STRUCTURE,13)
        g.face([(-4.9,1.38),(-3.33,1.44),(-2.4,1.69),(-2.15,1.83),(-4.9,1.83)],-.25,.36,RECESS)
        g.face([(2.06,1.69),(3.05,1.38),(4.90,1.43),(4.90,1.83),(2.04,1.83)],-.32,.39,STRUCTURE)
    elif z==2:
        for x in [-2.45,1.92,3.56]:
            g.face([(x-.24,.01),(x+.19,.01),(x+.14,1.52),(x-.17,1.71)],-.45,-.12,RECESS,STRUCTURE)
            for h,r in [(.11,.11),(1.42,.10)]:
                g.box(x-.26,x+.22,h,h+.065,-.50,-.09,EDGE,.019)
        for y,r in [(1.62,.103),(1.35,.067),(.91,.052)]:
            g.rod((-4.61,.19,y),(4.61,.19,y),r,r,STRUCTURE,10)
            for x in (-3.12,-2.46,2.13,3.34):
                g.rod((x-.041,.19,y),(x+.041,.19,y),r+.030,r+.030,EDGE,10)
        g.box(-2.59,-.74,1.37,1.49,-.062,.17,EDGE)
        g.box(.49,2.26,1.321,1.4,-.10,.17,RECESS)
    else:
        g.face([(-4.9,.01),(-3.11,.01),(-2.73,.49),(-2.97,.92),(-2.17,1.52),(-2.20,1.8),(-4.9,1.80)],-.298,-.062,STRUCTURE,EDGE)
        g.face([(1.9,1.80),(1.51,1.43),(2.06,1.23),(2.38,.83),(3.21,.625),(3.71,.028),
                (4.9,.03),(4.9,1.8)],-.372,-.052,STRUCTURE,RECESS)
        g.face([(1.32,1.60),(2.28,1.14),(2.77,.62),(3.16,.48),(2.94,.84),(2.43,1.46),(1.97,1.8)],
               .035,.087,EDGE,STRUCTURE)
        for y in (.83,1.21,1.53):
            g.face([(-3.8,y-.05),(-3.25,y-.17),(-3.09,y+.08),(-3.53,y+.22)],.018,.151,EDGE)
    # Cropped foreground uses non-traversable jambs on either end, never in the main player strip.
    for s in (-1,1):
        g.face([(s*4.3,-.30),(s*(2.66 if z==9 else 3.11),-.30),(s*3.13,.18),(s*3.07,.78),
                (s*3.37,1.64),(s*4.35,2.06)],.35,.81,RECESS,STRUCTURE)
    g.make("Playable cutaway proof shell",mats)
    character()
    scene=bpy.context.scene
    scene.render.engine="CYCLES";scene.cycles.device="CPU";scene.cycles.samples=16
    scene.cycles.max_bounces=3
    scene.render.threads_mode="FIXED";scene.render.threads=2
    scene.render.resolution_x=920;scene.render.resolution_y=482;scene.render.resolution_percentage=100
    scene.view_settings.view_transform="AgX"
    scene.world=bpy.data.worlds.new("Deep coloured haze");scene.world.use_nodes=True
    n=scene.world.node_tree.nodes.get("Background")
    n.inputs["Color"].default_value=(*shades(z)[0],1);n.inputs["Strength"].default_value=.105
    cam=bpy.data.cameras.new("Side-on perspective proof");c=bpy.data.objects.new(cam.name,cam)
    scene.collection.objects.link(c);scene.camera=c
    c.location=(.96,-4.16,1.35);aim(c,(0,.31,.57));cam.lens=29;cam.dof.use_dof=False
    def lamp(name,p,focus,size,energy,color):
        d=bpy.data.lights.new(name,"AREA");d.size=size;d.energy=energy;d.color=color
        o=bpy.data.objects.new(d.name,d);scene.collection.objects.link(o);o.location=p;aim(o,focus)
    lamp("Source through break in canopy",(-1.8,.20,2.13),(.27,.18,.1),.58,178,shades(z)[3])
    lamp("Bounce from floor",(.65,-1.43,1.27),(-.35,.28,.5),2.0,50,(.81,.89,1.0))
    lamp("Deep haze source",(.18,2.03,1.18),(-.32,.52,.74),.82,54,shades(z)[3])
    scene.render.filepath=str(wdir/("chamber_%02d.png"%(z+1)))
    bpy.ops.render.render(write_still=True)


def run():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--proof",type=Path)
    parser.add_argument("--proof-only",action="store_true")
    parser.add_argument("--zones",default=",".join(str(i+1) for i in range(len(ZONES))))
    opt=parser.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
    if not opt.proof_only:
        OUT.mkdir(parents=True,exist_ok=True)
        for z in [int(k)-1 for k in opt.zones.split(',')]:
            if not 0<=z<len(ZONES):raise ValueError('Zone must be 1…12')
            bpy.ops.wm.read_factory_settings(use_empty=True)
            ob=stage(z).make("Iori_DistantBay_%02d"%(z+1),materials(z))
            ob.select_set(True);bpy.context.view_layer.objects.active=ob
            dest=OUT/("zone_%02d.glb"%(z+1))
            result=bpy.ops.export_scene.gltf(filepath=str(dest),export_format="GLB",
                use_selection=True,export_yup=True,export_animations=False,export_normals=True,
                export_cameras=False,export_lights=False)
            assert "FINISHED" in result
            ob.data.calc_loop_triangles()
            print("STAGE %02d TRIANGLES %d SIZE %d"%(z+1,len(ob.data.loop_triangles),dest.stat().st_size),flush=True)
    if opt.proof:
        opt.proof.mkdir(parents=True,exist_ok=True)
        for z in (0,2,9):proof(z,OUT,opt.proof)


if __name__=="__main__":
    run()
