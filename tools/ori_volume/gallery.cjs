#!/usr/bin/env node
// Embeds the production assets. Optional --proof directory contains offline native captures;
// no source material is downloaded and this script never launches the game or touches its saves.
const fs=require('node:fs'),path=require('node:path'),{series}=require('./choreography.cjs');
const root=path.resolve(__dirname,'../..'),args=process.argv.slice(2),output=args[0];if(!output)throw Error('node gallery.cjs OUTPUT.html [QA_DIRECTORY]');
const dir=args[1],data=f=>'data:image/png;base64,'+fs.readFileSync(f).toString('base64');
const names={idle:'待机',run:'跑步',jump:'起跳 / 下落',land:'落地',dash:'闪避冲刺',gain:'拾取',hurt:'受击',defeat:'倒地',atk1:'轻一 · 引线',atk2:'轻二 · 横挑',atk3:'轻三 · 斜起',atk4:'轻四 · 切落',heavy1:'重一 · 横扫',heavy2:'重二 · 上挑',heavy3:'重三 · 落锤'};
const clips={};for(const [n,s] of Object.entries(series))clips[n]=s.map((_,i)=>data(path.join(root,'art/characters/ori/frames','ori_'+n+'_'+i+'.png')));
const old={},current={},live={};let sheet=null;
function gather(place,bag,re){let pd=path.join(dir,place);if(fs.existsSync(pd))for(let fn of fs.readdirSync(pd)){if(re.test(fn))bag[fn.slice(0,-4)]=data(path.join(pd,fn));}}
if(dir){gather('old-checkpoint-',old,/^(frost.*)\.png$/);gather('new-final-',current,/^(frost|kiln|crystal).*\.png$/);gather('new-playback-',live,/^input.*\.png$/);const f=path.join(dir,'final-art.png');if(fs.existsSync(f))sheet=data(f);}
let html=fs.readFileSync(path.join(__dirname,'gallery.template.html'),'utf8');
fs.writeFileSync(output,html.replace('/*EMBED*/{}',()=>JSON.stringify({names,clips,old,current,live,sheet})));console.log('gallery:',output,fs.statSync(output).size,'bytes;',Object.keys(current).length,'scene captures;',Object.keys(live).length,'live input frames');
