/* Generic sequence station. All imported files, edits and exports remain in the browser.
   Our v1 contract uses STORE ZIPs, UTF-8 flat names, PNG images and manifest.json. */
'use strict';
const SequenceZip = (() => {
  const utf = new TextEncoder(), dec = new TextDecoder('utf-8', {fatal:true});
  const table = Array.from({length:256}, (_, n) => {
    for(let i=0;i<8;i++) n=n&1?0xedb88320^(n>>>1):n>>>1;
    return n>>>0;
  });
  function crc(bytes) {let n=0xffffffff; for(const b of bytes)n=table[(n^b)&255]^(n>>>8);return (n^0xffffffff)>>>0;}
  function fileName(n) {return n && !/[\\/\x00-\x1f:]/.test(n) && n!=='.' && n!=='..';}
  function header(length) {
    const buf=new Uint8Array(length), d=new DataView(buf.buffer);
    return {buf,s:(i,n)=>d.setUint16(i,n,true),l:(i,n)=>d.setUint32(i,n,true)};
  }
  function pack(files) {
    const local=[], central=[]; let size=0, cs=0;
    for(const [name,bytes] of files){
      if(!fileName(name))throw Error('无效文件名');
      const fn=utf.encode(name), sum=crc(bytes), a=header(30), b=header(46);
      a.l(0,0x04034b50);a.s(4,20);a.s(6,0x800);a.l(14,sum);a.l(18,bytes.length);a.l(22,bytes.length);a.s(26,fn.length);
      b.l(0,0x02014b50);b.s(4,20);b.s(6,20);b.s(8,0x800);b.l(16,sum);b.l(20,bytes.length);b.l(24,bytes.length);b.s(28,fn.length);b.l(42,size);
      local.push(a.buf,fn,bytes);central.push(b.buf,fn);size+=30+fn.length+bytes.length;cs+=46+fn.length;
    }
    const end=header(22);end.l(0,0x06054b50);end.s(8,files.size);end.s(10,files.size);end.l(12,cs);end.l(16,size);
    return new Blob([...local,...central,end.buf],{type:'application/zip'});
  }
  function unpack(bytes) {
    if(bytes.byteLength>256*1024*1024)throw Error('批次大于 256 MiB');
    const a=new Uint8Array(bytes), d=new DataView(bytes), files=new Map();
    const s=i=>d.getUint16(i,true),l=i=>d.getUint32(i,true); let i=0;
    while(i+30<=a.length&&l(i)===0x04034b50){
      if((s(i+6)&~0x800)||s(i+8)!==0||l(i+18)!==l(i+22))throw Error('请选择工作台导出的原始序列 ZIP（STORE 格式）');
      const size=l(i+22), name=dec.decode(a.subarray(i+30,i+30+s(i+26))), start=i+30+s(i+26)+s(i+28),end=start+size;
      if(!fileName(name)||files.has(name)||end>a.length||files.size>520)throw Error('包内文件有缺失或重名');
      const content=a.subarray(start,end);if(crc(content)!==l(i+14))throw Error('包校验失败');
      files.set(name,content);i=end;
    }
    if(a.length<22||l(a.length-22)!==0x06054b50||s(a.length-12)!==files.size||l(a.length-6)!==i)throw Error('ZIP 不完整');
    return files;
  }
  return {pack,unpack,utf,dec,fileName};
})();

