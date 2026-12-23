"""Rebuild Iori's original, texture-free landmark meshes and transparent fallback art.

Blender 4.5 LTS: blender --background --factory-startup -t 2 -P tools/hd2d/build_landmarks.py
Optional after --: --zones 1,3  --no-plates  --output DIR. No add-ons/network required.
Coordinates here are Blender XYZ: -Y faces the camera; exported +Y is up, +Z is front.
"""
import argparse
import json
import math
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector

TAU = math.tau
ROOT = Path(__file__).resolve().parents[2]
ARGS = argparse.ArgumentParser(description=__doc__)
ARGS.add_argument("--zones", default=",".join(str(x) for x in range(1, 13)))
ARGS.add_argument("--no-plates", action="store_true")
ARGS.add_argument("--output", type=Path, default=ROOT / "art/hd2d/landmarks")
OPT = ARGS.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
ZONES = json.loads((ROOT / "levels/thread.json").read_text(encoding="utf-8"))
INK, BODY, EDGE, GLOW, TRIM = range(5)
MOTIFS = ["The cracked moon gate", "The spore lanterns", "The smelter",
          "The frozen bell", "The tide lock", "The leaning sundial",
          "The flowering scar", "The sail mill", "The unbound folio",
          "The mirror geode", "The armillary", "The dawn loom"]


def mix(a, b, k):
    return tuple(x * (1 - k) + y * k for x, y in zip(a, b))


def parse_c(s):
    return tuple(int(s[i:i+2],16) / 255 for i in (0,2,4))


def lin(c):
    return c / 12.92 if c <= .04045 else ((c + .055) / 1.055)**2.4


def materials(p):
    accent, mid, dark = map(parse_c, p)
    cols = [mix(dark,mid,.27),mix(mid,accent,.16),mix(mid,accent,.54),
            accent, mix(mix(mid,accent,.44), (.76,.57,.43), .45)]
    result = []
    for i, c in enumerate(cols):
        m = bpy.data.materials.new(["Recess", "Stone", "RaisedEdge", "Inlay", "Patina"][i])
        m.use_nodes = True
        bs = m.node_tree.nodes.get("Principled BSDF")
        rgba = (*[lin(ch) for ch in c], 1)
        m.diffuse_color = rgba
        bs.inputs["Base Color"].default_value = rgba
        bs.inputs["Roughness"].default_value = .70 if i != 4 else .54
        if i == 3:
            bs.inputs["Emission Color"].default_value = rgba
            bs.inputs["Emission Strength"].default_value = .35
        result.append(m)
    return result


