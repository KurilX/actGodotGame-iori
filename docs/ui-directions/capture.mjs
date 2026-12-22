// Node 22+ / Chrome or Edge. No npm, network or credentials required.
import fs from 'node:fs/promises';import os from 'node:os';import path from 'node:path';import {spawn} from 'node:child_process';import {fileURLToPath,pathToFileURL} from 'node:url';import {createServer} from 'node:net';
const here=path.dirname(fileURLToPath(import.meta.url)),out=path.resolve(process.argv[2]||path.join(here,'renders'));
await fs.mkdir(out,{recursive:true});
const candidates=[process.env.BROWSER_EXECUTABLE,'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe','C:/Program Files/Google/Chrome/Application/chrome.exe','/usr/bin/chromium','/usr/bin/google-chrome'].filter(Boolean);
let bin;for(const p of candidates){try{await fs.access(p);bin=p;break}catch{}}if(!bin)throw Error('Set BROWSER_EXECUTABLE');
const tmp=await fs.mkdtemp(path.join(process.env.IORI_QA_PROFILE||os.tmpdir(),'iori-ui-'));
const port=await new Promise(r=>{const s=createServer();s.listen(0,'127.0.0.1',()=>{let p=s.address().port;s.close(()=>r(p))})});
const ch=spawn(bin,['--headless=new','--disable-background-networking','--disable-default-apps','--disable-extensions','--disable-component-update','--no-first-run','--hide-scrollbars','--noerrdialogs','--allow-file-access-from-files','--disable-gpu','--remote-debugging-address=127.0.0.1','--remote-debugging-port='+port,'--user-data-dir='+tmp,'about:blank'],{windowsHide:true,stdio:'ignore'});
const delay=ms=>new Promise(r=>setTimeout(r,ms));let ws;
try{
let page;for(let n=0;n<100;n++){try{page=(await(await fetch('http://127.0.0.1:'+port+'/json/list')).json()).find(t=>t.type==='page');if(page)break}catch{}await delay(150)}if(!page)throw Error('No browser page');
ws=new WebSocket(page.webSocketDebuggerUrl);await new Promise((r,j)=>{ws.onopen=r;ws.onerror=j});let id=0;const pending=new Map();ws.onmessage=e=>{const m=JSON.parse(e.data);if(m.id&&pending.has(m.id)){const [ok,bad]=pending.get(m.id);pending.delete(m.id);m.error?bad(Error(JSON.stringify(m.error))):ok(m.result)}};
const rpc=(method,params={})=>new Promise((r,j)=>{let i=++id;pending.set(i,[r,j]);ws.send(JSON.stringify({id:i,method,params}))});
await rpc('Page.enable');await rpc('Runtime.enable');await rpc('Emulation.setDeviceMetricsOverride',{width:1040,height:1400,deviceScaleFactor:1,mobile:false});
const ev=async(expression,awaitPromise=false)=>{const r=await rpc('Runtime.evaluate',{expression,awaitPromise,returnByValue:true});if(r.exceptionDetails)throw Error(JSON.stringify(r.exceptionDetails));return r.result.value};
for(const [n,name] of [['a','01-Silver-Nocturne'],['b','02-Thread-Journal'],['c','03-Celestial-Loom']]){
await rpc('Page.navigate',{url:pathToFileURL(path.join(here,'index.html')).href+'?board='+n});for(let t=0;t<90;t++){try{if(await ev("document.readyState==='complete' && document.querySelector('article')?.className==='"+n+"'"))break}catch{}await delay(100)}
await ev("Promise.all([document.fonts.ready,...[...document.images].map(i=>i.decode())]).then(()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r))))",true);
const qa=await ev(`(()=>{let a=document.querySelector('article'),menus=[...a.querySelectorAll('nav button')],d=a.querySelector('.dialog'),s=[...a.querySelectorAll('section.frame')];let check=menus.length===3&&s.length===2&&s.every(f=>f.offsetWidth===960&&f.offsetHeight===540)&&d.innerText.includes('母亲教我们打结')&&[...a.querySelectorAll('img')].every(i=>i.complete&&i.naturalWidth>0);const r=a.getBoundingClientRect();return {check,w:r.width,h:r.height,requests:performance.getEntriesByType('resource').map(r=>r.name).filter(s=>/^https?:/.test(s))}})()`);if(!qa.check||qa.requests.length)throw Error('Invalid board '+JSON.stringify(qa));
let r=await rpc('Page.captureScreenshot',{format:'png',captureBeyondViewport:true,fromSurface:true,clip:{x:0,y:0,width:qa.w,height:qa.h,scale:1}});await fs.writeFile(path.join(out,name+'.png'),Buffer.from(r.data,'base64'));
const navOK=await ev("(()=>{let b=[...document.querySelectorAll('nav button')];b[0].focus();b[0].dispatchEvent(new KeyboardEvent('keydown',{key:'ArrowRight',bubbles:true}));return b[1].hasAttribute('data-on')&&document.activeElement===b[1]})()");if(!navOK)throw Error('Keyboard focus navigation failed');
console.log(name,qa.w+'x'+qa.h,'3 menu items / 2 screens / keyboard navigation / 0 external resource requests');
}
}finally{if(ws?.readyState===1)ws.close();ch.kill();}