async function genericSequenceEditor() {
  const by=id=>document.getElementById(id);
  const page=by('sequenceStation'), text=by('seqInfo'), sel=by('seqFrame'), board=by('seqCanvas');
  const requested=new URLSearchParams(location.search).get('batch');
  let current=null, selected=0, generation=0, timer, playing=false, busy=false;
  function stop(){clearTimeout(timer);playing=false;by('seqPlay').textContent='播放当前动作';}
  function enable(ok){for(const id of ['seqFrame','seqX','seqY','seqScale','seqHold','seqPlay','seqOut'])by(id).disabled=!ok;}
  function reset(){stop();current?.all.forEach(f=>f.im.close());current=null;sel.replaceChildren();enable(false);board.getContext('2d').clearRect(0,0,board.width,board.height);}
  function options(){return [by('seqX'),by('seqY'),by('seqScale'),by('seqHold')];}
  function draw(cv,f){
    cv.width=current.m.width;cv.height=current.m.height;
    const ctx=cv.getContext('2d');ctx.imageSmoothingEnabled=false;
    const w=cv.width*f.scale,h=cv.height*f.scale;
    ctx.drawImage(f.im,(cv.width-w)/2+f.x,cv.height-h+f.y,w,h);
  }
  function show(i){
    selected=i; sel.value=String(i);const f=current.all[i];[f.x,f.y,f.scale,f.fr.hold].forEach((v,k)=>options()[k].value=v);
    draw(board,f);
  }
  let load=async(blobOrUrl, expected)=>{
    const gen=++generation;reset();text.textContent='正在核对本批次清单与序列图…';
    const all=[];
    try{
      let blob=blobOrUrl;
      if(typeof blob==='string'){const res=await fetch(blob);if(!res.ok)throw Error('原批次不可用（HTTP '+res.status+'）');blob=await res.blob();}
      if(blob.size>256*1024*1024)throw Error('批次过大');
      const files=SequenceZip.unpack(await blob.arrayBuffer());
      if(!files.has('manifest.json'))throw Error('没有 manifest.json');
      const m=JSON.parse(SequenceZip.dec.decode(files.get('manifest.json')));
      if(m.schema!=='sequence-batch/v1'||!(/^[0-9a-f]{32}$/).test(m.batch)||(expected&&m.batch!==expected)||m.target!=='png-sequence')throw Error('批次标识不匹配');
      if(![m.width,m.height,m.frameCount].every(n=>Number.isInteger(n)&&n>0)||m.frameCount>512||Math.max(m.width,m.height)>8192||m.width*m.height*m.frameCount>64000000)throw Error('尺寸或帧数无效');
      const seen=new Set(), names=new Set();
      for(const clip of m.clips){
        if(typeof clip.name!=='string'||!clip.name||names.has(clip.name)||!Number.isFinite(clip.fps)||clip.fps<=0||clip.fps>300||!clip.frames?.length)throw Error('动作或帧率无效');
        names.add(clip.name);
        for(const fr of clip.frames){
          if(all.length>=m.frameCount||!SequenceZip.fileName(fr.file)||!fr.file.toLowerCase().endsWith('.png')||seen.has(fr.file)||!files.has(fr.file)||!Number.isInteger(fr.hold)||fr.hold<1||fr.hold>60000)throw Error('清单中的序列帧缺失、重复或 hold 无效');
          const bytes=files.get(fr.file), hdr=new DataView(bytes.buffer,bytes.byteOffset,bytes.byteLength);
          if(bytes.length<32||hdr.getUint32(0)!==0x89504e47||hdr.getUint32(16)!==m.width||hdr.getUint32(20)!==m.height)throw Error('PNG 纹理尺寸与清单不同');
          const im=await createImageBitmap(new Blob([bytes],{type:'image/png'}));
          seen.add(fr.file);all.push({clip,fr,im,bytes,x:0,y:0,scale:1});
        }
      }
      if(all.length!==m.frameCount)throw Error('帧数不符');
      if(gen!==generation){all.forEach(f=>f.im.close());return;}
      current={m,all};
      all.forEach((f,i)=>sel.add(new Option(f.clip.name+' · '+f.fr.file,i)));
      enable(true);show(0);
      text.textContent='批次 '+m.batch+' · 来源 '+m.source+' · '+all.length+' 帧 · '+m.width+' × '+m.height+' 纹理像素 · 输出 PNG 序列';
    }catch(err){all.forEach(f=>f.im.close());if(gen===generation){reset();text.textContent=err.message+'。未载入其他素材；可重新选择原始 ZIP。';}}
  };
  sel.onchange=()=>{stop();show(+sel.value);};
  options().forEach(el=>el.onchange=()=>{
    if(!current)return;stop();const f=current.all[selected], [x,y,scale,hold]=options().map(el=>+el.value);
    if(![x,y,scale,hold].every(Number.isFinite)||scale<0.1||scale>8||!Number.isInteger(hold)||hold<1||hold>60000){show(selected);return;}
    Object.assign(f,{x:Math.round(x),y:Math.round(y),scale});f.fr.hold=hold;show(selected);
  });
  by('seqPlay').onclick=()=>{
    if(playing){stop();return;}playing=true;by('seqPlay').textContent='停止';
    const clip=current.all[selected].clip, start=current.all.findIndex(f=>f.clip===clip);
    function advance(i){show(i);const f=current.all[i];timer=setTimeout(()=>{
      const next=i+1;if(current.all[next]?.clip===clip)advance(next);else if(clip.loop)advance(start);else stop();
    },1000*f.fr.hold/clip.fps);}advance(start);
  };
  by('seqFile').onchange=e=>{if(e.target.files[0])load(e.target.files[0],null);};
  by('seqOut').onclick=async()=>{
    if(!current||busy)return;stop();busy=true;enable(false);by('seqFile').disabled=true;
    try{
      const m=structuredClone(current.m);m.parentBatch=m.batch;m.source='align:'+m.parentBatch;
      m.batch=Array.from(crypto.getRandomValues(new Uint8Array(16)),x=>x.toString(16).padStart(2,'0')).join('');
      m.created=new Date().toISOString();
      const files=new Map(),cv=document.createElement('canvas'), durations=Object.create(null);
      for(const c of m.clips){const total=c.frames.reduce((n,f)=>n+f.hold,0);
        durations[c.name]={fps:c.fps,speed:c.fps,loop:c.loop,total_ticks:total,total_ms:1000*total/c.fps,
          frames:c.frames.map((f,index)=>({...f,index,duration:f.hold,ms:1000*f.hold/c.fps}))};}
      for(const f of current.all){
        if(!f.x&&!f.y&&f.scale===1){files.set(f.fr.file,f.bytes);continue;}
        draw(cv,f);const png=await new Promise(resolve=>cv.toBlob(resolve,'image/png'));
        files.set(f.fr.file,new Uint8Array(await png.arrayBuffer()));
      }
      for(const [n,obj] of [['manifest.json',m],['durations.json',durations]])files.set(n,SequenceZip.utf.encode(JSON.stringify(obj,null,2)));
      const url=URL.createObjectURL(SequenceZip.pack(files)),a=document.createElement('a');a.href=url;a.download='sequence-'+m.batch+'.zip';a.click();setTimeout(()=>URL.revokeObjectURL(url),60000);
    }catch(err){text.textContent='导出失败：'+err.message;}finally{busy=false;enable(!!current);by('seqFile').disabled=false;}
  };
  enable(false);page.hidden=false;
  if(requested){
    if(!/^[0-9a-f]{32}$/.test(requested)){text.textContent='批次标识无效；未载入其他素材。';return;}
    const base=new URL((window.API_BASE||'')+'/',location.href);
    await load(new URL('api/batch/'+requested+'/sequence.zip',base).href,requested);
  }
}
