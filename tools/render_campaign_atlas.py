"""Render the offline field atlas from the Godot campaign geometry; stdlib only."""
import argparse
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
def build(root=ROOT):
    source = (root / 'levels/campaign_atlas.json').read_text(encoding='utf8').encode('utf8')
    data = json.loads(source)
    if data.get('version') != 2:
        raise ValueError('This renderer expects campaign atlas v2')
    data['regions'] = json.loads((root / 'levels/thread.json').read_text(encoding='utf8'))
    data['villages'] = json.loads((root / 'levels/villages.json').read_text(encoding='utf8'))
    data['source'] = hashlib.sha256(source).hexdigest()[:12]
    rooms = {r['id']: r for r in data['rooms']}
    if len(rooms) != 48:
        raise ValueError('Expected 48 distinct campaign rooms')
    for r in rooms.values():
        g, grid = r['geometry'], r['grid']
        if not grid or not all(len(row) == len(grid[0]) and set(row) <= {'.', '#'} for row in grid):
            raise ValueError(f"Invalid occupancy grid in {r['id']}")
        if not (g['cell'][0] > 0 and g['cell'][1] > 0):
            raise ValueError(f"Invalid scale in {r['id']}")
        for d in r['doors']:
            if d['slot'] not in r['anchors'] or (d['to'] not in rooms and d['to'] != 48):
                raise ValueError(f"Unresolved door from {r['id']}: {d}")
            if d['to'] in rooms:
                dest = rooms[d['to']]
                index = d['entry'] - 10
                if not (0 <= index < len(dest['doors']) and dest['doors'][index]['slot'] in dest['anchors']):
                    raise ValueError(f"Unresolved entry from {r['id']}: {d}")
    return TEMPLATE.replace('/*DATA*/', json.dumps(data,ensure_ascii=False,separators=(',',':')).replace('<',r'\u003c'))

