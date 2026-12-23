"""Build Ori's attack-only sprite revision from ImageGen key poses and the live idle.
Run from any directory with Python 3 + Pillow. No external requests or model keys.
Existing 300×300 player textures are replaced in this worktree, not the SpriteFrames
resource or the combat controller. See README.md for timeline/pose provenance.
"""
import base64, hashlib, io, json, shutil
from pathlib import Path
# Retain this original atlas pipeline for historical reference only. Direct rebuilds use
# the new full tree; both sets share the new canonical handoff, not the prior idle.
if __name__ == "__main__":
    import subprocess, sys
    sys.exit(subprocess.call(["node", str(Path(__file__).resolve().parents[1] / "ori_volume" / "build.cjs")]))
from PIL import Image, ImageChops

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
FRAMES = ROOT / 'art/characters/ori/frames'
KEYS = Image.open(HERE/'keyposes.png').convert('RGBA')
IDLE_PATH = FRAMES/'ori_idle_0.png'
IDLE = Image.open(IDLE_PATH).convert('RGBA')
assert IDLE.size == (300, 300)
assert IDLE.getbbox() == (95,106,207,296), 'Expected the live 300px Ori, not the old HEAD character'
# Each source cel is 98x98, preserving a single common scale from one generated atlas.
# Explicit planted stance anchors, in source pixels; deliberately not re-centred
# on a moving knife or on the leftmost strands of trailing hair.
FOOT_X = [51,48,48,50,49,50,47,48]
STANCES = []
for i, foot in enumerate(FOOT_X):
    x = 98*(i%4); y = 98*(i//4)
    tile = KEYS.crop((x,y,x+98,y+98))
    STANCES.append((tile, foot, tile.getbbox()[3]))
# (cel, lateral offset at the head, foot midpoint offset, relative Y scale)
# Row 1: chamber / forward flick / parrying crosscut / high cut
# Row 2: low coil / full reach sweep / overhead chamber / low finishing cut
def p(n,lean=0,shift=0,height=1.0): return (n,lean,shift,height)
MOVES = {
    'atk1': ('点刺','针尖向前，一拍回腕。',.24,.06,.16,
        [None,p(0,-3,0,.98),p(2,-2,0,.98),p(1,6,1,.98),p(2,2,0,1),None]),
    'atk2': ('回切','反手起势，短促横切后收肩。',.22,.05,.15,
        [None,p(0,0,0,.97),p(1,2,0,.98),p(2,8,1,.96),p(0,2,0,.99),None]),
    'atk3': ('上挑','先沉肩藏刀，再向斜上方挑起。',.30,.08,.20,
        [None,p(4,-4,-1,.97),p(2,-1,0,.97),p(3,5,1,1.01),p(0,3,0,1.015),None]),
    'atk4': ('疾掠','收膝，冲身下切，低位收刀。',.36,.08,.22,
        [None,p(0,-5,-1,1.02),p(3,0,0,1.01),p(7,10,3,.97),p(4,1,1,.98),None]),
    'heavy1': ('横扫','重心后撤蓄力，转髋横扫。',.55,.20,.34,
        [None,p(0,-2),p(4,-7,-1,.94),p(4,0,0,.92),p(5,9,2,.95),p(2,8,1,.97),p(0,0,0,.98),None]),
    'heavy2': ('挑月','先把刀沉低，再沿身体前方挑向高处。',.62,.22,.38,
        [None,p(4,-2,0,.98),p(4,-7,-1,.91),p(2,-1,0,.94),p(3,8,2,1.035),p(6,4,1,1.02),p(0,2,0,1.015),None]),
    'heavy3': ('下砸','刀过头顶，直落低位，保留落地余势。',.85,.34,.52,
        [None,p(0,-4,0,1.01),p(6,-5,-1,.99),p(6,3,0,1.07),p(7,10,3,.94),p(7,5,2,.90),p(4,1,0,.98),None])
}
L_TIME = [0,.12,.26,.42,.72,.88,1]
H_TIME = [0,.08,.18,.28,.40,.62,.78,.90,1]
def render(spec):
    if spec is None:return IDLE.copy()
    idx,lean,shift,h=spec
    tile,foot,base=STANCES[idx]
    scale=2.51; sy=scale*h
    # x_dest = 150 + shift + scale*(x-foot) + lean*(base-y)/75;
    # y_dest = 296 + sy*(y-base). Nearest sampling, no motion smear / ghosts.
    # PIL samples at pixel centers. Align the occupied pixel row, not the empty
    # bottom of a canvas, so every cel returns precisely to y=295.
    im=tile.transform((300,300),Image.Transform.AFFINE,
        (1/scale,lean/(75*sy*scale),foot-(150+shift)/scale-296*lean/(75*sy*scale),
         0,1/sy,base-296/sy),resample=Image.Resampling.NEAREST)
    b=im.getbbox()
    assert b and b[0]>5 and b[2]<295 and b[1]>12 and b[3]==296,(idx,b)
    return im
def pngdata(im):
    out=io.BytesIO();im.save(out,'PNG',optimize=True)
    return 'data:image/png;base64,'+base64.b64encode(out.getvalue()).decode('ascii')
def preview():
    encoded=[]; ids={};moves=[]
    for name,(label,desc,dur,on,off,keys) in MOVES.items():
        fi=[]
        for i in range(len(keys)):
            im=Image.open(FRAMES/f'ori_{name}_{i}.png').convert('RGBA')
            raw=im.tobytes();hh=hashlib.sha256(raw).digest()
            if hh not in ids:
                ids[hh]=len(encoded);encoded.append(pngdata(im))
            fi.append(ids[hh])
        moves.append(dict(id=name,name=label,desc=desc,dur=dur,on=on,off=off,frames=fi,beats=H_TIME if name.startswith('heavy') else L_TIME))
    html=(HERE/'preview.template.html').read_text(encoding='utf8').replace('/*DATA*/null',json.dumps(dict(assets=encoded,moves=moves),ensure_ascii=False,separators=(',',':')))
    (HERE/'Iori-Attacks.html').write_text(html,encoding='utf8')
if __name__=='__main__':
    for name,(_,_,dur,on,off,keys) in MOVES.items():
        timeline=H_TIME if len(keys)==8 else L_TIME;contact=4 if len(keys)==8 else 3
        assert on <= timeline[contact]*dur <= off
        for i,k in enumerate(keys):
            out=FRAMES/f'ori_{name}_{i}.png'
            if k is None:shutil.copyfile(IDLE_PATH,out)
            else:render(k).save(out,optimize=True)
        assert len({hashlib.sha256(render(k).tobytes()).hexdigest() for k in keys})==len(keys)-1
    preview()
    print(f'{len(MOVES)} moves, {sum(len(x[-1]) for x in MOVES.values())} frames; standalone preview:',HERE/'Iori-Attacks.html')
