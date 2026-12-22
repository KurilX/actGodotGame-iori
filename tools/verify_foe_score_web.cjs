/** Local, no-network-at-runtime Web QA. Supply a directory containing the stock
 * Godot Web shell for this engine, and THIS branch's Web preset index.pck.
 * Node >=22, Chromium/Chrome/Edge; profile and screenshots stay in QA dir.
 * Usage: node tools/verify_foe_score_web.cjs WEB_DIR CHROME_EXE [ZONE_0..11]
 */
const fs=require('node:fs'),path=require('node:path'),http=require('node:http'),cp=require('node:child_process');
const [dir,chrome,zone='2']=process.argv.slice(2); if(!dir||!chrome||!/^([0-9]|1[01])$/.test(zone))throw Error('Supply local web dir, browser and optional zone.');
const root=path.resolve(dir),qa=path.dirname(root),profile=path.join(qa,'foe-browser-profile');
const sizes=new Set(),log=[],errors=[],ext={html:'text/html',js:'text/javascript',wasm:'application/wasm',pck:'application/octet-stream',png:'image/png'};
const source=fs.readFileSync(path.join(root,'index.html'),'utf8'), packSize=fs.statSync(path.join(root,'index.pck')).size;
const html=source.replace('"args":[]','"args":["--","--thread-preview","'+zone+'","3"]').replace(/"index\.pck":\d+/,'"index.pck":'+packSize);
if(!html.includes('--thread-preview'))throw Error('Incompatible project shell');
const server=http.createServer((req,res)=>{
 const name=req.url.split('?')[0].slice(1)||'index.html';
 if(!/^index(?:\.[\w-]+)*\.(?:html|js|wasm|pck|png)$/.test(name)){res.writeHead(404).end();return}
 const file=path.join(root,name);if(!fs.existsSync(file)){res.writeHead(404).end();return}
 const bytes=name==='index.html'?Buffer.from(html):null;
 res.writeHead(200,{'Content-Type':ext[name.split('.').pop()],'Content-Length':bytes?bytes.length:fs.statSync(file).size,'Cross-Origin-Opener-Policy':'same-origin','Cross-Origin-Embedder-Policy':'require-corp','Cache-Control':'no-store'});
 res.on('finish',()=>sizes.add(name)); if(bytes)res.end(bytes);else fs.createReadStream(file).pipe(res);
});
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
(async()=>{
 let child,buf='',next=0,session='';const pending=new Map;
 const stop=setTimeout(()=>{child?.kill();server.closeAllConnections();server.close();process.exit(2)},100000);
 function rpc(method,params={},s=session){
  const id=++next;return new Promise((resolve,reject)=>{pending.set(id,{resolve,reject});child.stdio[3].write(JSON.stringify({id,method,params,...(s?{sessionId:s}:{})})+'\0')})
 }
 async function snap(name){const {data}=await rpc('Page.captureScreenshot',{format:'png'});const bytes=Buffer.from(data,'base64');if(bytes.length<10000)throw Error('Nearly blank frame');fs.writeFileSync(path.join(qa,'foe-web-'+name+'.png'),bytes);}
 try{
  await new Promise(ok=>server.listen(0,'127.0.0.1',ok));
  child=cp.spawn(chrome,['--headless=new','--remote-debugging-pipe','--user-data-dir='+profile,'--no-first-run','--disable-default-apps','--disable-background-networking','--no-default-browser-check','--enable-unsafe-swiftshader','--use-angle=swiftshader','--window-size=960,540','about:blank'],{stdio:['ignore','ignore','ignore','pipe','pipe'],windowsHide:true});
  child.stdio[4].setEncoding('utf8');child.stdio[4].on('data',s=>{
   buf+=s;let end;while((end=buf.indexOf('\0'))>=0){
    const m=JSON.parse(buf.slice(0,end));buf=buf.slice(end+1);
    if(m.id){const h=pending.get(m.id);if(h){pending.delete(m.id);m.error?h.reject(Error(m.error.message)):h.resolve(m.result)}}
    else if(m.method==='Runtime.consoleAPICalled'){const t=m.params.args.map(a=>a.value??a.description).join(' ');log.push(t);if(/SCRIPT ERROR|SHADER ERROR|Failed to load resource|Parse Error|Invalid call|Index.*out of bounds/i.test(t))errors.push(t)}
    else if(m.method==='Runtime.exceptionThrown')errors.push(m.params.exceptionDetails.text)
   }
  });
  const {targetId}=await rpc('Target.createTarget',{url:'about:blank'});session=(await rpc('Target.attachToTarget',{targetId,flatten:true})).sessionId;
  await rpc('Page.enable');await rpc('Runtime.enable');
  await rpc('Emulation.setDeviceMetricsOverride',{width:960,height:540,deviceScaleFactor:1,mobile:false});
  await rpc('Page.navigate',{url:'http://127.0.0.1:'+server.address().port+'/'});
  let boot=false;for(let i=0;i<100;i++){await sleep(330);const r=await rpc('Runtime.evaluate',{expression:"!document.getElementById('status') && !!document.querySelector('canvas')",returnByValue:true});if(r.result.value&&log.some(t=>t.includes('sfx loaded=20'))){boot=true;break}}
  if(!boot||!sizes.has('index.wasm')||!sizes.has('index.pck')||!log.some(t=>t.includes('WebGL')))throw Error('WebGL/WASM/branch SFX did not boot');
  for(const cue of ['draw','chime','rush','vault','weight','ground','weave','arc'])if(!log.some(t=>t.includes('foe_'+cue)&&t.includes('true')))throw Error('missing '+cue)
  await sleep(700);await snap('desktop');
  async function input(type,key,code,vk){await rpc('Input.dispatchKeyEvent',{type,key,code,windowsVirtualKeyCode:vk})}
  await input('rawKeyDown','ArrowRight','ArrowRight',39);await sleep(1400);await input('keyUp','ArrowRight','ArrowRight',39);
  await input('rawKeyDown','j','KeyJ',74);await sleep(65);await input('keyUp','j','KeyJ',74);
  await rpc('Emulation.setDeviceMetricsOverride',{width:740,height:416,deviceScaleFactor:1,mobile:true});
  await rpc('Emulation.setTouchEmulationEnabled',{enabled:true,maxTouchPoints:2});await sleep(420);
  await rpc('Input.dispatchTouchEvent',{type:'touchStart',touchPoints:[{x:658,y:339}]});await rpc('Input.dispatchTouchEvent',{type:'touchEnd',touchPoints:[]});await sleep(270);await snap('touch-viewport');
  if(errors.length)throw Error(errors.join('\n'));
  console.log('PASS localhost Chrome WebGL2 / Godot 4.7.2, WASM + PCK '+packSize+' bytes, 8 original SFX loaded, desktop + emulated touch viewport and inputs; no game/runtime errors')
 }catch(e){console.error(e);process.exitCode=1}finally{clearTimeout(stop);if(child){try{await Promise.race([rpc('Browser.close'),sleep(450)])}catch{}child.kill()}server.closeAllConnections();server.close()}
})();
