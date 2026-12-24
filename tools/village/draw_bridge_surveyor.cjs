// Original, authored 100px sprite; no pixels from Ori or the conversation sheet.
const fs=require('fs'),p=require('path'),cp=require('child_process');
const dest=process.argv[2];
if(!dest)throw Error('Usage: node tools/village/draw_bridge_surveyor.cjs <output-directory>');
const ff=process.env.FFMPEG||'ffmpeg';
const C={
 ink:'1b1c2b',edge:'27303c',under:'253445',teal0:'293f48',teal1:'3d5963',teal2:'4c6d73',teal3:'739b99',hair0:'243740',hair1:'344b53',hair2:'527076',hair3:'7c9694',gold0:'684541',gold1:'926742',gold2:'bd8749',gold3:'e5ae59',gold4:'f9ca78',gold5:'ffe5a6',boot0:'252632',boot1:'353a49',boot2:'4e5260',boot3:'757471',pant0:'483b42',pant1:'70605b',pant2:'938476',pant3:'adb09a',cream0:'8c6f5e',cream1:'b1957e',cream2:'d0b395',cream3:'ead1a8',red0:'593c3c',red1:'815144',red2:'b47b56',red3:'d89460',skin0:'965d56',skin1:'c68672',skin2:'e4aa87',skin3:'f7c9a1',skin4:'ffe5c1',warm:'f0a48d',mint0:'314c58',mint1:'5398a0',mint2:'8ad3cd',mint3:'b9f2d3',mint4:'defbdc',iris:'86653b',pupil:'3b3341'
};
const rgb=s=>(C[s]||s).match(/../g).map(i=>parseInt(i,16));
function raster(f){
 const b=Buffer.alloc(100*100*4);
 function pixel(x,y,col){x=Math.round(x);y=Math.round(y);if(x<0||x>=100||y<0||y>=100)return;const i=(y*100+x)*4;const c=rgb(col);for(let k=0;k<3;k++)b[i+k]=c[k];b[i+3]=255;}
 const P=s=>s.split(' ').map(x=>x.split(',').map(Number));
 function line(s,col){const pts=typeof(s)==='string'?P(s):s;for(let j=1;j<pts.length;j++){const [a,c]=pts[j-1],[x,y]=pts[j];const n=Math.max(Math.abs(a-x),Math.abs(c-y));for(let i=0;i<=n;i++)pixel(n?a+(x-a)*i/n:x,n?c+(y-c)*i/n:y,col)}}
 function poly(s,col,edge){
  const pts=P(s);const ys=pts.map(q=>q[1]);
  for(let y=Math.min(...ys);y<=Math.max(...ys);y++){for(let x=0;x<100;x++){let fill=false;
   for(let i=0,j=pts.length-1;i<pts.length;j=i++){const [a,c]=pts[i],[u,v]=pts[j];if((y+.5<c)!=(y+.5<v)&&x+.5<a+(u-a)*(y+.5-c)/(v-c))fill=!fill}
   if(fill)pixel(x,y,col);
  }}line([...pts,pts[0]],edge||col);
 }
 function rect(x,y,w,h,col){for(let yi=y;yi<y+h;yi++)for(let xi=x;xi<x+w;xi++)pixel(xi,yi,col);}
 // Two separate trouser legs and the same stable 98px foot line as Ori.
 poly("43,78 57,78 60,82 60,88 59,92 53,93 51,88 50,85 49,86 48,92 42,93 40,88 40,83", 'pant1','ink');
 poly("42,81 48,81 49,84 47,88 47,92 44,92 41,88", 'pant2');
 poly("51,81 57,81 59,83 59,87 57,91 54,92 53,88", 'pant2');
 line("43,83 44,87 44,90", 'pant3');line("55,83 56,86 56,89",'cream1');
 line("40,85 41,89 43,91",'pant0'); line("59,85 59,88 56,92",'pant0');
 poly("42,90 48,90 49,93 48,95 49,98 41,98 40,97 40,95 42,94",'boot0','ink');
 poly("53,90 59,90 60,93 60,94 61,95 61,98 52,98 51,97 52,94",'boot0','ink');
 poly("43,91 46,91 47,94 46,95 44,95 42,97 41,96 42,95",'boot2');
 poly("54,91 58,91 59,94 58,95 60,96 59,97 56,96 53,97 52,96 54,94",'boot2');
 line("42,96 45,96 47,97",'boot3');line("53,96 57,96 59,97",'boot3');
 rect(42,92,5,2,'red0');rect(53,92,6,2,'red0');
 rect(43,92,2,2,'gold2');rect(56,92,2,2,'gold2');pixel(44,92,'gold4');pixel(56,92,'gold4');
 // Under vest and asymmetrical cape front, with diagonal cross-strap.
 poly("46,64 54,64 59,67 62,73 61,79 57,81 41,80 38,76 39,71 41,67", 'cream0','ink');
 poly("44,67 48,66 52,67 54,73 53,78 42,78 41,76 42,72",'cream2');
 poly("42,69 45,68 47,68 45,74 42,76 41,75",'cream3');
 poly("47,65 54,65 58,66 62,69 64,74 65,78 62,79 59,75 55,74 50,72 46,70 44,68",'teal0','ink');
 poly("48,66 55,66 60,69 62,73 64,76 63,77 60,75 56,73 51,72 48,69",'teal1');
 line("51,66 55,67 59,69 61,73", 'teal2');
 line("61,76 64,78", 'teal3');
 poly("42,68 44,69 46,72 49,74 54,77 54,79 51,78 47,75 44,73 42,71",'red0');
 line("43,69 47,73 52,76 54,77",'red2');
 rect(49,69,6,2,'gold0');rect(49,69,5,1,'gold3');pixel(50,69,'gold5');
 rect(50,72,5,2,'gold0');rect(50,72,4,1,'gold3');pixel(51,72,'gold4');
 // Hands down and separated; no pose copied. Forearms, rolled cuffs and gloves.
 poly("40,70 43,71 43,75 42,77 41,80 39,83 37,82 36,80 37,77 37,74",'cream1','ink');
 poly("39,72 41,72 41,74 39,76 37,76 38,74",'cream3');
 poly("38,77 41,77 40,80 39,81 36,81 37,79",'boot1','ink');
 line("38,78 38,80 37,81",'boot2');
 poly("37,81 39,82 39,83 38,85 36,85 35,84 35,82",'skin2','ink');
 pixel(36,82,'skin4');pixel(37,83,'skin1');
 poly("60,73 63,74 65,77 65,79 66,82 64,84 61,83 60,80 58,78 59,76",'cream1','ink');
 poly("61,74 63,75 64,77 62,78 60,77",'cream3');
 poly("61,78 64,78 65,80 65,82 62,83 62,81 61,80",'boot1','ink');
 line("63,79 64,81",'boot2');
 poly("63,82 65,82 67,83 67,85 66,86 64,85 63,84",'skin2','ink');
 pixel(65,83,'skin4');
 // Rust toolbelt and the two pieces of job-specific kit.
 poly("41,77 45,77 49,78 54,77 59,77 61,78 60,81 55,82 49,81 44,82 40,80",'red1','ink');
 line("41,78 46,78 49,79 54,78 59,78",'red2');
 rect(48,78,4,3,'gold3');rect(49,79,2,1,'red0');pixel(48,78,'gold5');
 poly("43,80 46,80 47,81 45,83 42,85 40,85 39,84 40,82",'cream1','ink');
 line("41,83 43,81 45,81",'cream3');
 line("41,84 42,83 43,83",'cream0');pixel(44,81,'cream2');
 poly("56,79 59,80 59,82 57,84 54,84 54,81",'red0','ink');
 line("55,80 58,81",'red3');
 let py=f===2?1:0;
 poly("59,80 60,81 60,83 58,84 56,83 57,81",'gold1','ink');line("57,81 59,81 59,83",'gold4');
 const cage=(s,c,e)=>poly(s.split(' ').map(q=>{const [x,y]=q.split(',').map(Number);return x+','+(y+py)}).join(' '),c,e);
 cage("55,84 57,82 60,82 62,84 62,88 61,90 56,90 55,88", 'mint0','ink');
 cage("56,85 60,84 61,85 61,88 60,89 57,89 56,88", 'mint1');
 cage("57,85 60,85 60,88 57,88",f===1?'mint4':'mint3');
 line("56,"+(86+py)+" 61,"+(86+py),'mint0');line("59,"+(84+py)+" 59,"+(89+py),'mint0');
 pixel(57,85+py,'mint4');pixel(60,87+py,'mint2');
 // Clean short bob under a broad ochre rain hood.
 poly("38,52 42,48 48,46 56,48 60,51 62,55 61,62 60,65 56,67 43,67 39,64 37,61 37,56",'hair0','ink');
 poly("41,52 44,49 47,49 46,54 44,57 45,63 44,65 41,64 39,61 39,56",'hair2');
 poly("58,52 60,54 61,58 60,63 58,65 56,65 56,62 57,58",'hair1');
 line("41,54 41,58 42,62",'hair3');
 pixel(58,61,'hair3');
 // Chin, cheek and short tapered fringe. Eyes kept on the original 57px line.
 poly("44,51 48,49 54,49 57,52 58,55 57,57 58,59 56,62 53,64 50,65 47,64 44,62 42,60 42,55",'skin1','ink');
 poly("45,52 49,50 54,51 56,52 57,56 56,59 54,62 51,64 48,63 44,61 43,58 43,55",'skin3');
 poly("46,54 49,52 55,53 55,55 54,56 55,58 53,60 49,61 47,60 45,58",'skin4');
 line("42,57 43,60 45,62",'skin2');
 line("54,62 56,60",'skin2');
 poly("42,52 45,49 48,48 50,48 49,52 48,54 45,55 42,57",'hair1','hair0');
 poly("50,48 54,47 57,49 58,51 59,55 58,57 57,56 55,53 53,52 51,53",'hair2','hair0');
 line("45,50 47,49 49,49",'hair3');
 line("54,49 56,50 57,53",'hair3');
 line("45,55 47,54 49,55",'ink');line("51,55 53,54 56,55",'ink');
 if(f===3){line("45,58 47,57 49,58",'pupil');line("52,58 54,57 56,58",'pupil');}
 else {
  line("45,57 47,56 49,57",'ink');line("52,57 54,56 56,57",'ink');
  rect(46,57,3,2,'pupil');rect(53,57,3,2,'pupil');
  pixel(47,58,'iris');pixel(54,58,'iris');pixel(46,57,'skin4');pixel(53,57,'skin4');
 }
 pixel(44,59,'warm');pixel(56,59,'warm');pixel(50,59,'skin2');line("49,61 51,61 52,60",'skin0');
 // Mustard asymmetrical hood retained in the gameplay frame.
 poly("37,51 39,48 40,43 43,40 47,36 52,35 56,36 59,38 62,41 64,45 63,47 65,50 64,53 61,53 58,50 54,49 51,50 47,51 44,53 41,54 37,55 36,54",'gold2','ink');
 poly("39,50 41,47 42,43 46,39 50,37 54,37 57,38 60,41 61,44 62,47 62,49 59,48 57,46 53,46 50,47 46,49 42,51 38,53",'gold3');
 poly("42,45 44,42 46,40 50,38 54,37 56,38 52,38 47,41 45,43 44,46 42,48",'gold4');
 line("43,46 47,44 52,43 56,43 59,44",'gold2');
 line("39,52 43,50 47,49 52,46 56,46 60,48",'gold1');
 line("40,52 44,50 47,49 52,47",'gold4');
 line("45,40 47,39 50,38",'gold5');
 poly("60,43 63,43 64,45 64,50 62,50 60,48",'gold1','gold0');
 rect(61,45,2,3,'gold4');pixel(62,46,'gold0');
 return b;
}
const run=(args,input)=>{let q=cp.spawnSync(ff,['-nostdin','-loglevel','error',...args],{input,encoding:null,windowsHide:true,maxBuffer:2e7});if(q.status!==0)throw Error(String(q.stderr));return q.stdout;}
fs.mkdirSync(dest,{recursive:true});
for(let i=0;i<4;i++)run(['-y','-f','rawvideo','-pixel_format','rgba','-video_size','100x100','-i','-','-frames:v','1',p.join(dest,'bridge_surveyor_s'+i+'.png')],raster(i));
