"""Build an offline, self-contained Chinese QA viewer from actual Godot captures.

Usage: python tools/preview_foe_score.py --before PATH --after PATH --out PATH
Each directory comes from tools/capture_foe_score.gd. Old capture uses the old
enemy art on the same battle code; this is *not* a game build or an art mockup.
"""
import argparse,base64,html,json,wave,struct
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def url(path,t):
 return 'data:'+t+';base64,'+base64.b64encode(path.read_bytes()).decode('ascii')
def main():
 p=argparse.ArgumentParser()
 for key in ['before','after','out']:p.add_argument('--'+key,type=Path,required=True)
 opt=p.parse_args(); opt.out.mkdir(parents=True,exist_ok=True)
 regions=json.loads((ROOT/'levels/thread.json').read_text(encoding='utf8'))
 charts=json.loads((ROOT/'levels/foe_scores.json').read_text(encoding='utf8'))
 views={};portrait={}; cues={}
 for z in [0,2,9]:
  views[z]={}
  for state in ('tell','impact','rest'):
   views[z][state]=[url(d/('z%02d-%s.png'%(z,state)),'image/png') for d in [opt.before,opt.after]]
 for z,r in enumerate(regions):
  portrait[z]=[url(ROOT/('art/thread/'+name+'_%02d.png'%z),'image/png') for name in ['mob0','mob1','mob2','lords']]
 audio=ROOT/'assets/audio/thread'; pcm=bytearray()
 for name in ['draw','chime','rush','vault','weight','ground','weave','arc']:
  file=audio/('foe_'+name+'.wav');cues[name]=url(file,'audio/wav')
  with wave.open(str(file),'rb') as w:
   assert (w.getnchannels(),w.getsampwidth(),w.getframerate())==(1,2,22050)
   pcm+=w.readframes(w.getnframes())+b'\0'*round(.27*22050)*2
 with wave.open(str(opt.out/'Iori-怪物音效试听.wav'),'wb') as w:
  w.setparams((1,2,22050,len(pcm)//2,'NONE','not compressed'));w.writeframes(pcm)
 legacy=[url(ROOT/file,'image/png') for file in ['art/enemies/frames/mossling_idle_0.png','art/enemies/frames/lanternbug_idle_0.png','art/enemies/frames/stonepaw_idle_0.png','art/boss/frames/warden_idle_0.png']]
 data={'legacy':legacy,'views':views,'portraits':portrait,'regions':[{'name':r['name'],'boss':r['boss'],'mobs':r['mobs']} for r in regions],'charts':charts,'cues':cues}
 js=json.dumps(data,ensure_ascii=False,separators=(',',':')).replace('</','<\\/')
 page=PAGE.replace('/*DATA*/',js)
 (opt.out/'Iori-怪物重绘与首领连段.html').write_text(page,encoding='utf8')

PAGE="""<!doctype html><html lang="zh"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Iori · 敌相与战斗节拍</title>
<style>
:root{color-scheme:dark;--paper:#efdfbd;--ink:#171820;--rose:#dc7477;--rule:#47404a}*{box-sizing:border-box}body{margin:0;background:#111219;color:var(--paper);font:15px/1.6 system-ui,"Microsoft YaHei",sans-serif}main{max-width:1160px;margin:auto;padding:40px 4.5vw 70px}header{padding:20px 0 30px;border-bottom:1px solid var(--rule)}.eyebrow{letter-spacing:.16em;color:var(--rose);font-size:12px;text-transform:uppercase}h1{font-size:clamp(34px,6vw,74px);margin:10px 0 5px;font-weight:770;letter-spacing:-.05em}h2{font-size:25px;margin:0 0 6px}p{color:#bbb2b2;margin:4px 0 10px;max-width:78ch}section{padding:30px 0;border-bottom:1px solid var(--rule)}.kit{display:flex;gap:8px;flex-wrap:wrap;margin:14px 0}button,select{border:1px solid #60535c;border-radius:5px;background:#202029;color:var(--paper);padding:7px 11px;min-height:40px;font:inherit;cursor:pointer}button[aria-pressed=true]{color:#1d151d;background:#e2bf91;border-color:#e2bf91;font-weight:700}button:focus-visible,select:focus-visible{outline:2px solid #ffb8a5;outline-offset:2px}.imagebox{margin:12px 0;background:#191921;border:1px solid var(--rule)}.imagebox img{display:block;width:100%;height:auto;image-rendering:pixelated}figcaption{padding:10px 15px;color:#e7cba7}.roster{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px}.roster article{border:1px solid var(--rule);background:var(--ink);padding:12px}.roster h3{font-size:15px;color:#eda9a3;margin:0 0 8px}.creatures{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:3px}.creatures figure{margin:0;min-width:0}.creatures div{height:90px;display:flex;align-items:flex-end;justify-content:center;background:linear-gradient(transparent,#32303a)}.creatures img{image-rendering:pixelated;max-width:100%;max-height:86px;object-fit:contain}.creatures small{display:block;text-align:center;font-size:11px;color:#fcdec1}table{border-collapse:collapse;width:100%}th,td{text-align:left;vertical-align:top;padding:8px;border-bottom:1px solid var(--rule)}th{color:#d89993;font-size:13px}.foot{color:#958c96;margin-top:20px}audio{display:block;width:min(100%,440px)}@media(max-width:850px){.roster{grid-template-columns:repeat(2,minmax(0,1fr))}}@media(max-width:560px){main{padding:18px 4vw 40px}.roster{grid-template-columns:1fr}h2{font-size:21px}th,td{padding:5px}}@media(prefers-reduced-motion:reduce){*{scroll-behavior:auto}}
</style><main><header><span class="eyebrow">Iori / encounter study · 本地开发版</span><h1>敌相与战斗节拍</h1><p>主角、怪物与首领在同一格像素里。用实机场景看改画，再逐章查首领的分支。无需联网，声音不会自动播放。</p></header>
<section><h2>01 · 同机位换画</h2><p>三个章节，普通怪在左，Iori 居中，首领在右。旧图为本分支首轮（旧怪物素材、初版预警）；新图为最终重绘和收紧的命中提示。两者均非线上截图。为便于对照，固定机位与动作拍点，不是实际对局录像。</p>
<div class="kit"><select id="zone" aria-label="实机章节"></select><select id="state" aria-label="动作时相"><option value="tell">蓄势 / 预警</option><option value="impact">出手 / 跟随</option><option value="rest">收势 / 反击窗口</option></select><button id="old">旧怪物图</button><button id="new">重绘图</button></div><figure class="imagebox"><img id="shot" width="960" height="540" alt="章节中的普通怪、Iori 和首领"><figcaption id="caption"></figcaption></figure></section>
<section><h2>02 · 逐章连段</h2><p>在动作结束后读取一次距离、玩家是否在空中，以及上次近战是接触、闪开还是挥空。瞄准一旦锁定就不再追踪。首领第一阶段最多连两招，二、三阶段最多三招；随后强制收势。阶段大招两次发动至少相隔 8.2 秒。</p><div class="kit"><select id="tree" aria-label="选择首领"></select></div><p id="entry"></p><table><thead><tr><th>节点</th><th>动作</th><th>优先条件 → 下一节点</th></tr></thead><tbody id="rows"></tbody></table></section>
<section><h2>03 · 全部 52 位敌人</h2><p>36 种战役普通怪、12 位章节首领，另有 4 种旧关卡敌人。下列为开发包实际待机素材，卡片中缩放仅供观察造型。实际世界比例见上面的同机位截图。</p><div id="roster" class="roster"></div></section>
<section><h2>04 · 听音认招</h2><p>原创单声道 PCM。预备提示与释放音色分离；关闭声音时，轮廓、方向和读条仍然完整。点击音色可试听。</p><div class="kit" id="sounds"></div><audio id="audio" controls preload="none"></audio></section>
<div class="foot">开发预览，不写玩家存档；不代表已推送或部署。</div></main><script>
const D=/*DATA*/, el=id=>document.getElementById(id), opt=(sel,val,t)=>sel.add(new Option(t,val)), rules={near:'近身',close:'近身',far:'远距',air:'高于首领',evaded:'接触但被闪避或免伤',touched:'实际造成伤害',miss:'挥空或未确认命中','*':'否则'}, names={rake:'回身扫',vault:'弧跃',brace:'守势突进',glide:'低空掠袭',突:'穿阵',扫:'横斩',波:'地波',闪:'背袭',震:'裂地',种:'荆种',跃:'坠击',扇:'扇射',环:'星环',雨:'落雨',吸:'牵引',绝:'章节秘技'};
let current=1;function label(z){return String(z+1).padStart(2,'0')+' · '+D.regions[z].name+' / '+D.regions[z].boss}
[0,2,9].forEach(z=>opt(el('zone'),z,label(z))); D.regions.forEach((r,z)=>opt(el('tree'),z,label(z)));
function refresh(){const z=Number(el('zone').value),st=el('state').value; el('shot').src=D.views[z][st][current];el('caption').textContent=(current?'重绘':'旧图')+' · '+label(z)+' · '+el('state').selectedOptions[0].textContent;el('old').setAttribute('aria-pressed',!current);el('new').setAttribute('aria-pressed',!!current)}
el('old').onclick=()=>{current=0;refresh()};el('new').onclick=()=>{current=1;refresh()};el('zone').onchange=el('state').onchange=refresh;refresh();
function edge(e){return (rules[e[0]]||e[0])+' → '+e[1]}function tree(){const c=D.charts[+el('tree').value];el('entry').textContent='起手：'+c.entry.map(edge).join('；')+'。S = 阶段秘技入口；若招式刚用过，有其他适用分支时优先换招。';el('rows').replaceChildren();for(const [id,n] of Object.entries(c.nodes)){const tr=document.createElement('tr');[id,names[n.move]||n.move,n.edges.map(edge).join('；')].forEach(t=>{const td=document.createElement('td');td.textContent=t;tr.append(td)});el('rows').append(tr)}}el('tree').onchange=tree;tree();
D.regions.forEach((r,z)=>{const a=document.createElement('article'),h=document.createElement('h3'),g=document.createElement('div');h.textContent=String(z+1).padStart(2,'0')+' / '+r.name;g.className='creatures';[...r.mobs,r.boss].forEach((n,i)=>{const f=document.createElement('figure'),d=document.createElement('div'),img=new Image(),lab=document.createElement('small');img.src=D.portraits[z][i];img.alt=n;lab.textContent=n;d.append(img);f.append(d,lab);g.append(f)});a.append(h,g);el('roster').append(a)});
{const a=document.createElement('article'),h=document.createElement('h3'),g=document.createElement('div');h.textContent='旧关卡 / Greybox';g.className='creatures';D.legacy.forEach((src,i)=>{const f=document.createElement('figure'),d=document.createElement('div'),img=new Image(),lab=document.createElement('small');img.src=src;img.alt=lab.textContent=['苔团','灯笼虫','石守','守门人'][i];d.append(img);f.append(d,lab);g.append(f)});a.append(h,g);el('roster').append(a)}
for(const [key,n] of Object.entries({draw:'起手 · 绷弦',chime:'秘技 · 钟音',rush:'突进 · 破风',vault:'弧跃 · 起落',weight:'重击 · 压落',ground:'地面 · 碎石',weave:'术式 · 织鸣',arc:'横扫 · 划弦'})){const b=document.createElement('button');b.textContent=n;b.onclick=()=>{el('audio').src=D.cues[key];el('audio').play().catch(()=>{})};el('sounds').append(b)}
</script></html>"""
if __name__=='__main__':main()