TEMPLATE = r'''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'none';">
<title>缀 · 地下针路地图册</title><style>
:root{color-scheme:dark;--ink:#0b141b;--panel:#14232c;--line:#31454c;--fg:#eef2df;--mut:#b2c4c2;--gold:#f4ce91;--mint:#93dbc3}
*{box-sizing:border-box}body{margin:0;background:radial-gradient(ellipse at 85% 0%,#20394a 0,transparent 35rem),var(--ink);color:var(--fg);font:15px/1.6 system-ui,"Microsoft YaHei",sans-serif}main{max-width:1500px;margin:auto;padding:24px}h1,h2,h3,p{margin:0}h1{font:700 clamp(34px,6vw,70px)/1.12 Georgia,"SimSun",serif;letter-spacing:.08em;margin:9px 0}h2{font-size:23px}.eyebrow{font:600 12px ui-monospace,monospace;letter-spacing:.15em;color:var(--gold)}.mut,small{color:var(--mut)}header{padding:24px 0 20px;border-bottom:1px solid var(--line)}.stats{display:flex;flex-wrap:wrap;gap:9px;margin-top:16px}.stats div{min-width:95px;padding:8px 12px;border:1px solid var(--line);border-radius:4px;background:#10222d}.stats b{display:block;color:var(--gold);font-size:25px;line-height:1.1}
section{border:1px solid var(--line);border-radius:10px;background:var(--panel);margin-top:18px;overflow:hidden}.head,.body{padding:14px 18px}.head{border-bottom:1px solid var(--line)}.controls,.legend{display:flex;align-items:center;gap:9px;flex-wrap:wrap;margin-top:8px}button,select,input[type=search]{font:inherit;color:inherit;background:#192e39;border:1px solid #47626b;border-radius:4px;padding:5px 9px}button,select{cursor:pointer}button:focus-visible,select:focus-visible,input:focus-visible,[role=button]:focus-visible{outline:2px solid var(--gold);outline-offset:2px}input[type=checkbox]{accent-color:var(--mint)}.legend{font-size:12px;color:var(--mut)}.dot{display:inline-block;width:10px;height:10px;margin-right:4px}.canvas{overflow:auto;background:#0b161e;overscroll-behavior:contain}.canvas svg{display:block;width:100%;height:auto}.canvas svg.zoom{width:175%;max-width:none}.world{min-width:690px}.terrain{min-width:580px}.cell{shape-rendering:crispEdges}.node{cursor:pointer}.node:hover .rim,.node:focus .rim{stroke:#fff7d9;opacity:1}.chosen .rim{stroke:#ffd58a;opacity:1}.axis{font-family:ui-monospace,monospace;font-size:16px;fill:#c2cecb}.marker{font-weight:700;paint-order:stroke;stroke:#08131e;stroke-width:5}.cols{display:grid;grid-template-columns:minmax(0,1.5fr) minmax(0,1fr);gap:16px}.door{display:flex;justify-content:space-between;align-items:center;gap:9px;padding:10px 0;border-bottom:1px solid var(--line)}.door strong{display:block}.door button{white-space:nowrap}.note{padding:9px 12px;background:#192e36;border-left:3px solid var(--gold);font-size:13px;margin:10px 0}.pills{display:flex;gap:6px;flex-wrap:wrap}.pill{border:1px solid var(--line);padding:4px 8px;border-radius:4px;color:var(--mint)}footer{font-size:12px;color:var(--mut);margin:18px 0}
@media(max-width:720px){main{padding:10px}.head,.body{padding:11px}.cols{grid-template-columns:1fr}.stats div{min-width:84px}.door{align-items:start}.world{min-width:640px}}
</style><main>
<header><div class="eyebrow">ORI / THREAD ATLAS / 地下路网</div><h1>缀 · 地下针路</h1><p class="mut">连通的洞室与竖井，从真实可通行格、碰撞和传送坐标生成。点击洞室查看内部；沿门追踪到下一张地图。</p><div class="stats" id="stats"></div></header>
<section><div class="head"><h2>战役全图</h2><p class="mut">洞室位置来自世界布局；连线从实际门锚点出发。世界图表示连接关系，线长不是走路距离。</p><div class="controls"><input id="search" type="search" placeholder="搜房间、章节或村庄" aria-label="搜索"><select id="chapter" aria-label="限定章节"></select><label><input type="checkbox" id="links" checked> 门路连线</label><label><input type="checkbox" id="minor" checked> 支路</label><button id="zoomWorld" aria-pressed="false">放大总图</button></div><div class="legend"><span><i class="dot" style="background:#89bea7"></i>可通行轮廓</span><span><i class="dot" style="background:#f4ce91"></i>主路线</span><span><i class="dot" style="background:#73c8d4"></i>分支／捷径</span><span><i class="dot" style="background:#ec9e8f"></i>选中房间／门</span></div></div><div class="canvas" tabindex="0" aria-label="世界图可横向滚动"><svg id="world" class="world" role="group" aria-label="战役洞室与传送线路"></svg></div><div class="body pills" id="results"></div></section>
<section id="detail"><div class="head"><div class="eyebrow" id="serial"></div><h2 id="title"></h2><p class="mut" id="caption"></p><div class="controls"><label><input type="checkbox" id="grid"> 格网</label><label><input type="checkbox" id="rungs" checked> 单向踏点</label><label><input type="checkbox" id="probe"> 可达路径示例</label><label><input type="checkbox" id="landmarks" checked> 侧厅与捷径</label><label><input type="checkbox" id="barOpen"> 示意开启捷径</label><button id="zoomRoom" aria-pressed="false">放大剖面</button><button id="back">返回来路</button></div></div><div class="canvas" tabindex="0"><svg id="terrain" class="terrain" role="group" aria-label="实体碰撞和门坐标"></svg></div><div class="body cols"><div><h3>通行门与抵达位置</h3><div id="doors"></div></div><div><h3>房间数据</h3><div id="geometry"></div></div></div></section>
<footer>数据源 <code>levels/campaign_atlas.json</code> · <code id="rev"></code> · 另读取 <code>levels/thread.json</code> 与 <code>levels/villages.json</code>。本图无网络依赖，不是游戏画面；不显示动态敌人、临时踏线和实时机关状态。</footer></main>
<script>const D=/*DATA*/;
const $=s=>document.getElementById(s),NS='http://www.w3.org/2000/svg';
function el(p,n,a={},t){let e=document.createElementNS(NS,n);for(let [k,v] of Object.entries(a))e.setAttribute(k,v);if(t!==undefined)e.textContent=t;p.append(e);return e;}
const R=D.rooms,by=new Map(R.map(r=>[r.id,r])),V=D.villages.map(v=>({...v,id:'v:'+v.id,village:true})),av=new Map([...R,...V].map(r=>[r.id,r]));
const chapter=r=>r.village?r.zone:(r.zone??Math.floor(r.id/4));const reg=r=>D.regions[chapter(r)];
const pad=n=>String(n).padStart(2,'0'), getcolor=r=>'#'+(reg(r)?.palette?.[0]??'8ce6cb');
const fmt=n=>Math.round(n*100)/100,xy=(p)=>p?'('+fmt(p[0])+', '+fmt(p[1])+') px':'—';
let active=R[0],arrival=null,selectedSlot=null,history=[];
function bounds(r){let g=r.geometry;return [g.origin[0],g.origin[1],g.cell[0]*r.grid[0].length,g.cell[1]*r.grid.length];}
function pathAir(r){const [ox,oy]=r.geometry.origin,[w,h]=r.geometry.cell;let s='';
 for(let i=0;i<r.grid.length;i++)for(let j=0;j<r.grid[i].length;){if(r.grid[i][j]!== '#'){j++;continue;}let k=j+1;while(r.grid[i][k]==='#')k++;s+='M'+(ox+j*w)+' '+(oy+i*h)+'h'+((k-j)*w)+'v'+h+'h-'+((k-j)*w)+'Z';j=k;}
 return s;}
const shapes=new Map(R.map(r=>[r.id,pathAir(r)]));
function outline(r){const [x,y]=r.geometry.origin,[w,h]=r.geometry.cell;let p='';
 for(let i=0;i<r.grid.length;i++)for(let j=0;j<r.grid[i].length;j++){if(r.grid[i][j]!=='#')continue;
 let a=x+j*w,b=y+i*h;if(r.grid[i-1]?.[j]!=='#')p+='M'+a+' '+b+'h'+w;if(r.grid[i+1]?.[j]!=='#')p+='M'+a+' '+(b+h)+'h'+w;
 if(r.grid[i][j-1]!=='#')p+='M'+a+' '+b+'v'+h;if(r.grid[i][j+1]!=='#')p+='M'+(a+w)+' '+b+'v'+h;}return p;
}
const edges=new Map(R.map(r=>[r.id,outline(r)]));
function arrivalOf(d){let r=by.get(d.to);if(!r)return null;
 const e=d.entry, A=r.entries??r.arrivals??{};
 if(Array.isArray(A[e]))return A[e];
 if(typeof e==='string'&&Array.isArray(r.anchors[e]))return r.anchors[e];
 const slot=r.doors[Number(e)-10]?.slot; if(slot && r.anchors[slot]){const p=r.anchors[slot];return [p[0],p[1]-1];}
 const reciprocal=r.doors.find(k=>k.to===active.id && (k.slot===e||k.entry===d.slot));
 if(reciprocal)return r.anchors[reciprocal.slot];
 return null;}
const gate={open:'常开',knots:'两枚丝结',seals:'两枚金印',trial:'完成试炼',boss:'击败首领',won:'已击败本章首领',unlocked:'先解锁目标章节',region:'解锁相连章节',ribbon_seals:'本章绣片及金印（或首领胜利）',ending:'终章演出'};
function name(r){return r?.name??'终章演出';}
function show(r,from=null,scroll=true){if(!r)return;if(r!==active)history.push([active,arrival]);active=r;arrival=from;selectedSlot=null;draw();if(scroll)$('detail').scrollIntoView({block:'start'});}
function walk(d){if(!by.has(d.to))return;show(by.get(d.to),{from:active.name,point:arrivalOf(d),entry:d.entry});}
function clickable(e,label,f){e.setAttribute('role','button');e.setAttribute('tabindex','0');e.setAttribute('aria-label',label);e.addEventListener('click',f);e.addEventListener('keydown',v=>{if(v.key==='Enter'||v.key===' '){v.preventDefault();f();}});}
function shown(r){const z=$('chapter').value,q=$('search').value.trim().toLowerCase();return (z==='' || chapter(r)===Number(z))&&(!q||[r.id,r.name,reg(r)?.name].join(' ').toLowerCase().includes(q));}
function scalePos(r){let [x,y]=r.world;return [x-r.geometry.origin[0],y-r.geometry.origin[1]];}
function world(){let svg=$('world');svg.replaceChildren();let rr=R.filter(shown),vv=V.filter(shown);if(!rr.length&&!vv.length){$('results').replaceChildren();svg.setAttribute('viewBox','0 0 700 180');el(svg,'text',{x:25,y:60,fill:'#b2c4c2'},'无匹配地图');return;}
 let used=new Set(rr.map(r=>r.id)),px=[];for(let r of rr){let [x,y]=scalePos(r),[ox,oy,w,h]=bounds(r);px.push([x+ox,y+oy,x+ox+w,y+oy+h]);}
 const villagePos=vv.map(v=>{const room=R.find(r=>chapter(r)===v.zone&&r.id%4===v.room),a=room?.anchors?.village, b=room?scalePos(room):[0,0];let p=a?[b[0]+a[0],b[1]+a[1]]:null;
 return {v,room,p};});
 if(!px.length)px=[[0,0,700,400]];
 let x0=Math.min(...px.map(a=>a[0])),y0=Math.min(...px.map(a=>a[1])),x1=Math.max(...px.map(a=>a[2])),y1=Math.max(...px.map(a=>a[3]));
 let vBase=x0-950;villagePos.forEach((q,i)=>{q.wx=vBase;q.wy=q.p?q.p[1]-125:y0+i*300;});if(villagePos.length)x0=vBase-40;
 let w=x1-x0,h=y1-y0,margin=Math.max(42,w/70,h/60);
 svg.setAttribute('viewBox',[x0-margin,y0-margin,w+margin*2,h+margin*2].join(' '));
 let edge=el(svg,'g'),titles=el(svg,'g'),sw=Math.max(2,w/1100);
 if($('links').checked)for(let r of rr)for(let d of r.doors){
   if(!used.has(d.to))continue;let target=by.get(d.to),branch=d.slot==='fork'||d.slot==='gallery'||d.slot==='roof'||d.slot.startsWith('seam')||d.kind==='shortcut';
   if(branch&&!$('minor').checked)continue;
   let p=r.anchors[d.slot],a=scalePos(r),b=scalePos(target),end=target.doors.find(k=>k.to===r.id),q=(typeof d.entry==='string'?target.anchors[d.entry]:target.anchors[target.doors[Number(d.entry)-10]?.slot])||(end?target.anchors[end.slot]:null);if(!q)continue;
   let sx=a[0]+p[0],sy=a[1]+p[1],dx=b[0]+q[0],dy=b[1]+q[1],mid=(sx+dx)/2;
   let curve=el(edge,'path',{d:'M'+sx+' '+sy+'C'+mid+' '+sy+' '+mid+' '+dy+' '+dx+' '+dy,fill:'none',stroke:branch?'#85ced2':'#edc590','stroke-width':sw,'stroke-opacity':.74,'stroke-dasharray':branch?(sw*2)+' '+sw:'none'});
   el(curve,'title',{},r.name+' → '+target.name+' ['+d.slot+']');
 }
 for(let r of rr){let [x,y]=scalePos(r),[ox,oy,w0,h0]=bounds(r);let g=el(svg,'g',{transform:'translate('+x+' '+y+')',class:'node '+(r===active?'chosen':'')});
   el(g,'path',{d:shapes.get(r.id),class:'air',fill:getcolor(r),'fill-opacity':r===active?.90:.57,'stroke-linejoin':'round'});
   el(g,'path',{d:edges.get(r.id),class:'rim',fill:'none',stroke:getcolor(r),'stroke-width':sw*.68,opacity:.68,'stroke-linejoin':'round','pointer-events':'none'});el(g,'title',{},r.name+' · '+reg(r).name);clickable(g,r.name,()=>show(r));
   let f=Math.max(26,Math.min(205,Math.floor(w/132)));el(titles,'text',{x:x+ox+w0/2,y:y+oy+h0+f*.88,'font-size':f,fill:'#edf3e7','text-anchor':'middle',class:'marker','pointer-events':'none'},r.name);
 }
 for(const q of villagePos){let {v,p,wx,wy,room}=q;
  if($('links').checked&&$('minor').checked)for(let dst of villageRooms(v)){const a=dst?.anchors?.village;if(!a||!used.has(dst.id))continue;const o=scalePos(dst),p=[o[0]+a[0],o[1]+a[1]];let f=el(edge,'path',{d:'M'+(wx+475)+' '+(wy+88)+'L'+p.join(' '),stroke:'#8fcaa9','stroke-width':sw,'stroke-dasharray':(sw*2)+' '+sw,fill:'none'});el(f,'title',{},v.name+' ↔ '+dst.name);}
  const h0=v.ground.map(([x,y])=>[x*.66,(y-164)*1.8+45]);const ps=h0.map(a=>a.join(',')).join(' '),g=el(svg,'g',{transform:'translate('+wx+' '+wy+')',class:'node'});
  el(g,'polygon',{points:ps+' '+(v.width*.66)+',95 0,95',fill:'#437b66',stroke:'#8ac9a7','stroke-width':sw});
  el(g,'text',{x:v.width*.33,y:28,'text-anchor':'middle','font-size':Math.max(32,w/140),fill:'#caecd6',class:'marker'},v.name);clickable(g,v.name,()=>show(v));
 }
 svg.append(titles);
 const buttons=$('results');buttons.replaceChildren();
 for(const r of [...rr,...vv]){const b=document.createElement('button');b.type='button';b.className='pill';b.textContent=(r.village?'村庄 / ':'')+pad(chapter(r)+1)+' '+r.name;b.onclick=()=>show(r);buttons.append(b);}
}
function vy(v,x){for(let i=1;i<v.ground.length;i++){let [a,b]=v.ground[i-1],[c,d]=v.ground[i];if(x<=c)return b+(d-b)*(x-a)/(c-a);}return v.ground.at(-1)[1];}
function villageRooms(v){return [by.get(v.zone*4+v.room),by.get(v.zone*4+v.east_gate?.room)];}
function warp(r){const key=D.mechanisms?.[chapter(r)]?.[0];if(key!=='sand'&&key!=='mirror')return null;const a=r.stations?.[0],b=key==='mirror'?r.mirror:r.stations?.[1];return a&&b?{a,b,label:key==='mirror'?'双镜换位':'双沙眼传送'}:null;}
function terrain(r){
 let s=$('terrain');s.replaceChildren();let showGrid=$('grid').checked, showRungs=$('rungs').checked;
 if(r.village){let w=r.width,g=r.ground,arr=g.map(x=>x.join(',')).join(' ');s.setAttribute('viewBox','-26 68 '+(w+52)+' 180');el(s,'polygon',{points:arr+' '+w+',244 0,244',fill:'#285347'});el(s,'polyline',{points:arr,fill:'none',stroke:'#94dbc3','stroke-width':3});g.forEach(p=>el(s,'text',{x:p[0],y:p[1]+21,class:'axis','text-anchor':'middle'},xy(p)));for(const n of r.npcs){let y=175;for(let i=1;i<g.length;i++)if(n.x<=g[i][0]){y=g[i-1][1]+(g[i][1]-g[i-1][1])*(n.x-g[i-1][0])/(g[i][0]-g[i-1][0]);break;}el(s,'circle',{cx:n.x,cy:y-17,r:8,fill:'#ecd8a0'});el(s,'text',{x:n.x,y:y-30,'text-anchor':'middle',fill:'#e8f3dd',class:'marker'},n.name);}for(let [i,x] of [r.entry_x,r.east_gate?.x].entries()){if(x==null)continue;let y=vy(r,x);el(s,'circle',{cx:x,cy:y-9,r:7,fill:'#f3bd86'});el(s,'text',{x,y:y-27,'text-anchor':'middle',fill:'#f9e0b7',class:'marker'},i?'东门':'西门');}if(arrival?.point){let [ax,ay]=arrival.point;el(s,'circle',{cx:ax,cy:ay,r:8,fill:'#f8d799',stroke:'#172a38','stroke-width':2});el(s,'text',{x:ax,y:ay+38,'text-anchor':'middle',fill:'#f8d799',class:'marker'},'入场 '+xy(arrival.point));}return;}
 const geo=r.geometry,[x,y,w,h]=bounds(r),[cw,ch]=geo.cell,c=getcolor(r);s.setAttribute('viewBox',[x-30,y-32,w+60,h+66].join(' '));
 el(s,'rect',{x,y,width:w,height:h,fill:'#29333f'});el(s,'path',{d:shapes.get(r.id),fill:c,'fill-opacity':.28,class:'cell'});
 for(let [u,v,a,b] of geo.solids)el(s,'rect',{x:u,y:v,width:a,height:b,fill:'#203442',stroke:'#385565','stroke-width':2,class:'cell'});
 if(showGrid){for(let u=x;u<=x+w;u+=cw)el(s,'line',{x1:u,y1:y,x2:u,y2:y+h,stroke:'#90aeb7','stroke-opacity':.23});for(let v=y;v<=y+h;v+=ch)el(s,'line',{x1:x,y1:v,x2:x+w,y2:v,stroke:'#90aeb7','stroke-opacity':.23});}
 if($('probe').checked){for(let [i,route] of (geo.probe||[]).entries())el(s,'polyline',{points:route.map(([col,row])=>(x+(col+.5)*cw)+','+(y+(row+.5)*ch)).join(' '),fill:'none',stroke:i?'#e9a2a0':'#f4d296','stroke-width':4,'stroke-dasharray':'9 7','pointer-events':'none'});}
 if(showRungs)for(let [u,v,a,b] of geo.rungs)el(s,'rect',{x:u,y:v,width:a,height:b,fill:'#87dbc6',class:'cell'});
 if($('landmarks').checked){
 const at=geo.atrium;if(at?.top&&at?.bed){let [col,row]=at.top,h0=(at.bed[1]-row+1)*ch,u=x+col*cw,v=y+row*ch;
  el(s,'rect',{x:u+5,y:v+5,width:cw-10,height:h0-10,fill:'#c0ade812',stroke:'#c8b7ea','stroke-width':3,'stroke-dasharray':'9 8'});
  el(s,'text',{x:u+cw/2,y:v+24,'text-anchor':'middle',fill:'#dacaf0',class:'marker'},'通高侧厅');
 }
 const sh=geo.shortcut;if(sh?.wall){let [a,b,c,d]=sh.wall,[u,v]=sh.lever,op=$('barOpen').checked;
  el(s,'rect',{x:a,y:b,width:c,height:d,fill:op?'#142b31':'#ed9c83',stroke:op?'#83d1b2':'#ffc3a5','stroke-width':3,'stroke-dasharray':op?'6 5':'none'});
  el(s,'line',{x1:a+c/2,y1:b+d/2,x2:u,y2:v-17,stroke:'#f4cc7f','stroke-width':2,'stroke-dasharray':'5 5'});
  el(s,'circle',{cx:u,cy:v-17,r:8,fill:'#f0d18f',stroke:'#2c3741','stroke-width':3});
  el(s,'text',{x:u+12,y:v-27,fill:'#fde0ae',class:'marker'},'远侧杠杆');
  el(s,'text',{x:a+c/2,y:b-9,'text-anchor':'middle',fill:op?'#9adfbe':'#ffc3a5',class:'marker'},op?'捷径已打开（示意）':'初始锁闭');
 }
}
const tp=warp(r);if(tp&&$('landmarks').checked){
 el(s,'line',{x1:tp.a[0],y1:tp.a[1]-14,x2:tp.b[0],y2:tp.b[1]-14,stroke:'#cbb3ec','stroke-width':3,'stroke-dasharray':'7 8'});
 for(let [i,p] of [tp.a,tp.b].entries()){el(s,'circle',{cx:p[0],cy:p[1]-14,r:11,fill:'#342f52',stroke:'#d8bdf1','stroke-width':3});el(s,'text',{x:p[0],y:p[1]-35,'text-anchor':'middle',fill:'#dbc3e9',class:'marker'},(i?'乙':'甲')+' '+tp.label);}
}
let shownSlots=new Set(r.doors.map(d=>d.slot));for(let slot of shownSlots){let [u,v]=r.anchors[slot],on=selectedSlot===slot,gr=el(s,'g',{class:'node'});el(gr,'path',{d:'M'+(u-10)+' '+v+'v-24l10 -10 10 10v24',fill:'#212836',stroke:on?'#fff4bd':'#ffad9d','stroke-width':on?5:3});el(gr,'text',{x:u,y:v-39,'text-anchor':'middle',fill:'#ffeece',class:'marker'},slot);clickable(gr,slot+' '+xy([u,v]),()=>{selectedSlot=slot;terrain(r);if(document.getElementById('door-'+slot))document.getElementById('door-'+slot).scrollIntoView({block:'nearest'});});}
 if(arrival?.point){let [u,v]=arrival.point;el(s,'circle',{cx:u,cy:v,r:10,fill:'#ffe095',stroke:'#16222a','stroke-width':3});el(s,'text',{x:u+17,y:v+13,fill:'#ffdf91',class:'marker'},'抵达 '+xy(arrival.point));}
 for(let i=0;i<=w;i+=cw*2)el(s,'text',{x:x+i,y:y+h+22,class:'axis','text-anchor':'middle'},x+i);
 for(let i=0;i<=h;i+=ch*2)el(s,'text',{x:x-6,y:y+i,class:'axis','text-anchor':'end'},y+i);
}
function div(text,cls){let e=document.createElement('div');e.textContent=text;if(cls)e.className=cls;return e;}
function draw(){world();let r=active;$('serial').textContent=(r.village?'村庄':'第 '+pad(chapter(r)+1)+' 章 · #'+pad(r.id+1))+' / '+reg(r).name;$('title').textContent=r.name;$('caption').textContent=arrival?('来路：'+arrival.from+' → '+r.name+(arrival.point?' · '+xy(arrival.point):'')):'坐标为游戏像素，X 向右、Y 向下。门锚点在地表，进入时角色生成在锚点上方 1 px。';
 terrain(r);const list=$('doors'),g=$('geometry');list.replaceChildren();g.replaceChildren();
 if(r.village){
 let west=r.entry_x,east=r.east_gate?.x;
 list.append(div('地图 M → 访村：出生 '+xy([west,vy(r,west)])+'。从地图进入，任一出口都返回入村前的精确位置；右上角「归途」也返回原地。','note'));
 for(let [side,room] of villageRooms(r).entries()){
  if(!room)continue;let x=side?east:west,p=room.anchors.village||null,landing=p?[p[0],p[1]-1]:null;
  let ln=div('','door');ln.append(div((side?'东':'西')+'门 '+xy([x,vy(r,x)])+' ↔ '+room.name+(landing?' · 出村落点 '+xy(landing):'')));
  let b=document.createElement('button');b.textContent='追踪 '+room.name;b.onclick=()=>show(room,{from:r.name,point:landing});ln.append(b);list.append(ln);
 }
 g.append(div('非战斗连续坡道 · '+r.width+' px · '+r.npcs.length+' 位村民','note'));
 g.append(div('西路牌入村后，可原路返回；本章已有丝结进度、绣片或首领胜利时可穿过东门。由东路牌入村则可直接穿过西门。跨村不直接互通。','mut'));return;
 }
 for(let d of r.doors){let line=div('','door');line.id='door-'+d.slot;let info=div('');let head=document.createElement('strong');head.textContent=d.slot+' '+xy(r.anchors[d.slot])+' → '+name(by.get(d.to));info.append(head);
 let small=document.createElement('small'),dest=arrivalOf(d);small.textContent='条件：'+(gate[d.gate]??d.gate??'常开')+' · '+(dest?'抵达 '+xy(dest):by.has(d.to)?'入口编号 '+d.entry:'原房间播放终章');info.append(small);line.append(info);
 if(by.has(d.to)){let b=document.createElement('button');b.textContent='追踪落点';b.onclick=()=>walk(d);line.append(b);}list.append(line);}
 const tp=warp(r);if(tp){let [a,b]=[tp.a,tp.b];list.append(div('同房 '+tp.label+'：甲 '+xy(a)+' → '+xy([b[0],b[1]-2])+'；乙 '+xy(b)+' → '+xy([a[0],a[1]-2])+'。落地停步触发，不换房。','note'));}
 let [x,y,w,h]=bounds(r);g.append(div(w+' × '+h+' px · 地表原点 '+xy([x,y]),'note'),div(r.geometry.solids.length+' 实体块 · '+r.geometry.rungs.length+' 单向踏点 · '+r.geometry.shafts.length+' 竖井格','note'));
 if(r.geometry.atrium?.top)g.append(div('双层通高侧厅：外沿断台可经相邻升降竖井接入，不是整条平地。','note'));
 if(r.geometry.shortcut?.wall)g.append(div('捷径杠初始有碰撞；先绕远路到杠杆 '+xy(r.geometry.shortcut.lever)+'，在地面靠近约 20px 即打开并记录。图中「示意开启」只改变显示。','note'));
 let v=V.find(v=>chapter(v)===chapter(r)&&(v.room===r.id%4||v.east_gate?.room===r.id%4));if(v){let b=document.createElement('button'),sx=v.room===r.id%4?v.entry_x:v.east_gate.x,sp=[sx,vy(v,sx)];b.textContent='路牌 '+xy(r.anchors.village)+' → '+v.name+' '+xy(sp);b.onclick=()=>show(v,{from:r.name,point:sp});g.append(b);}
 const wp=r.anchors.west; if(wp)g.append(div('地图 M 回访／试炼／再战或新开局（进入对应房间）：默认西门内 '+xy([wp[0]+22,wp[1]-1])+'。','note'));
 g.append(div('深色实体为碰撞岩层，亮色区域为可通行空间；青色短线是单向踏点。侧门靠近并朝外推方向键；高处／支路门需要落地停步约 0.64 秒。','mut'));
}
$('chapter').add(new Option('全部章节',''));D.regions.forEach((r,i)=>$('chapter').add(new Option(pad(i+1)+' '+r.name,i)));
for(let id of ['chapter','links','minor'])$(id).addEventListener('change',world);$('search').addEventListener('input',world);
for(let id of ['grid','rungs','probe','landmarks','barOpen'])$(id).addEventListener('change',()=>terrain(active));$('back').onclick=()=>{if(history.length){[active,arrival]=history.pop();selectedSlot=null;draw();}};
for(let [id,target] of [['zoomWorld','world'],['zoomRoom','terrain']])$(id).onclick=()=>$(id).setAttribute('aria-pressed',$(target).classList.toggle('zoom'));
for(let [n,label] of [[12,'章节'],[R.length,'洞室'],[V.length,'村庄'],[R.reduce((n,r)=>n+r.doors.length,0),'方向门'],[R.reduce((n,r)=>n+r.geometry.shafts.length,0) ,'竖井格']]){let d=div('');let b=document.createElement('b');b.textContent=n;d.append(b,document.createTextNode(label));$('stats').append(d);}
$('rev').textContent=D.source;draw();
</script></html>'''

if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root', type=Path, default=ROOT)
    p.add_argument('--output', type=Path)
    p.add_argument('--check', action='store_true')
    a = p.parse_args()
    target = a.output or a.root / 'docs/campaign-atlas.html'
    html = build(a.root)
    if a.check:
        if target.read_text(encoding='utf8') != html:
            raise SystemExit('Atlas output is stale')
    else:
        target.write_text(html, encoding='utf8')
    print(target.name, len(html.encode('utf8')), 'bytes')