class Mesh:
    """Accumulate planar, flat-shaded islands into one draw mesh, not one node per brick."""
    def __init__(self):
        self.v, self.f, self.mat = [], [], []

    def shell(self, verts, polys, mat):
        n = len(self.v)
        self.v.extend(verts)
        self.f.extend(tuple(n + i for i in poly) for poly in polys)
        self.mat.extend(mat if isinstance(mat,list) else [mat] * len(polys))

    def extrusion(self, poly_xz, y, d, mat):
        n=len(poly_xz)
        self.shell([(x, yy, z) for yy in [y-d/2, y+d/2] for x,z in poly_xz],
                   [tuple(range(n)), tuple(range(n,n*2))] +
                   [(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)], mat)

    def plate(self,x,y,z,w,d,h,mat,cut=.0):
        k=min(cut, w*.22,h*.22)
        if k>0:
            shape=[(-w/2+k,-h/2),(w/2-k,-h/2),(w/2,-h/2+k),(w/2,h/2-k),
                   (w/2-k,h/2),(-w/2+k,h/2),(-w/2,h/2-k),(-w/2,-h/2+k)]
        else:
            shape=[(-w/2,-h/2),(w/2,-h/2),(w/2,h/2),(-w/2,h/2)]
        self.extrusion([(x+a,z+b) for a,b in shape],y,d,mat)

    def tube(self,a,b,r1,r2=None,mat=BODY,n=8):
        a,b = Vector(a),Vector(b)
        axis=(b-a).normalized()
        u=axis.cross(Vector((0,1,0)) if abs(axis.y)<.9 else Vector((1,0,0))).normalized()
        v=axis.cross(u).normalized()
        r2=r1 if r2 is None else r2
        verts=[tuple(c+(u*math.cos(i*TAU/n)+v*math.sin(i*TAU/n))*r)
               for c,r in ((a,r1),(b,r2)) for i in range(n)]
        self.shell(verts,[tuple(range(n)),tuple(range(n,2*n))]+
                   [(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)],mat)

    def bowl(self,levels,materials,n=12):
        """World-horizontal profile rings: shifting a crown off-axis must not tilt cap normals."""
        verts=[(x+r*math.cos(i*TAU/n),y+r*math.sin(i*TAU/n),z)
               for x,y,z,r in levels for i in range(n)]
        faces=[tuple(range(n)),tuple(range(len(verts)-n,len(verts)))]
        slots=[materials[0],materials[-1]]
        for level,mat in enumerate(materials):
            a=level*n
            faces.extend((a+i,a+(i+1)%n,a+n+(i+1)%n,a+n+i) for i in range(n))
            slots.extend([mat]*n)
        self.shell(verts,faces,slots)

    def ring(self,x,y,z,r,t,d,mat,start=0,span=360,n=20,sy=1):
        """Closed segmented ribbon with exposed flat facets and substantial side walls."""
        full=span>=359.99; pts=n if full else n+1
        verts=[]
        for i in range(pts):
            a=math.radians(start+span*i/n)
            for depth,ra in [(-d/2,r),(d/2,r),(d/2,r-t),(-d/2,r-t)]:
                verts.append((x+ra*math.cos(a),y+depth,z+sy*ra*math.sin(a)))
        faces=[]
        for i in range(n):
            j=(i+1)%pts
            faces.extend((i*4+k,i*4+(k+1)%4,j*4+(k+1)%4,j*4+k) for k in range(4))
        if not full: faces.extend([(0,1,2,3), tuple(range(4*(pts-1),4*pts))])
        self.shell(verts,faces,mat)

    def spindle(self,x,y,z,rx,ry,h,mat,n=6,slant=0):
        pts=[(x,y,z)]
        pts.extend((x+rx*math.cos(i*TAU/n),y+ry*math.sin(i*TAU/n),z+h*.32) for i in range(n))
        pts.append((x+slant,y,z+h))
        self.shell(pts,[(0,1+i,1+(i+1)%n) for i in range(n)]+
                   [(n+1,1+(i+1)%n,1+i) for i in range(n)],mat)

    def bell(self,x,y,z,r,h):
        self.tube((x,y,z+h*.18),(x,y,z+h*.74),r*.80,r*.48,BODY,12)
        self.tube((x,y,z),(x,y,z+h*.20),r,r*.76,EDGE,12)
        self.tube((x,y,z+h*.7),(x,y,z+h),r*.52,r*.22,TRIM,12)
        self.spindle(x,y,z-h*.20,r*.13,r*.13,h*.31,GLOW)

    def plinth(self,x,y,w,d,h):
        self.plate(x,y,h*.28,w,d,h*.56,INK,.09)
        self.plate(x,y,h*.76,w*.93,d*.87,h*.48,BODY,.07)
        self.plate(x,y,h*1.015,w*.97,d*.94,h*.08,EDGE,.02)

    def make(self, label, mats):
        mesh=bpy.data.meshes.new(label)
        mesh.from_pydata(self.v,[],self.f)
        for mat in mats: mesh.materials.append(mat)
        for p,m in zip(mesh.polygons,self.mat): p.material_index=m
        bm=bmesh.new(); bm.from_mesh(mesh)
        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
        bm.to_mesh(mesh); bm.free(); mesh.validate(verbose=False); mesh.update()
        ob=bpy.data.objects.new(label,mesh); bpy.context.collection.objects.link(ob)
        return ob


