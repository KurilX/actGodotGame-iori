import argparse, hashlib, json, math, statistics
from collections import Counter, deque
from pathlib import Path
from PIL import Image

NATIVE=100
SOLE=99
PORTRAIT=(240,430)
PORTRAIT_Y=104
ATLAS=(720,534)
KEYS=('potter','ferryman','child','bronze','grower','weaver','listener','spore','bridge_surveyor')
NN=Image.Resampling.NEAREST

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def strong_box(im):
    return im.getchannel('A').point(lambda a:255 if a>=128 else 0).getbbox()

def crop_grid(im,c,r,cols,rows):
    w,h=im.size
    return im.crop((c*w//cols,r*h//rows,(c+1)*w//cols,(r+1)*h//rows))

def source_mask(im):
    """Use real source alpha. For flat opaque studio backgrounds, remove only edge-connected pixels."""
    im=im.convert('RGBA')
    w,h=im.size
    if im.getchannel('A').getextrema()[0]<64:
        return im,'source alpha'
    src=list(im.getdata())
    edges=[*src[:w],*src[-w:],*(src[x*w] for x in range(h)),*(src[x*w+w-1] for x in range(h))]
    col,cnt=Counter(p[:3] for p in edges).most_common(1)[0]
    agree=lambda p: max(abs(u-v) for u,v in zip(p[:3],col))<=12
    if sum(agree(p) for p in edges)<len(edges)*.65:
        raise ValueError('No explicit alpha or single flat surrounding background')
    visited=bytearray(w*h)
    q=deque()
    def push(i):
        if not visited[i] and agree(src[i]):
            visited[i]=1
            q.append(i)
    for c in range(w): push(c);push((h-1)*w+c)
    for r in range(h): push(r*w);push(r*w+w-1)
    while q:
        i=q.popleft()
        if i%w: push(i-1)
        if i%w<w-1: push(i+1)
        if i>=w: push(i-w)
        if i<(h-1)*w: push(i+w)
    im.putalpha(Image.frombytes('L',(w,h),bytes(0 if v else 255 for v in visited)))
    return im,'flat edge background removed'

def foot_x(im,b):
    x0,y0,x1,y1=b
    a=im.getchannel('A')
    p=a.crop((x0,y1-max(2,round((y1-y0)*.052)),x1,y1)).point(lambda v:255 if v>=128 else 0).getbbox()
    return x0+(p[0]+p[2])/2 if p else (x0+x1)/2

def drop_singletons(im):
    """Ignore a few detached AA/glint pixels on an otherwise static street mask."""
    buf=list(im.get_flattened_data()) if hasattr(im,'get_flattened_data') else list(im.getdata())
    w,h=im.size
    points={i for i,p in enumerate(buf) if p[3]>=128}
    while points:
        stack=[points.pop()]
        using=[]
        while stack:
            i=stack.pop();using.append(i)
            x,y=i%w,i//w
            for a in range(max(0,x-1),min(w,x+2)):
                for b in range(max(0,y-1),min(h,y+2)):
                    j=b*w+a
                    if j in points:
                        points.remove(j);stack.append(j)
        if len(using)<=3:
            for i in using:buf[i]=(0,0,0,0)
    im.putdata(buf)
    return im

def transform(images, width, height, target_height, ground, max_width, *, survey=False):
    b=[strong_box(im) for im in images]
    if any(r is None for r in b): raise ValueError('Empty slot in sheet')
    ax=statistics.median(foot_x(im,r) for im,r in zip(images,b))
    ay=statistics.median(r[3] for r in b)
    # Share one scale and one pre-registration. A whole-cell offset is only used
    # for uneven source grid registration; it never resizes/warps any frame.
    scale=min(target_height/statistics.median(r[3]-r[1] for r in b),
              max_width/max(r[2]-r[0] for r in b))
    out=[]
    records=[]
    for im,rect in zip(images,b):
        if survey:
            # Exact fractional composition of the previously approved 300px review transform.
            tx=1.0;ty=10.0;rate=(291/300)*(100/627)
        else:
            rate=scale
            tx=width/2-ax*rate
            ty=ground-ay*rate
        result=im.transform((width,height), Image.Transform.AFFINE,(1/rate,0,-tx/rate,0,1/rate,-ty/rate),resample=NN)
        if width==100 and not survey:result=drop_singletons(result)
        bb=strong_box(result)
        if bb is None: raise ValueError("All foreground lost")
        # One integer registration correction within the fixed cell. Measures the
        # boots only; crown silhouette/breathing is retained, never stretched.
        dx=0;dy=(ground-bb[3]) if not survey else 0
        if abs(dy)>(8 if height==100 else 45) and not survey: raise ValueError(f"Source placement inconsistent: {rect} correction {dy}px")
        if dy:
            moved=Image.new('RGBA',(width,height))
            moved.paste(result,(dx,dy))
            result=moved;bb=strong_box(result)
        out.append(result)
        records.append({'source_bounds':rect,'dest_bounds':bb,'boot_center':round(foot_x(result,bb),2),
                        'source_registration_offset':dy,'alpha_sha':hashlib.sha256(result.tobytes()).hexdigest()})
    return out,records,{'scale':scale if not survey else (291/300)*(100/627), 'anchor':[ax,ay],'sole':ground}

def clean_slots(source,cols,rows,order):
    return [source_mask(crop_grid(source,c,r,cols,rows))[0] for c,r in order]

def prepare_row(source,row,edge,cut):
    start,end=(0,cut) if row==0 else (cut,source.height)
    images=[]
    for i in range(len(edge)-1):
        slot,_=source_mask(source.crop((edge[i],start,edge[i+1],end)))
        # Draft PNGs include a low-alpha studio wash. Keep only actual pixel
        # silhouettes so no rectangular ghost background follows the character.
        color=Image.new('RGBA',slot.size)
        mask=slot.getchannel('A').point(lambda a:255 if a>=128 else 0)
        color.paste(slot,(0,0),mask)
        images.append(color)
    bounds=[strong_box(im) for im in images]
    if any(b is None for b in bounds):raise ValueError(f"Empty slot in row {row}. Check {edge} at y={cut}.")
    if any(b[0]<2 or b[2]>im.width-2 or b[1]<2 or b[3]>im.height-2 for im,b in zip(images,bounds)):
        print('SOURCE EDGE WARNING',row,bounds)
    foot=[edge[i]+foot_x(im,b) for i,(im,b) in enumerate(zip(images,bounds))]
    # A tilted source grid can drift between columns: fit its horizontal pitch,
    # then use that same inferred template to register all cells in this row.
    # Do not reposition arms/legs or stretch individual poses.
    n=len(foot)
    mid=(n-1)*.5
    mean=sum(foot)/n
    pitch=sum((i-mid)*(a-mean) for i,a in enumerate(foot))/sum((i-mid)**2 for i in range(n))
    width=max(im.width for im in images)*2
    registered=[]
    for i,im in enumerate(images):
        dest=Image.new('RGBA',(width,im.height))
        x=round(width/2+edge[i]-(mean+(i-mid)*pitch))
        dest.paste(im,(x,0))
        registered.append(dest)
    return registered,{'row':row,'canvas_edges':edge,'row_split':cut,'foot_center':foot,'pitch':pitch}


def build(role,path,out,portrait_source=None,cut=None,idle_edges=None,portrait_edges=None):
    source=Image.open(path).convert('RGBA')
    survey=role=='bridge_surveyor'
    idle_order=[(0,0),(1,0),(0,1),(1,1)] if survey else [(c,1) for c in range(4)]
    dims=(2,2) if survey else (4,2)
    grids=[]
    cut=cut or source.height//2
    if survey:
        idle_slots=clean_slots(source,*dims,idle_order)
    else:
        idle_slots, grid=prepare_row(source,1,idle_edges or [i*source.width//4 for i in range(5)],cut)
        grids.append(grid)
    idle,idb,idtransform=transform(idle_slots,100,100,64,SOLE,79,survey=survey)
    assert len({x['alpha_sha'] for x in idb})==4,'Four different pixel poses required'
    assert all(x['dest_bounds'][3]==SOLE for x in idb),'Sprite must align sole row 98 with Ori'
    assert all(32<=x['dest_bounds'][1]<=41 for x in idb),'Crown height out of comparable range'
    assert max(x['boot_center'] for x in idb)-min(x['boot_center'] for x in idb)<=5,'Feet shift too far'
    if survey:
        atlas=Image.new('RGBA',(4*NATIVE,NATIVE))
        poses=[]
        por_transform=None
    else:
        psrc=Image.open(portrait_source).convert('RGBA') if portrait_source else source
        pcols,prows=(3,1) if portrait_source else (4,2)
        poses_src,grid=prepare_row(psrc,0,portrait_edges or [i*psrc.width//pcols for i in range(4)],cut if not portrait_source else psrc.height)
        grids.append(grid)
        portraits,poses,por_transform=transform(poses_src,*PORTRAIT,393,413,211)
        assert len({x['alpha_sha'] for x in poses})==3,'Three expressive portraits required'
        atlas=Image.new('RGBA',ATLAS)
        for i,img in enumerate(portraits):
            atlas.paste(img,(i*PORTRAIT[0],PORTRAIT_Y))
    for i,img in enumerate(idle):atlas.paste(img,(i*NATIVE,0))
    file=out/(role+'.png')
    atlas.save(file,optimize=True)
    return {'role':role,'original_size':source.size,'source_sha256':sha(path),'atlas_sha256':sha(file),'atlas_size':atlas.size,'poses':poses,'idle':idb,
            'source_grids':grids,'idle_transform':idtransform,'portrait_transform':por_transform,'bytes':file.stat().st_size}

def apply_ferry_thinking(atlas_file, meta, correction):
    """Replace the thinking cell only with a fresh, externally generated repair."""
    proposal=Image.open(correction).convert('RGBA')
    # Copy the selected unchanged range of raw pixels; all seven other source
    # cells are independent and are not in the output patch.
    grid=meta['source_grids'][1]
    edge=grid['canvas_edges']
    old_anchor=meta['portrait_transform']['anchor']
    scale=meta['portrait_transform']['scale']
    first=edge[2]
    width=max(b-a for a,b in zip(edge,edge[1:]))*2
    image=proposal.crop((first,0,edge[3],grid['row_split']))
    clip=image.getchannel('A').point(lambda a:255 if a>=128 else 0)
    room=Image.new('RGBA',(width,image.height))
    center=sum(grid['foot_center'])/len(grid['foot_center'])+grid['pitch']
    room.paste(image,(round(width/2+first-center),0),clip)
    tx=PORTRAIT[0]/2-old_anchor[0]*scale
    ty=413-old_anchor[1]*scale
    pose=room.transform(PORTRAIT,Image.Transform.AFFINE,(1/scale,0,-tx/scale,0,1/scale,-ty/scale),resample=NN)
    box=strong_box(pose)
    assert box and 390<=box[3]<=421 and 0<box[0]<box[2]<PORTRAIT[0],'Repair missed dialogue bounds'
    atlas=Image.open(atlas_file).convert('RGBA')
    atlas.paste(pose,(2*PORTRAIT[0],PORTRAIT_Y))
    atlas.save(atlas_file,optimize=True)
    meta['atlas_sha256']=sha(atlas_file)
    meta['bytes']=atlas_file.stat().st_size
    meta['poses'][2].update(dest_bounds=box,alpha_sha=hashlib.sha256(pose.tobytes()).hexdigest())
    meta['ferryman_thinking_repair_sha256']=sha(correction)
    return meta

if __name__=='__main__':
    p=argparse.ArgumentParser(description='Pack original village cast sprite sheets into Godot atlases with a grounded common pixel scale.')
    p.add_argument('output',type=Path)
    p.add_argument('source',nargs='+',help='role=/path/to/original-image.png')
    p.add_argument('--grids',type=Path,help='Per-role measured source cell boundaries, optionally')
    p.add_argument('--ferryman-thinking',type=Path,help='Optional source PNG containing the verified ferry thinking correction')
    a=p.parse_args();a.output.mkdir(parents=True,exist_ok=True)
    grids=json.loads(a.grids.read_text(encoding='utf-8')) if a.grids else {}
    for arg in a.source:
        role,path=arg.split('=',1)
        if role not in KEYS:raise ValueError(role)
        data=build(role,Path(path),a.output,**grids.get(role,{}))
        if role=='ferryman' and a.ferryman_thinking:
            data=apply_ferry_thinking(a.output/(role+'.png'),data,a.ferryman_thinking)
        (a.output/(role+'.json')).write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
        print(role,data['bytes'],[(x['dest_bounds'],x['source_registration_offset']) for x in data['idle']])
