// Paint the journal cover from native game sprites and a new pixel composition.
// Node 22+ and FFmpeg on PATH. Optional: output PNG filename as argument.
import {writeFileSync} from 'node:fs';
import {spawnSync} from 'node:child_process';
import {deflateSync} from 'node:zlib';
import pathMod from 'node:path';
import {fileURLToPath} from 'node:url';
const app=pathMod.resolve(pathMod.dirname(fileURLToPath(import.meta.url)),'..');
(function coverMain(){
const W=233,H=131,p=new Uint8Array(W*H*3);
const Hx=x=>Buffer.from(x.replace('#',''),'hex'), R=(x,y,w,h,col,opacity=1)=>{const a=Hx(col);for(let i=Math.max(0,y|0);i<Math.min(H,(y+h)|0);i++)for(let j=Math.max(0,x|0);j<Math.min(W,(x+w)|0);j++){const k=(i*W+j)*3;for(let c=0;c<3;c++)p[k+c]=Math.round(p[k+c]*(1-opacity)+a[c]*opacity)}};
const rect=(x,y,w,h,c,o)=>R(Math.round(x),Math.round(y),w,h,c,o);
function line(x0,y0,x1,y1,c,w=1) {
 x0=Math.round(x0);y0=Math.round(y0);x1=Math.round(x1);y1=Math.round(y1);
 let dx=Math.abs(x1-x0),dy=-Math.abs(y1-y0),sx=x0<x1?1:-1,sy=y0<y1?1:-1,e=dx+dy;
 for(;;){rect(x0-(w>>1),y0-(w>>1),w,w,c);if(x0===x1&&y0===y1)break;const e2=2*e;if(e2>=dy){e+=dy;x0+=sx}if(e2<=dx){e+=dx;y0+=sy}}
}
function poly(points,col,o=1){for(let y=Math.max(0,Math.floor(Math.min(...points.map(t=>t[1]))));y<Math.min(H,Math.ceil(Math.max(...points.map(t=>t[1]))));y++){let crossings=[];for(let i=0;i<points.length;i++){let [x1,y1]=points[i],[x2,y2]=points[(i+1)%points.length],qy=y+.5;if((y1<=qy&&qy<y2)||(y2<=qy&&qy<y1))crossings.push(x1+(qy-y1)*(x2-x1)/(y2-y1))}crossings.sort((a,b)=>a-b);for(let i=0;i+1<crossings.length;i+=2)R(Math.ceil(crossings[i]),y,Math.ceil(crossings[i+1])-Math.ceil(crossings[i]),1,col,o)}}
const path=(steps,c,w=1)=>{for(let i=1;i<steps.length;i++)line(...steps[i-1],...steps[i],c,w)};
function circle(cx,cy,r,col,o=1){for(let y=-r;y<=r;y++){let x=Math.floor(Math.sqrt(r*r-y*y));rect(cx-x,cy+y,x*2+1,1,col,o)}}
function ellipse(cx,cy,rx,ry,col,o=1){for(let y=-ry;y<=ry;y++){let x=Math.floor(rx*Math.sqrt(1-(y/ry)**2));rect(cx-x,cy+y,x*2+1,1,col,o)}}
let seed=0x51af13c9;
const rng=()=>{seed=(seed*1664525+1013904223)>>>0;return seed/4294967296}, rnd=(a,b)=>Math.floor(a+rng()*(b-a+1));
function bitmap(file,dims){
 let result=spawnSync(process.env.FFMPEG||'ffmpeg',['-hide_banner','-loglevel','error','-threads','1','-i',file,'-frames:v','1','-f','rawvideo','-pix_fmt','rgba','-'],{maxBuffer:64*1024*1024});
 if(result.status!==0)throw Error(`Cannot decode ${file}: ${result.stderr}`);
 if(result.stdout.length!==dims[0]*dims[1]*4)throw Error(`Dimensions changed for ${file}`);
 return [result.stdout,...dims];
}
function stamp([pix,sw,sh],sx,sy,cw,ch,x,y,w,h,opacity=1,brightness=1,flipped=false) {
 for(let j=0;j<h;j++)for(let i=0;i<w;i++) {
  let u=Math.floor((i+.5)*cw/w),v=Math.floor((j+.5)*ch/h);if(flipped)u=cw-1-u;
  let k=((sy+v)*sw+sx+u)*4,m=((y+j)*W+x+i)*3;
  if (x+i<0 || x+i>=W || y+j<0 || y+j>=H || sx+u>=sw || sy+v>=sh) continue;
  let alpha=pix[k+3]*opacity/255;
  for(let c=0;c<3;c++)p[m+c]=Math.round(p[m+c]*(1-alpha)+pix[k+c]*brightness*alpha);
 }
}
let bg=['1b2040','1e2547','212a50','253159','293965','2e4270','334c7b','3a5484','425e89'];
for(let i=0;i<bg.length;i++)rect(0,i*10,W,12,bg[i]);
for(let y=83;y<H;y+=4)rect(0,y,W,4,['273b60','2d4267','334c70','3f5f82'][(y>>2)%4]);
circle(67,34,27,'81abd2',.13);circle(67,34,24,'80a8da',.19);
circle(67,34,20,'95c4e1');circle(66,32,19,'bddfe9');circle(62,28,16,'d4eced');
for(const [x,y,w,h] of [[59,20,9,2],[53,26,7,2],[69,27,7,2],[69,37,12,3],[56,43,7,2],[62,48,8,1]])rect(x,y,w,h,'a5cbd7',.78);
for(let n=0;n<37;n++){let x=rnd(10,213),y=rnd(9,88);if((x-67)**2+(y-34)**2>460)rect(x,y,rnd(1,2),1,['677aab','91afd0','c5c1dd'][rnd(0,2)],.45)}
// A few deliberate atmospheric pixel clusters, not a detailed distant city.
for(const [x,y,w] of [[24,50,69],[46,61,77],[107,50,71],[139,65,60],[36,73,62]]){
 poly([[x,y],[x+10,y-3],[x+29,y-3],[x+33,y-6],[x+46,y-5],[x+w,y-1],[x+w,y+2],[x+9,y+2]],'6879ad',.37);
 line(x+14,y+2,x+w-6,y+2,'a0aad0');
}
poly([[0,90],[22,79],[41,83],[49,78],[58,81],[71,76],[84,83],[103,74],[118,83],[139,78],[148,83],[172,72],[205,85],[233,69],[233,100],[0,100]],'283454');
poly([[0,94],[30,90],[44,93],[61,86],[86,91],[103,87],[123,92],[139,88],[165,89],[180,84],[205,90],[233,87],[233,106],[0,106]],'36496d');
for(let i=0;i<38;i++){let x=rnd(0,225),y=rnd(84,107);rect(x,y,rnd(3,12),1,['70a0b5','6c8eaf','4e688f'][rnd(0,2)],.54)}
// Rear arch: stepped contours separate it from the sky.
const arch=[[4,104],[4,70],[11,60],[18,55],[28,52],[37,53],[49,57],[58,65],[61,72],[61,103]];
path(arch,'171c38',12);path(arch.map(([x,y])=>[x+1,y-2]),'3e5077',7);path(arch.map(([x,y])=>[x+2,y-5]),'6377a0',2);
for(const [x,y,w] of [[5,80,9],[11,62,6],[23,54,4],[41,55,4],[50,65,8],[55,78,9],[55,93,10]])rect(x,y,w,2,'242c4c');
// Near broken arcade; two planes and chipped bottom reveal the playfield.
const rim=[[32,106],[32,62],[36,48],[44,37],[55,25],[67,17],[82,12],[98,9],[127,9],[146,14],[160,20],[174,31],[183,45],[187,57],[187,102]];
path(rim,'14182f',21);path(rim.map(([x,y])=>[x,y-3]),'303859',16);path(rim.map(([x,y])=>[x,y-6]),'465783',9);path(rim.map(([x,y])=>[x-1,y-9]),'64779e',3);
for(const [[x1,y1],[x2,y2]] of [[[26,84],[38,86]],[[25,69],[40,71]],[[28,54],[44,58]],[[36,40],[50,48]],[[47,23],[59,36]],[[61,13],[71,26]],[[80,3],[84,19]],[[101,1],[102,15]],[[126,0],[127,16]],[[142,4],[139,19]],[[157,11],[150,26]],[[172,25],[162,38]],[[187,41],[174,51]],[[193,60],[181,65]],[[193,80],[180,81]],[[193,97],[181,98]]])line(x1,y1,x2,y2,'232944');
for(let i=0;i<42;i++){let j=rnd(1,rim.length-2),[x,y]=rim[j];rect(x+rnd(-7,5),y+rnd(-12,3),rnd(1,5),rnd(1,2),['7484a4','536692','262b4b'][rnd(0,2)],.83)}
for(const [x,y,w,h] of [[20,102,25,5],[24,97,17,5],[25,90,14,4],[174,100,27,6],[178,95,18,4]]) {
 rect(x,y,w,h,'273250');rect(x,y,w,1,'7089a3');rect(x+1,y+1,3,h-1,'465779');
}
const masonry=bitmap(pathMod.join(app,'art/thread/tiles.png'),[1254,1254]);
stamp(masonry,69,1,721,110,0,104,233,27,.96,.87);
rect(0,104,W,1,'87b6cb');rect(0,106,W,1,'3d527c',.85);
rect(0,116,W,15,'141b37',.44);rect(0,126,W,5,'15142d',.31);
for(let i=0;i<24;i++){let x=rnd(0,230);rect(x,103,rnd(1,4),rnd(1,2),['426c76','527783','91a5ad'][rnd(0,2)],.9)}
// A familiar hanging blue-and-white porcelain bell, close enough to study the break.
rect(143,9,4,8,'131a35');rect(144,10,3,10,'677493');rect(144,13,3,1,'a09092');
ellipse(146,21,7,4,'182440');ellipse(146,21,5,2,'8eaec3');
const body=[[135,24],[157,24],[162,28],[165,42],[166,55],[169,64],[174,71],[174,76],[168,80],[123,80],[117,76],[118,72],[124,65],[127,54],[128,36],[130,28]];
poly(body,'121d39');poly([[135,25],[156,25],[161,29],[164,43],[165,57],[168,65],[171,72],[118+1,72],[125,65],[129,54],[129,39],[132,29]],'a7bad7');
poly([[135,26],[146,26],[146,67],[124,68],[129,54],[132,36]],'c5d6e5');
poly([[149,26],[158,27],[161,32],[163,48],[164,62],[167,68],[151,67],[153,52],[153,37]],'7f98bb');
poly([[156,29],[161,32],[163,48],[164,60],[168,71],[160,70],[158,52],[158,40]],'596f9c');
ellipse(145,72,27,5,'657d9d');ellipse(145,71,25,2,'bfd4e7');ellipse(145,75,26,5,'30456c');ellipse(146,77,21,3,'17223b');
rect(144,76,3,7,'829ab9');rect(143,81,6,4,'485c81');rect(144,82,3,2,'adc4d8');
for(const [x,y,w] of [[134,29,23],[132,32,26],[126,63,38],[124,66,44]]) {line(x,y,x+w,y,'5579a6');for(let j=x+2;j<x+w;j+=5)rect(j,y+1,2,2,'6688b7')}
for(const [x,y] of [[136,44],[149,42],[157,53],[137,56],[150,59]]) {
 path([[x-3,y+4],[x,y+1],[x,y-4],[x+2,y-5]],'5378aa');
 for(let k=0;k<3;k++){let q=y-1+k*2;rect(x+(k%2?-3:2),q,2,1,'466ea1');rect(x+(k%2?-2:1),q-1,2,1,'6888b5')}
}
path([[150,25],[149,32],[152,38],[148,45],[150,51],[145,56],[144,64],[139,69],[138,76]],'453747',2);
path([[149,26],[148,32],[151,38],[147,45],[149,50],[144,56],[143,64],[138,70],[138,74]],'b89466');
rect(147,44,2,1,'f4c28b');rect(143,55,2,1,'e0a56e');
// Sparse wisteria against the nearer columns, with hand placed petals.
function flowers(x,y,clusters,dark=false){
 for(let i=0;i<clusters;i++){
  const dx=rnd(-8,8),d=rnd(6,21);
  line(x+dx,y,x+dx-3,y+d+3,dark?'394368':'4a4e72');
  for(let j=0;j<d;j+=3){
   const xx=x+dx-Math.floor(j/6)+(j%2),yy=y+j;
   const k=j>9?0:1;
   rect(xx-1,yy,2+k,2,dark?'62517e':'8c70ac');
   rect(xx+1,yy-1,1,1,dark?'9a75a5':'c7a1d6');
   if(j<11)rect(xx-1,yy+1,2,2,dark?'51406d':'665b9a');
  }
 }
}
path([[0,1],[15,4],[27,5],[35,9],[47,12]],'21243c',8);
flowers(18,5,6);flowers(33,8,5,true);flowers(168,19,4,true);flowers(182,31,3);
for(const [x,y] of [[45,50],[54,70],[174,47],[190,70],[74,54],[88,64],[28,99],[163,90],[203,80]]){
  rect(x,y,2,1,'d4a8ca',.76);rect(x+1,y+1,1,1,'9f80b8',.85);
}
// Nearby pottery and a low repair bench rather than skyline or protagonist close-up.
function pot(x,y,c1,c2){
 poly([[x+3,y],[x+9,y],[x+9,y+3],[x+12,y+6],[x+11,y+12],[x+9,y+14],[x+2,y+14],[x,y+12],[x,y+7],[x+3,y+3]],'17243e');
 poly([[x+3,y+1],[x+8,y+1],[x+8,y+4],[x+10,y+6],[x+10,y+12],[x+8,y+13],[x+3,y+13],[x+1,y+11],[x+2,y+6],[x+4,y+4]],c1);
 rect(x+1,y+7,9,2,c2);rect(x+2,y+10,2,1,c2);rect(x+5,y+8,2,4,c2);rect(x+8,y+10,2,1,c2);rect(x+2,y,7,1,'a6bac7');
}
ellipse(103,104,37,3,'10172d',.58);
pot(179,89,'7794ba','466895');pot(196,92,'7290a6','425b88');
rect(128,92,25,3,'99817a');rect(128,92,25,1,'c4aa8a');rect(131,95,2,9,'4d444f');rect(148,95,2,8,'4d444f');
rect(133,96,15,2,'615555');
rect(136,87,6,4,'d99781');rect(135,87,8,1,'efb28d');rect(135,90,8,1,'b37d71');rect(137,88,4,2,'ad464e');
// Unmodified character sprite; alpha-cropped and point-sampled at real pixel density.
const ori=bitmap(pathMod.join(app,'art/thread/cutscene_ori_idle.png'),[300,300]);
stamp(ori,92,101,114,195,89,57,27,46,1,1);
rect(91,99,21,1,'11172a',.18);
// Red sewing thread. Sparse highlights along the cord echo the character's hair bow.
path([[108,87],[115,89],[124,88],[133,85],[145,85],[150,89],[149,93],[143,96],[135,97],[130,100],[132,103],[139,104],[149,101],[157,99],[167,100],[171,103],[176,104]],'381c32',2);
path([[108,87],[115,89],[124,88],[133,85],[145,85],[150,89],[149,93],[143,96],[135,97],[130,100],[132,103],[139,104],[149,101],[157,99],[167,100],[171,103],[176,104]],'b44961');
path([[118,89],[125,88],[133,85],[141,85]],'ed7c81');path([[143,96],[136,97],[131,100]],'e87c74');
path([[108,86],[113,87],[127,82]],'253550',2);line(109,86,127,82,'c2d9df');line(122,83,127,82,'f3e9df');rect(108,85,2,1,'e6a695');
const sprout=(x,y,s)=>{path([[x,y],[x-3,y-s],[x-5,y-s-3]],'65868d');line(x-3,y-3,x+1,y-7,'65928a');rect(x-6,y-s-4,3,2,'9585bd');rect(x-7,y-s-5,2,1,'c5a1cb');rect(x,y-9,3,2,'9483b5')};
for(const [x,y,s] of [[15,104,9],[49,104,7],[61,103,9],[202,104,8],[220,104,9],[225,103,11]])sprout(x,y,s);
for(let i=0;i<26;i++){let x=rnd(0,229),y=rnd(105,125);if(i%3===0)rect(x,y,1,1,'a685b3',.75)}
const raw=Buffer.alloc((W*3+1)*H);
for(let y=0;y<H;y++)raw.set(p.slice(y*W*3,(y+1)*W*3),y*(W*3+1)+1);
const crc32=buf=>{let c=0xffffffff;for(const n of buf){c^=n;for(let i=0;i<8;i++)c=(c>>>1)^((c&1)?0xedb88320:0)}return(c^0xffffffff)>>>0};
const chunk=(name,data)=>{const type=Buffer.from(name),head=Buffer.alloc(8),end=Buffer.alloc(4);head.writeUInt32BE(data.length,0);head.set(type,4);end.writeUInt32BE(crc32(Buffer.concat([type,data])),0);return Buffer.concat([head,data,end])};
const header=Buffer.alloc(13);header.writeUInt32BE(W);header.writeUInt32BE(H,4);header.set([8,2,0,0,0],8);
const output=process.argv[2]||pathMod.join(app,'art/thread/title_journal_mooncourt.png');
writeFileSync(output,Buffer.concat([Buffer.from([137,80,78,71,13,10,26,10]),chunk('IHDR',header),chunk('IDAT',deflateSync(raw,{level:9})),chunk('IEND',Buffer.alloc(0))]));
console.log(`${output} ${W}x${H}`);
})();