def build(zone):
    g=Mesh(); tube=g.tube; plate=g.plate; ring=g.ring; stem=g.spindle; foot=g.plinth
    if zone==1:
        # Segmented moon-porcelain gate: open broken crown, individual voussoirs, an off-axis bell.
        for x in [-1.74,1.74]:
            foot(x,.05,1.26,1.65,.48)
            plate(x,.08,1.27,.74,1.02,1.66,BODY,.08)
            for z in [.56,1.76,2.08]: plate(x,.02,z,.94,1.13,.13,EDGE,.03)
            plate(x,-.47,1.16,.13,.08,1.04,TRIM,.05)
        for i in range(11):
            if i==4: continue
            ring(0,.08,2.11,2.10,.64,1.02,
                 EDGE if i==5 else BODY,i*180/11+.7,180/11-1.4,3)
            ring(0,-.44,2.11,1.66,.07,.063,TRIM,i*180/11+.85,180/11-1.7,3)
        ring(0,.73,2.10,1.83,.17,.15,INK,0,180,18)
        tube((-.38,.35,3.87),(-.38,.35,3.40),.038,mat=TRIM)
        g.bell(-.38,.35,2.73,.40,.68)
    elif zone==2:
        # Forest of broad faceted mushrooms, exposed gills and hanging spore lanterns.
        for x,y,h,r in [(-1.16,.46,3.65,1.39),(.62,-.28,2.45,1.08),(1.65,.63,1.64,.82),(-1.95,-.52,1.21,.68)]:
            tube((x-.32,y+.12,.06),(x-.16,y,h*.54),r*.25,r*.16,BODY)
            tube((x-.16,y,h*.54),(x,y,h),r*.16,r*.24,EDGE)
            g.bowl([(x,y,h-.14,r*.55),(x,y,h+.05,r),(x-.03,y,h+r*.34,r*.60),
                    (x-.12,y,h+r*.42,r*.18)],[GLOW,BODY,EDGE],12)
            for j in range(5):
                a=(j+.35)*TAU/5
                cx=x+.32*r*math.cos(a);cy=y+.32*r*math.sin(a)
                stem(cx,cy,h+r*.34,.067*r,.067*r,r*.09,GLOW,5)
            for j in range(3):
                u=float(j-1)*.40*r
                zz=h-.03-.40*r*(1-.40*abs(j-1))
                tube((x+u,y-r*.46,zz),(x+u,y-r*.46,h-.01),.018,mat=TRIM,n=5)
                stem(x+u,y-r*.46,zz-.13,.08,.08,.15,GLOW)
        for x in [-1.7,-.35,.94]: stem(x,-.52,.0,.33,.22,.37,INK,6,.16)
    elif zone==3:
        # Foundry: crucible belly, stepped flue, grate, overflow pipes and metal bands.
        foot(-.25,0,3.28,1.9,.50)
        for lo,hi,r0,r1,ma in [(.42,1.15,.86,1.32,INK),(1.15,2.42,1.32,1.07,BODY),(2.42,2.92,1.07,.67,EDGE),
                                 (2.92,4.12,.68,.52,BODY),(4.12,4.3,.71,.71,TRIM)]:
            tube((-.25,.0,lo),(-.25,0,hi),r0,r1,ma,10)
        for z,r in [(1.28,1.37),(2.26,1.16),(3.42,.67)]:
            tube((-.25,0,z),(-.25,0,z+.11),r,r,TRIM,10)
        plate(-.26,-1.23,1.63,1.04,.10,.69,GLOW,.12)
        for x in [-.58,-.28,.02]:plate(x,-1.31,1.63,.09,.09,.70,INK)
        for x,y,h in [(1.36,.26,2.50),(1.78,.58,3.23),(-1.57,.4,1.97)]:
            tube((x,y,.1),(x,y,h),.23,mat=TRIM)
            tube((x,y,h-.25),(x,y,h),.31,mat=BODY)
            tube((x,y,.6),(-.25,y,.6),.17,mat=INK)
    elif zone==4:
        # Wind-shelter with upswept tiers, snow cap and three unequal frost bells.
        for x in [-1.65,1.65]:
            foot(x,.04,.74,1.16,.36)
            plate(x,.13,1.60,.29,.58,2.62,BODY,.055)
            tube((x,.12,2.13),(x*.57,.12,2.85),.105,mat=TRIM,n=6)
        profile=[(-2.37,3.1),(-1.45,3.13),(-.41,3.44),(0,3.82),(.41,3.45),(1.45,3.13),
                 (2.37,3.1),(2.14,2.86),(.71,2.91),(-.71,2.91),(-2.14,2.86)]
        g.extrusion(profile,.10,1.54,BODY)
        for i in range(6):
            a,b=profile[i:i+2];tube((a[0],-.66,a[1]+.035),(b[0],-.66,b[1]+.035),.072,mat=EDGE,n=6)
        for x,z,r in [(-.92,2.02,.27),(0,1.34,.48),(.96,2.13,.22)]:
            tube((x,0,z+r*1.35),(x,0,2.91),.034,mat=TRIM)
            g.bell(x,0,z,r,r*1.38)
        for x in [-2.12,-1.72,.86,1.16,1.95]:stem(x,-.63,2.56-(abs(x)%1)*.33,.06,.07,.42,EDGE)
    elif zone==5:
        # Tide lock with stepped posts, ratcheted sluice and buoyant lantern.
        for i,x in enumerate([-1.85,1.23]):
            h=2.99 if i==0 else 3.67
            foot(x,.08,.93,1.28,.43)
            plate(x,.08,h/2+.14,.56,.83,h,BODY,.09)
            plate(x,.08,h+.08,.84,1.01,.20,EDGE,.06)
            for j in range(4):plate(x,-.38,.77+j*.39,.31 if j%2==0 else .19,.06,.045,GLOW)
        for i in range(4):
            z=.68+i*.35;plate(-.29,.43,z,2.62,.32,.29,INK if i%2==0 else BODY,.06)
        plate(-.22,.30,2.35,3.15,.55,.20,TRIM,.04)
        ring(.45,-.35,2.45,.55,.12,.17,EDGE,n=12)
        for i in range(4):
            a=i*TAU/4;tube((.45,-.35,2.45),(.45+.46*math.cos(a),-.35,2.45+.46*math.sin(a)),.047,mat=TRIM)
        tube((-1.72,.17,2.94),(-.88,.17,2.94),.065,mat=TRIM)
        tube((-.91,.17,2.94),(-.91,.17,2.20),.028,mat=TRIM)
        stem(-.91,.17,1.80,.18,.18,.41,GLOW)
    elif zone==6:
        # Broken solar dial; two metrological arcs, offset mounting angle, engraved gnomon.
        foot(-.22,0,3.78,1.7,.55)
        g.extrusion([(-1.34,.5),(.90,.5),(.14,2.48),(-.43,2.49)],.22,.84,BODY)
        for j in range(12):
            if j in (1,2):continue
            ring(-.18,.0,2.65,1.64,.32,.47,EDGE if j%4==0 else BODY,j*30+1,28,3)
        ring(-.18,.22,2.65,1.25,.08,.14,TRIM,40,279,22)
        for i in range(10):
            a=math.radians(65+i*27)
            tube((-.18+1.12*math.cos(a),-.26,2.65+1.12*math.sin(a)),
                 (-.18+1.35*math.cos(a),-.26,2.65+1.35*math.sin(a)),.031,mat=GLOW,n=5)
        g.extrusion([(-.34,2.40),(.02,2.57),(1.64,4.27),(-.24,2.84)],-.47,.11,TRIM)
        stem(-.18,-.48,2.40,.21,.12,.44,GLOW)
    elif zone==7:
        # A twisted grafted cherry tree: structure forks in three dimensions, not flat planes.
        tube((-.42,0,.03),(-.25,.14,1.23),.40,.29,BODY,7)
        tube((-.25,.14,1.23),(.16,.04,2.13),.31,.23,TRIM,7)
        for end,elbow in [((-2.06,-.20,2.96),(-1.30,.13,2.20)),((-.84,.64,3.91),(-.40,.67,2.98)),
                          ((.50,.05,4.16),(.79,.21,3.02)),((2.10,-.19,3.15),(1.32,-.34,2.44)),
                          ((1.52,.76,3.73),(1.24,.75,2.82))]:
            tube((.03,.09,1.94),elbow,.19,.12,BODY,7)
            tube(elbow,end,.135,.042,TRIM,6)
            x,y,z=end
            for j in range(4):
                a=j*TAU/4 + .3
                cx=x+.37*math.cos(a);cy=y+.33*math.sin(a);cz=z+.14*(j%2)
                stem(cx,cy,cz-.29,.46,.39,.60,EDGE if j%3==0 else BODY,7,.13)
                stem(cx-.13,cy-.26,cz+.06,.17,.14,.18,GLOW,5)
        for x,y in [(-1,-.35),(.94,-.21),(.72,.70)]:
            tube((-.34,0,.46),(x,y,.045),.23,.05,INK,6)
    elif zone==8:
        # Port turbine: heavy mast, radially staggered triangular canvas sails, rigged rear brace.
        foot(-.38,0,1.85,1.46,.46)
        g.extrusion([(-1.06,.42),(.24,.42),(-.12,3.03),(-.49,3.10)],.24,.79,BODY)
        tube((-.34,-.07,2.88),(-.34,-.56,2.88),.26,mat=TRIM,n=10)
        for i in range(4):
            a=math.radians(24+i*90);u=Vector((math.cos(a),math.sin(a))); v=Vector((-u.y,u.x))
            pivot=Vector((-.34,2.88)); end=pivot+u*1.74
            tube((pivot.x,-.55,pivot.y),(end.x,-.55,end.y),.069,mat=TRIM,n=6)
            ps=[pivot+u*.40,pivot+u*1.67,pivot+u*1.47+v*.48,pivot+u*.78+v*.22]
            g.extrusion([tuple(p) for p in ps],-.50,.07,EDGE if i%2==0 else BODY)
            v1=pivot+u*.86; v2=pivot+u*.86+v*.22
            tube((v1.x,-.555,v1.y),(v2.x,-.555,v2.y),.031,mat=GLOW,n=5)
        tube((-.16,.43,2.70),(1.47,.82,.08),.070,mat=TRIM)
        plate(1.47,.79,.13,.46,.49,.24,BODY,.06)
    elif zone==9:
        # A giant open folio on book-spine pedestals; offset leaves show gilded paper thickness.
        foot(0,.06,3.12,1.52,.46)
        for i in range(6):
            x=-.98+i*.38; h=[1.40,1.78,2.01,1.54,1.71,1.30][i]
            plate(x,.18,.45+h*.5,.33,.91,h,INK if i%3==0 else BODY,.06)
            for z in [.67,.84,.45+h-.17]:plate(x,-.30,z,.26,.09,.055,TRIM)
        for s in [-1,1]:
            for j in range(4):
                lift=j*.13
                shape=[(s*.07,2.13+lift),(s*.58,2.34+lift),(s*1.38,2.49+lift),
                       (s*(2.10-j*.09),2.45+lift+j*.06),(s*(2.04-j*.09),2.31+lift+j*.06),
                       (s*1.33,2.35+lift),(s*.55,2.20+lift),(s*.06,2.03+lift)]
                g.extrusion(shape,.08,1.42-j*.10,TRIM if j==0 else EDGE if j==3 else BODY)
        tube((0,-.68,2.10),(0,.72,2.10),.137,mat=TRIM,n=8)
        for x,y,z in [(-.74,.12,3.09),(.29,.36,3.62),(1.23,.22,3.25)]:
            g.extrusion([(x-.24,z),(x+.30,z+.13),(x+.22,z+.43),(x-.20,z+.29)],y,.075,EDGE)
            tube((x-.12,y-.05,z+.12),(x+.16,y-.05,z+.18),.023,mat=TRIM,n=5)
    elif zone==10:
        # A mirror amphitheatre with a large open frame and self-supporting faceted crystal cluster.
        foot(0,.15,3.48,1.60,.41)
        ring(.0,.39,2.26,1.64,.15,.37,TRIM,4,339,8,1.05)
        ring(.0,.59,2.26,1.52,.10,.21,BODY,4,339,8,1.05)
        for x,y,h,r,sk in [(-1.39,.20,1.64,.39,-.42),(-.76,-.16,2.49,.43,-.42),
                           (.17,.44,3.42,.61,.14),(1.02,-.08,2.02,.40,.31),(1.42,.48,1.25,.35,.35)]:
            stem(x,y,.35,r,r*.78,h,BODY if y>.1 else EDGE,5,sk)
            g.extrusion([(x+sk*.05,.35+h*.33),(x+sk*.15+.055,.35+h*.32),
                         (x+sk*.91,.35+h*.93)],y-r*.76,.045,GLOW)
    elif zone==11:
        # Armillary rings rotate in different planes; the celestial equator cannot read as a flat logo.
        foot(0,0,2.61,1.51,.48)
        tube((0,.13,.43),(0,.13,1.33),.62,.27,BODY,8)
        for x in [-1.25,1.25]:
            tube((x*.33,.15,.60),(x,.15,2.41),.18,.10,TRIM,8)
        for pitch,yaw,rad,ma in [(0,0,1.55,BODY),(.58,.4,1.48,TRIM),(1.00,-.7,1.29,EDGE)]:
            prev=None
            for i in range(25):
                a=i*TAU/24
                px=rad*math.cos(a); pz=rad*math.sin(a); py=-pz*math.sin(pitch); pz*=math.cos(pitch)
                p=(px*math.cos(yaw)-py*math.sin(yaw),px*math.sin(yaw)+py*math.cos(yaw),2.63+pz)
                if prev:tube(prev,p,.062 if ma!=BODY else .106,mat=ma,n=5)
                prev=p
        stem(0,0,2.23,.34,.34,.81,GLOW,8)
        for x,y,z in [(-1.22,-.34,3.48),(.94,.43,3.57),(.58,-.96,1.99)]:
            stem(x,y,z-.13,.14,.14,.31,GLOW)
    elif zone==12:
        # Open-backed textile loom with different depth planes and a partially woven triangular cloth.
        for x in [-1.57,1.58]:
            foot(x,0,.84,1.69,.39)
            plate(x,.16,2.0,.31,.54,3.35,BODY,.082)
            stem(x,.16,3.58,.18,.21,.51,TRIM)
            tube((x,.32,2.50),(x,.84,.36),.093,mat=TRIM)
        for z in [.72,3.5]:
            tube((-1.79,-.01,z),(1.85,-.01,z),.15,mat=TRIM,n=10)
            for x in [-1.80,1.82]:stem(x,-.01,z-.2,.18,.22,.40,EDGE,8)
        for i in range(13):
            x=-1.22+i*.204
            tube((x,.02,.75),(x,.02,3.49),.026,mat=EDGE if i%3 else GLOW,n=5)
        for i in range(10):
            z=.84+i*.185;w=2.5-.14*i
            plate(-1.25+w*.5,-.035,z,w,.11,.15,BODY if i%4 else EDGE,.028)
        g.extrusion([(-.16,2.19),(.61,2.53),(1.18,2.63),(.57,2.35)],-.15,.14,TRIM)
        tube((1.04,-.15,2.58),(1.51,-.04,3.41),.025,mat=GLOW,n=5)
    return g


