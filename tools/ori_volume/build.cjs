#!/usr/bin/env node
const fs=require('node:fs'),path=require('node:path'),{series,value}=require('./choreography.cjs'),{paint}=require('./paint.cjs');
const root=path.resolve(__dirname,'../..'),frames=path.join(root,'art/characters/ori/frames');
const checkpoint=process.argv.includes('--checkpoint');
for(const [name,seq] of Object.entries(series)){
 if(checkpoint&&!['idle','run','atk1'].includes(name))continue;
 for(let i=0;i<seq.length;i++){
 const key=seq[i],same=key==='ready'&&name.startsWith('atk')||key==='ready'&&name.startsWith('heavy');
 const bytes=paint(value(key),same?'idle':name,same?0:i).data();
 fs.writeFileSync(path.join(frames,`ori_${name}_${i}.png`),bytes);
 }}
if(!checkpoint){for(const [to,from] of Object.entries({idle:'idle_0',gain:'gain_3'}))fs.copyFileSync(path.join(frames,'ori_'+from+'.png'),path.join(root,'art/thread/cutscene_ori_'+to+'.png'));}
console.log(checkpoint?'Checkpoints: idle, run, light 1':'95 bound frames + two cutscene / journal illustrations rebuilt');
