#!/usr/bin/env node
// Run without Godot: checks shipped (not only generated-in-memory) frame bindings, anchors,
// transparent margins, actual colour ramps and GPU-frame count. No dependency or network.
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto');
const {paint}=require('./paint.cjs'),{series,value}=require('./choreography.cjs');
const root=path.resolve(__dirname,'../..'),scene=fs.readFileSync(path.join(root,'scenes/player/player.tscn'),'utf8');
const prefix='art/characters/ori/frames/',out=n=>fs.readFileSync(path.join(root,prefix+n+'.png')),hash=b=>crypto.createHash('sha256').update(b).digest('hex');
const counts={idle:8,run:8,jump:6,land:6,dash:4,gain:6,hurt:4,defeat:5,atk1:6,atk2:6,atk3:6,atk4:6,heavy1:8,heavy2:8,heavy3:8};
let slots=0;const palette=new Set(),contacts=new Set(),detail={};assert.deepEqual(Object.keys(series).sort(),Object.keys(counts).sort());
for(const [n,seq] of Object.entries(series)){
 assert.equal(seq.length,counts[n]);const attack=/^(atk|heavy)/.test(n),uniques=new Set();
 for(let i=0;i<seq.length;i++){
 const art=paint(value(seq[i]),attack&&seq[i]==='ready'?'idle':n,attack&&seq[i]==='ready'?0:i);
 const key='ori_'+n+'_'+i,buf=out(key);assert.equal(hash(buf),hash(art.data()),key+' does not match authored recipe');assert.ok(scene.includes(prefix+key+'.png'),key+' is not a bound texture');
 assert.equal(buf.readUInt32BE(16),300);assert.equal(buf.readUInt32BE(20),300);
 let xmin=100,xmax=-1,ymin=100,ymax=-1;
 const pix=new Set();for(let j=0;j<10000;j++){let k=j*4;if(art.b[k+3]===0)continue;
 const x=j%100,y=j/100|0;xmin=Math.min(xmin,x);xmax=Math.max(xmax,x);ymin=Math.min(ymin,y);ymax=Math.max(ymax,y);pix.add(art.b.readUInt32BE(k));}
 assert.ok(xmin>0&&xmax<99&&ymin>0&&ymax<=98&&ymax-ymin>=39,key+' margins '+[xmin,ymin,xmax,ymax]);
 if(attack){assert.equal(ymax,98,key+' planted sole');if(i===0||i===seq.length-1)assert.equal(hash(buf),hash(out('ori_idle_0')),key+' ready handoff');}
 assert.ok(pix.size>=34,key+' missing authored material planes');for(let v of pix)palette.add(v);
 uniques.add(hash(buf));if(attack&&i===(n.startsWith('heavy')?4:3))contacts.add(hash(buf));slots++;
 }
 assert.equal(uniques.size,seq.length-(attack?1:0),n+' unexpected duplicate');detail[n]=seq.length;
}
assert.equal(contacts.size,7);assert.equal(slots,95);
for(const [name,cel] of [['idle','ori_idle_0'],['gain','ori_gain_3']]){
 assert.equal(hash(fs.readFileSync(path.join(root,'art/thread/cutscene_ori_'+name+'.png'))),hash(out(cel)),'story/journal '+name);
}
console.log('ORI_VOLUME_PASS',JSON.stringify({slots,clips:Object.keys(detail).length,contacts:contacts.size,story:2,colors:palette.size,detail}));