def setup_camera_and_light(obj):
    scene=bpy.context.scene
    scene.render.engine="CYCLES"
    scene.cycles.device="CPU"
    scene.cycles.samples=48
    scene.cycles.max_bounces=3
    scene.cycles.use_denoising=False
    scene.render.threads_mode="FIXED"; scene.render.threads=2
    scene.render.resolution_x=scene.render.resolution_y=256
    scene.render.resolution_percentage=100
    scene.render.film_transparent=True
    scene.render.image_settings.file_format="PNG"
    scene.render.image_settings.color_mode="RGBA"
    scene.render.image_settings.color_depth="8"
    scene.view_settings.view_transform="Standard"
    world=bpy.data.worlds.new("OvercastBounce")
    world.use_nodes=True
    world.node_tree.nodes.get("Background").inputs["Color"].default_value=(.62,.71,.88,1)
    world.node_tree.nodes.get("Background").inputs["Strength"].default_value=.31
    scene.world=world
    def aim(o,loc):
        o.rotation_euler=(Vector(loc)-o.location).to_track_quat("-Z","Y").to_euler()
    def area(name,xyz,energy,col,size):
        l=bpy.data.lights.new(name,"AREA");l.energy=energy;l.color=col;l.shape="DISK";l.size=size
        o=bpy.data.objects.new(name,l);scene.collection.objects.link(o);o.location=xyz;aim(o,(0,0,2.10))
    area("Key_upper_left",(-4.6,-5.9,8.2),710,(1.0,.95,.88),4.0)
    area("Cool_fill",(4.8,-4,4.0),190,(.64,.78,1),4)
    area("Rim",(-1.70,3.7,6.0),410,(.82,.91,1),2.35)
    cam=bpy.data.cameras.new("OrthographicPlate"); cam.type="ORTHO"
    c=bpy.data.objects.new("ProofCamera",cam);scene.collection.objects.link(c);scene.camera=c
    target=Vector((0,0,2.10)); c.location=target+Vector((2.35,-11.0,2.65));aim(c,target)
    # Auto frame geometry in camera space; place all modules on the same central axis for fallbacks.
    bpy.context.view_layer.update()
    inv=c.matrix_world.inverted()
    coords=[inv @ obj.matrix_world @ v.co for v in obj.data.vertices]
    lo=[min(p[i] for p in coords) for i in [0,1]]
    hi=[max(p[i] for p in coords) for i in [0,1]]
    dx,dy=[(a+b)/2 for a,b in zip(lo,hi)]
    c.location+=c.rotation_euler.to_quaternion() @ Vector((dx,dy,0))
    cam.ortho_scale=max(hi[0]-lo[0],hi[1]-lo[1])*1.12


def run():
    OPT.output.mkdir(parents=True,exist_ok=True)
    for z in [int(v) for v in OPT.zones.split(",")]:
        if not 1<=z<=len(ZONES): raise ValueError("Zone must be in 1..12")
        bpy.ops.wm.read_factory_settings(use_empty=True)
        ob=build(z).make("Iori_%02d_%s"%(z,MOTIFS[z-1].replace(" ","_")),materials(ZONES[z-1]["palette"]))
        ob.select_set(True); bpy.context.view_layer.objects.active=ob
        path=OPT.output / ("zone_%02d"%z)
        result=bpy.ops.export_scene.gltf(filepath=str(path.with_suffix(".glb")),export_format="GLB",
            use_selection=True,export_yup=True,export_animations=False,export_normals=True,
            export_materials="EXPORT",export_cameras=False,export_lights=False,export_extras=False)
        if "FINISHED" not in result: raise RuntimeError(result)
        ob.data.calc_loop_triangles()
        print("LANDMARK %02d: %d triangles; %d bytes"%(z,len(ob.data.loop_triangles),path.with_suffix(".glb").stat().st_size),flush=True)
        if not OPT.no_plates:
            setup_camera_and_light(ob)
            bpy.context.scene.render.filepath=str(path.with_suffix(".png"))
            bpy.ops.render.render(write_still=True)


if __name__=="__main__":
    run()
