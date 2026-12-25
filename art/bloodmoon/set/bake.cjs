/* Original pixel-set baker. No third-party code, fonts or images.
  node art/bloodmoon/set/bake.cjs   — rebuild the stained-glass cloister layers. */
const fs=require('node:fs'),path=require('node:path'),zlib=require('node:zlib');
const out=__dirname;
const rgb=h=>[parseInt(h.slice(0,2),16),parseInt(h.slice(2,4),16),parseInt(h.slice(4,6),16),255];
const mix=(a,b,t)=>a.map((v,i)=>i===3?255:Math.round(v+(b[i]-v)*t));
const pal='0e101e 171725 242035 35273d 473047 614052 79505d 9b696f c18585 dba497 231e31 39283d 563446 784455 ab5664 da7880 57444c 816150 a9825c d3aa72 f2c993 182633 233542 314853 476467 728581 421f3d 713249 994251 bd5c60 f49b88'.split(' ').map(rgb);
const [ink,n1,n2,n3,n4,n5,n6,n7,n8,n9,lo,s1,s2,s3,rose,ruby,br0,br1,br2,br3,wax,wa0,wa1,wa2,wa3,wa4,bl0,bl1,bl2,bl3,bl4]=pal;
let seed=1; const rn=()=>((seed=(Math.imul(seed,1664525)+1013904223)>>>0)/4294967296);
const ri=(a,b)=>a+Math.floor(rn()*(b+1-a)), choose=a=>a[ri(0,a.length-1)];
const T=2*Math.PI;
class R {
 constructor(w,h){this.w=w;this.h=h;this.b=Buffer.alloc(w*h*4)}
 dot(x,y,col){x=Math.round(x);y=Math.round(y);if(x<0||y<0||x>=this.w||y>=this.h)return;let j=(y*this.w+x)*4;this.b[j]=col[0];this.b[j+1]=col[1];this.b[j+2]=col[2];this.b[j+3]=col[3]??255}
 rect(x,y,w,h,col){let x1=Math.max(0,Math.round(x)),y1=Math.max(0,Math.round(y)),x2=Math.min(this.w,Math.round(x+w)),y2=Math.min(this.h,Math.round(y+h));for(let j=y1;j<y2;j++)for(let i=x1;i<x2;i++)this.dot(i,j,col)}
 line(x,y,xx,yy,c,width=1){x=Math.round(x);y=Math.round(y);xx=Math.round(xx);yy=Math.round(yy);let dx=Math.abs(xx-x),dy=-Math.abs(yy-y),sx=x<xx?1:-1,sy=y<yy?1:-1,err=dx+dy;for(;;){this.rect(x,y,width,width,c);if(x===xx&&y===yy)break;let e=2*err;if(e>=dy){err+=dy;x+=sx}if(e<=dx){err+=dx;y+=sy}}}
 poly(v,c){let min=Math.max(0,Math.floor(Math.min(...v.map(p=>p[1])))),max=Math.min(this.h-1,Math.ceil(Math.max(...v.map(p=>p[1]))));for(let y=min;y<=max;y++){let k=[];for(let a=0,b=v.length-1;a<v.length;b=a++){let [x1,y1]=v[b],[x2,y2]=v[a];if((y1<=y+.5&&y+.5<y2)||(y2<=y+.5&&y+.5<y1))k.push(x1+(y+.5-y1)*(x2-x1)/(y2-y1))}k.sort((a,b)=>a-b);for(let i=0;i+1<k.length;i+=2)this.rect(Math.ceil(k[i]),y,Math.ceil(k[i+1])-Math.ceil(k[i]),1,c)}}
 el(x,y,rx,ry,c){for(let j=-ry;j<=ry;j++){let hw=Math.floor(rx*Math.sqrt(Math.max(0,1-(j/ry)**2)));this.rect(x-hw,y+j,hw*2+1,1,c)}}
 arc(x,y,rx,ry,start,end,c,d=1){let xx=x+rx*Math.cos(start),yy=y+ry*Math.sin(start),n=Math.ceil(Math.abs(end-start)*Math.max(rx,ry));for(let i=1;i<=n;i++){let a=start+(end-start)*i/n,px=x+rx*Math.cos(a),py=y+ry*Math.sin(a);this.line(xx,yy,px,py,c,d);xx=px;yy=py}}
 tex(x,y,w,h,n,cols){for(let i=0;i<n;i++){let a=ri(x,x+w),b=ri(y,y+h);let s=choose(cols),j=(b*this.w+a)*4;if(a<0||b<0||a>=this.w||b>=this.h||!this.b[j+3])continue;this.dot(a,b,mix([this.b[j],this.b[j+1],this.b[j+2]],s,.13))}}
}
const C=Array.from({length:256},(_,i)=>{for(let k=0;k<8;k++)i=(i&1)?(i>>>1)^0xedb88320:i>>>1;return i>>>0});
function png(r,file){function ch(name,b){const a=Buffer.from(name),p=Buffer.alloc(12+b.length);p.writeUInt32BE(b.length);a.copy(p,4);b.copy(p,8);let c=0xffffffff;for(const d of [a,b])for(const v of d)c=(c>>>8)^C[(c^v)&255];p.writeUInt32BE((c^0xffffffff)>>>0,p.length-4);return p}
let hdr=Buffer.alloc(13);hdr.writeUInt32BE(r.w);hdr.writeUInt32BE(r.h,4);hdr[8]=8;hdr[9]=6;let b=Buffer.alloc((1+r.w*4)*r.h);for(let y=0;y<r.h;y++)r.b.copy(b,y*(1+4*r.w)+1,y*r.w*4,(y+1)*r.w*4);fs.writeFileSync(path.join(out,file),Buffer.concat([Buffer.from('89504e470d0a1a0a','hex'),ch('IHDR',hdr),ch('IDAT',zlib.deflateSync(b,{level:9})),ch('IEND',Buffer.alloc(0))]))}
function spire(r,x,y,w,h,c,d){r.rect(x-w/2,y,w,h+100,c);r.poly([[x-w*.75,y],[x,y-w*2.8],[x+w*.7,y]],d);r.rect(x-1,y-w*2.9,2,8,d);r.rect(x-w*.62,y+3,w*1.24,3,d);for(let i=0;i<3;i++)r.rect(x-w*.31+i*w*.28,y+8,2,ri(5,12),mix(c,n7,.15))}
function horizon(r,id,mx){let top=choose([ink,n1]),horizon=id===3?wa2:mix(s2,bl1,.34);for(let y=0;y<r.h;y++){let t=Math.min(1,y/205),col=mix(top,horizon,t*.85);r.rect(0,y,r.w,1,col);for(let i=0;i<13;i++){let x=ri(0,r.w-1);r.rect(x,y,ri(2,12),1,mix(col,n5,rn()*.10))}}
for(let j=0;j<115;j++){let x=ri(1,r.w-2),y=ri(0,150);r.dot(x,y,mix(n5,n8,rn()*.5))}
let my=id===0?62:82,rad=id===0?29:id===2?20:16;
for(let rr=rad+18;rr>rad;rr-=2)r.el(mx,my,rr,rr,mix(mix(n2,s2,.35),bl1,(rad+18-rr)/32));
r.el(mx,my,rad,rad,bl2);r.el(mx-2,my-2,rad-2,rad-2,bl3);
for(let i=0;i<rad*12;i++){let xx=ri(-rad+2,rad-2),yy=ri(-rad+2,rad-2);if(xx*xx+yy*yy<=(rad-3)**2)r.rect(mx+xx,my+yy,1+(i%3),1,mix(bl3,choose([bl1,bl4]),rn()*.48))}r.arc(mx,my,rad,rad,-Math.PI*.96,-.17,bl4);
for(let i=0;i<14;i++){let y=ri(35,152),a=ri(-70,r.w-20),w=ri(45,143),b=ri(2,4);r.poly([[a,y],[a+w*.35,y-b],[a+w*.6,y-b-1],[a+w,y],[a+w*.72,y+1],[a+w*.15,y+1]],mix(n3,n5,.3))}
for(let j=0;j<3;j++){let c=mix(n3,n1,j*.35),v=138+j*25;let pts=[[-50,400]];for(let x=-50;x<r.w+40;x+=14)pts.push([x,v+Math.sin(x*.025+j)*9+ri(0,11)]);pts.push([r.w+40,400]);r.poly(pts,c);for(let x=-20;x<r.w+30;x+=ri(22,42)){let y=v+ri(-3,8);spire(r,x,y,ri(9,22),38,c,mix(c,n1,.13));r.rect(x-10,y+14,30,32,c)}}}
// Pointed cusp cut from two arcs, with a rib band of true masonry voussoirs.
const gothic=(t,h)=>Math.pow(1-Math.pow(Math.abs(t),1.10),.67)*h;
function arch(r,x,spring,half,rise,depth,c0,c1){for(let dx=-half;dx<=half;dx++){let t=dx/half,tip=spring-gothic(t,rise),shade=Math.floor((t+1)*12)%2===0?c0:c1;for(let b=0;b<depth;b++)r.dot(x+dx,tip+b,b===depth-1?ink:b===1?mix(shade,n7,.25):shade);if(Math.floor((t+1)*14)!==Math.floor((t+1-1/half)*14))r.rect(x+dx,tip+1,1,depth-1,mix(shade,ink,.6))}}
function pier(r,x,base,top,w,c0,c1){let h=base-top;r.rect(x-w/2,top,w,h,c0);r.rect(x-w/2,top,2,h,c1);r.rect(x+w*.24,top,w*.26,h,mix(c0,ink,.58));for(let i=0;i<h/11;i++){let y=top+i*11;r.rect(x-w*.5,y,w,1,mix(c0,ink,.46));r.rect(x-w*.45,y+1,w*.48,1,mix(c0,c1,.6))}
for(const [y,sz] of [[top,1.5],[top+3,1.27],[base-9,1.2],[base-5,1.55]]){r.rect(x-w*sz*.5,y,w*sz,3,c0);r.rect(x-w*sz*.5,y,w*sz,1,c1)}
r.rect(x-1,top+8,2,h-20,mix(c0,c1,.34))}
function cobbles(r,x,y,w,h,base,lit){r.rect(x,y,w,h,base);for(let yy=y;yy<y+h;yy+=7){let a=x-20+ri(0,12);while(a<x+w){let bw=ri(11,26),s=Math.max(x,a),e=Math.min(x+w,a+bw-1);if(e>s){let c=mix(lit,base,.53+rn()*.43);r.rect(s,yy,e-s,1,c);r.rect(s,yy,1,Math.min(6,y+h-yy),mix(ink,base,.5));if(rn()<.28)r.rect(s+2,yy+3,3,1,c)}a+=bw}}}
function stem(r,x,y,s,c,l){r.poly([[x,y],[x-3*s,y-s*4],[x-s*4,y-s*10],[x-s,y-s*8],[x,y-s*14],[x+2*s,y-s*8],[x+5*s,y-s*10],[x+4*s,y-s*4]],c);r.line(x,y,x,y-s*10,l)}
function pane(r,x,y,w,h,hue){ // Jewel-shaped stained glass shards, opaque glass only in lancet shape.
let base=y+h,half=w/2,shoulder=y+h*.33;for(let dx=-half;dx<=half;dx++){let top=Math.floor(shoulder-gothic(dx/half,shoulder-y));for(let yy=top;yy<base;yy++){let tile=(Math.floor((dx+yy)*.14)+2*Math.floor((yy-dx)*.135))%5,br=(1-(yy-y)/h)*.4;let c=mix(hue,[n4,s3,br2,n7,rose][(tile+5)%5],.17+br*.3);if(Math.abs((dx+yy)%13)<1||Math.abs((yy-dx)%11)<1)c=mix(c,lo,.62);r.dot(x+dx,yy,c)}}
arch(r,x,shoulder,Math.ceil(half),shoulder-y,3,s2,n5);r.rect(x-half,shoulder,2,base-shoulder,lo);r.rect(x+half-2,shoulder,2,base-shoulder,n4);r.rect(x,shoulder+5,1,h*.62,n5);r.rect(x-half-2,base,w+4,2,n5)}
function glassRose(r,x,y,rr){r.el(x,y,rr+6,rr+6,ink);r.el(x,y,rr+4,rr+4,n5);r.el(x,y,rr+2,rr+2,n3);r.el(x,y,rr,rr,bl0);for(let i=0;i<12;i++){let a=i*T/12,b=(i+1)*T/12,m=(a+b)/2;let pt=(t,s)=>[x+Math.cos(t)*rr*s,y+Math.sin(t)*rr*s];r.poly([pt(a,.22),pt(m,.48),pt(b,.22),pt(b,.75),pt(m,.94),pt(a,.75)],choose([bl1,bl2,s3]));r.line(...pt(a,.22),...pt(a,.91),n5);r.line(...pt(a,.75),...pt(m,.94),br1);r.line(...pt(m,.94),...pt(b,.75),n5);r.line(...pt(a,.27),...pt(m,.52),rose);r.line(...pt(b,.27),...pt(m,.52),n6)}r.el(x,y,rr*.22,rr*.22,br1);r.el(x,y,rr*.16,rr*.16,bl2);r.arc(x,y,rr+3,rr+3,-2.9,-.6,n7)}
function candle(r,x,y){r.rect(x-2,y+1,5,2,br0);r.rect(x,y-5,2,6,br3);r.dot(x,y-7,ruby);r.rect(x,y-6,1,2,wax)}
function candelabrum(r,x,y,s){r.rect(x-1,y-s,3,s,br0);r.rect(x,y-s+1,1,s-2,br2);r.rect(x-6,y,13,2,br0);for(let d of [-1,1]){r.line(x,y-s+10,x+9*d,y-s+4,br1,2);r.line(x+9*d,y-s+4,x+9*d,y-s-1,br2);candle(r,x+9*d,y-s-2)}candle(r,x,y-s-7)}
function chain(r,x,y,length){for(let i=0;i<length;i+=5){r.rect(x+(i%2),y+i,2,4,br0);r.dot(x+(i%2),y+i,br2)}}
function banner(r,x,y,w,h){r.line(x-4,y,x+w+4,y,br2,2);r.poly([[x,y+2],[x+w,y+2],[x+w,y+h-7],[x+w*.55,y+h],[x+w*.38,y+h-3],[x,y+h-8]],bl0);for(let i=2;i<w;i+=4)r.line(x+i,y+2,x+i,y+h-9,mix(bl0,bl1,.35+(i%3)*.14));r.line(x+2,y+3,x+2,y+h-8,br1);r.line(x+w-2,y+3,x+w-2,y+h-8,br0);stem(r,x+w/2,y+h*.55,.55,br1,br2)}
function church(r,x,y,w,h,bright=false){let low=bright?n3:n2,high=bright?n5:n4;
cobbles(r,x-w/2,y,w,h,low,high);r.poly([[x-w*.59,y+6],[x,y-w*.55],[x+w*.6,y+6]],low);r.line(x-w*.57,y+4,x,y-w*.55,high,2);r.line(x,y-w*.55,x+w*.56,y+3,n2,2);
for(let p of [-.36,-.2,.2,.36])pane(r,x+w*p,y+h*.14,Math.max(5,w*.10),h*.47,mix(s2,br0,.5));glassRose(r,x,y+h*.14,.135*w);r.rect(x-2,y-w*.61,3,w*.10,low)}
function bell(r,x,top,w){let h=Math.round(w*1.02),cx=x;chain(r,x,2,Math.max(0,top-5));r.arc(x,top,4,6,-Math.PI,0,br2,2);for(let y=0;y<h;y++){let t=y/h,s=w*(.13+.23*Math.sin(Math.PI*Math.min(1,t*1.3)*.5)+.14*t**6);for(let xx=-s;xx<=s;xx++){let gloss=Math.exp(-Math.pow((xx+s*.36)/(w*.12),2));r.dot(cx+xx,top+y,mix(mix(br0,br1,.28+t*.20),br2,gloss*.67))}}r.el(x,top+h,w*.52,3,br2);r.el(x,top+h+1,w*.45,2,ink);r.rect(x,top+h+1,2,4,br1);for(let frac of [.25,.35,.78,.86])r.arc(x,top+h*frac,w*(.13+.23*Math.min(1,frac*1.3)),2,0,Math.PI,br1);stem(r,x,top+h*.68,.45,br0,br2)}
function water(r,x,y,w,h){for(let j=0;j<h;j++){let c=mix(wa1,ink,Math.min(1,j/32));r.rect(x,y+j,w,1,c);for(let k=0;k<w/16;k++){let xx=x+ri(0,w-1),ww=ri(2,14);r.rect(xx,y+j,Math.min(ww,x+w-xx),1,mix(c,rn()<.25?rose:wa4,(1-j/h)*rn()*.42))}}}
function dome(r,x,y,w,c){r.el(x,y,w,w*.61,c);r.rect(x-w,y,w*2,40,c);r.rect(x-1,y-w*.61-9,2,12,c);r.line(x-5,y-w*.61-5,x+5,y-w*.61-5,c)}
function archBay(r,x,g,w,h,deep){pier(r,x-w/2,g,g-h*.58,deep?9:12,deep?n2:s1,deep?n3:n5);pier(r,x+w/2,g,g-h*.58,deep?9:12,deep?n2:s1,deep?n3:n5);outervault(r,x,g,w/2,h,deep?5:10,deep?n3:n4)}

function outervault(r,x,g,half,h,d,c){let y=g-h*.58,rise=h*.42,v=[];for(let side of [0,1]){let wx=half+(side?0:d),up=rise+(side?0:d*1.42);for(let j=0;j<=64;j++){let t=side?1-j/32:-1+j/32;v.push([x+t*wx,y-gothic(t,up)])}}
r.poly(v,c);for(let j=1;j<19;j++){let t=j/9.5-1,xx=x+t*(half+d*.2),yy=y-gothic(t,rise+d*.2);r.line(xx,yy,xx+t*d*.65,yy-d*(1-Math.abs(t)*.4),mix(c,ink,.48))}
arch(r,x,y,half,rise,2,mix(c,n7,.25),mix(c,n7,.16))}
function wallbay(r,x,base,w,h,id){
 let back=id===3?wa0:n2,stone=id===3?wa1:mix(n3,s2,.26);
 cobbles(r,x-w/2,base-h,w,h,back,mix(stone,n5,.27));
 for(let i=0;i<Math.floor(w*h*.04);i++){let xx=ri(Math.round(x-w*.5+1),Math.round(x+w*.5-4)), yy=ri(base-h+1,base-5);
 r.rect(xx,yy,ri(1,4),1,choose([mix(back,n5,.17),mix(back,ink,.27),mix(back,n3,.45)]))}
 let sp=base-h*.54,hw=w*.37,rise=h*.32;
 // The arched recess is stone-backed and darker than its voussoirs, never floating through scenery.
 let shell=[[x-hw,base],[x-hw,sp]];
 for(let q=0;q<=44;q++){let t=-1+q/22;shell.push([x+t*hw,sp-gothic(t,rise)])}shell.push([x+hw,base]);
 r.poly(shell,mix(back,ink,.42));outervault(r,x,base,hw,h*.89,4,stone);
 let pil=w*.055;pier(r,x-w*.45,base,base-h+5,pil,stone,mix(stone,n5,.4));
 // Carved capitals: individual curls, flowers and three fluted columns.
 for(let b of [base-11,base-h+11]){r.rect(x-w*.5,b,w,4,stone);r.line(x-w*.5,b,x+w*.5,b,mix(stone,n5,.55))}
}
function shaft(r,x,y,w,h,clr){
 // Dithered beams baked into the colored rear, deliberately behind the front piers.
 for(let j=0;j<h;j++){let t=j/h,px=x+t*w*.9,wd=w*(.18+t*.9),br=(1-t)*.27;for(let i=0;i<wd;i++){let xx=Math.round(px+i),yy=Math.round(y+j);if(xx<0||xx>=r.w||yy<0||yy>=r.h)continue;let k=(yy*r.w+xx)*4;if(!r.b[k+3]||(yy+xx*3)%4<2)continue;let a=(.16+Math.sin(Math.PI*i/wd)*.8)*br;r.dot(xx,yy,mix([r.b[k],r.b[k+1],r.b[k+2]],clr,a))}}
}
function altar(r,x,y,w,h){let lo=mix(n3,s1,.4),lit=mix(n5,br1,.45);
 for(let i=0;i<3;i++){let d=i*3;r.rect(x-w/2-d,y-i*2,w+2*d,2,i===2?n5:lo)}
 for(let s of [-.37,.37])pier(r,x+w*s,y-3,y-h+4,4,lo,lit);
 r.rect(x-w*.53,y-h,w*1.06,4,lo);r.rect(x-w*.53,y-h,w*1.06,1,lit);r.poly([[x-8,y-h+2],[x+8,y-h+2],[x+7,y-6],[x,y-3],[x-8,y-7]],bl0);r.line(x,y-h+4,x,y-8,br1);for(let k of [-.33,.28,.40])candle(r,x+w*k,y-h-1);
}
function furnishings(r,id,wid){
 if(id===1){
  for(let x=81;x<wid;x+=215){altar(r,x,226,51,17);let y=149;chain(r,x+42,13,56);let c=x+42;r.arc(c,73,13,4,0,Math.PI,br1,2);r.line(c-12,71,c,65,br0);r.line(c,65,c+12,71,br0);for(let dx of [-11,-5,5,11])candle(r,c+dx,73)}
 }else if(id===2){
  // Bronze axle and staggered pulleys; power path can be read from bell to weight.
  for(let x=28;x<wid;x+=158){let xx=x+12,y=128; r.arc(xx,y,10,10,0,T,br1,2);r.el(xx,y,3,3,br0);for(let i=0;i<4;i++){let a=i*T/4+.3;r.line(xx,y,xx+9*Math.cos(a),y+9*Math.sin(a),br0)}
   chain(r,xx-10,y,39);chain(r,xx+9,y,22);r.rect(xx-14,y+40,9,15,br0);r.rect(xx-13,y+41,2,12,br1);r.rect(xx+6,y+22,7,8,n4)}
 }else if(id===3){
  for(let x=15;x<wid;x+=152){r.rect(x,176,76,8,wa0);r.rect(x,177,76,2,wa2);r.rect(x+71,177,8,25,wa0);r.rect(x+73,180,2,22,wa2);for(let dx of [7,31,61]){r.rect(x+dx,174,3,12,br0);r.dot(x+dx,175,br2)}}
 }else if(id===4){
  for(let x=30;x<wid;x+=133){let y=206;altar(r,x+17,y+17,47,20);for(let j=0;j<4;j++){let xx=x-19+j*11;r.rect(xx,y-28,8,15,br0);r.rect(xx+1,y-26,6,10,bl0);r.rect(xx+3,y-23,2,3,br2);r.poly([[xx-1,y-28],[xx+4,y-34],[xx+9,y-28]],br1)}}
 }
}


function screen(r,x,y,rad,style=0){
 // Tilted ellipses for astronomical rings; sample at native pixels and fill join properly.
 let ell=(a,b,rot,col,d=1)=>{let xx=0,yy=0;for(let i=0;i<=150;i++){let t=i*T/150,u=a*Math.cos(t),v=b*Math.sin(t),x0=x+u*Math.cos(rot)-v*Math.sin(rot),y0=y+u*Math.sin(rot)+v*Math.cos(rot);if(i)r.line(xx,yy,x0,y0,col,d);xx=x0;yy=y0}};
 ell(rad,rad*.97,0,br0,3);ell(rad+1,rad*.97+1,0,br1);ell(rad,rad*.36,-.56,br2,2);ell(rad*.86,rad*.30,1.13,n6,2);ell(rad*.94,rad*.29,.16,br1,2);
 for(let j=0;j<24;j++){let a=j*T/24,l=j%3===0?5:2;r.line(x+(rad-l)*Math.cos(a),y+(rad-l)*Math.sin(a),x+rad*Math.cos(a),y+rad*Math.sin(a),br2)}
 r.el(x,y,rad*.24,rad*.24,bl1);r.arc(x,y,rad*.24,rad*.24,3.1,5.8,rose);r.rect(x-1,y-rad-7,2,9,br2);r.el(x,y,2,2,wax);
}
function scrollrack(r,x,y,w,h){
 cobbles(r,x,y,w,h,lo,s1);r.rect(x+1,y+2,w-2,h-2,mix(ink,n2,.4));let cell=(h-8)/4;
 for(let row=0;row<4;row++){let yy=Math.round(y+5+(row+1)*cell);r.rect(x+1,yy,w-2,3,br0);r.rect(x+1,yy,w-2,1,br1);let p=x+3;while(p<x+w-4){let bw=ri(2,7),bh=ri(5,Math.max(6,Math.floor(cell-4)));if(rn()>.16){let col=choose([br0,s2,bl0,n4,wa2]);r.rect(p,yy-bh,bw,bh,col);r.rect(p,yy-bh+2,bw-1,1,mix(col,br2,.58));if(rn()>.4)r.rect(p+1,yy-3,bw-2,1,br1)}p+=bw+ri(1,3)}}
 for(let xx of [x,x+w-3]){r.rect(xx,y,3,h,br0);r.rect(xx,y,1,h,br1)}
}
function pennant(r,x,y,w,h,dir,light){r.line(x-2,y-5,x-2,y+h+20,n4,2);r.line(x-2,y-4,x+w*dir,y-4,br0);r.poly([[x,y],[x+w*.49*dir,y+h*.12],[x+w*dir,y+h*.04],[x+w*.72*dir,y+h*.31],[x+w*.94*dir,y+h*.37],[x+w*.45*dir,y+h*.47],[x,y+h*.36]],light);
r.line(x,y,x+w*.48*dir,y+h*.12,mix(light,ruby,.3));r.line(x+w*.48*dir,y+h*.12,x+w*dir,y+h*.04,mix(light,n7,.3));r.el(x+w*.32*dir,y+h*.26,3,4,br1)}
function cloth(r,x,y,x1,y1,sag,c){const v=[];for(let j=0;j<=28;j++){let t=j/28;v.push([x+(x1-x)*t, y+(y1-y)*t+sag*Math.sin(t*Math.PI)])}for(let j=28;j>=0;j--){let t=j/28;v.push([x+(x1-x)*t, y+(y1-y)*t+sag*Math.sin(t*Math.PI)+9+Math.sin(t*14)*2])}r.poly(v,c);for(let i=0;i<28;i++)r.line(...v[i],...v[i+1],mix(c,n7,.24));for(let i=2;i<27;i+=3){r.line(...v[i],v[i][0]+2,v[i][1]+7,mix(c,n7,.18))}}
function coffin(r,x,y,w,h){let v=[[x-w*.5,y-h*.55],[x-w*.31,y-h],[x+w*.37,y-h],[x+w*.5,y-h*.58],[x+w*.40,y],[x-w*.41,y]];r.poly(v,br0);for(let i=0;i<6;i++)r.line(...v[i],...v[(i+1)%6],i<3?br2:n3);r.poly(v.map(([a,b])=>[x+(a-x)*.81,y-h*.1+(b-y)*.74]),s2);r.line(x-7,y-h*.52,x+8,y-h*.52,br1);r.line(x,y-h*.71,x,y-h*.31,br1)}
function mirror(r,x,y,w,h){const shell=(off,c)=>r.poly([[x,y-h],[x+w*.46-off,y-h*.71],[x+w*.46-off,y-10],[x+w*.28,y],[x-w*.29,y],[x-w*.46+off,y-10],[x-w*.46+off,y-h*.71]],c);
shell(0,br1);shell(3,wa0);
for(let i=0;i<5;i++){let dx=ri(-w*.23,-w*.07);r.line(x+dx,y-8,x+dx+w*.34,y-h*.69,choose([wa1,wa2,n4]),ri(1,3))}
r.line(x,y-h+3,x+w*.41,y-h*.70,n6);r.rect(x-4,y,8,7,br0);r.rect(x-w*.26,y+6,w*.52,3,br1)}
function forge(r,x,y,w,h){let l=x-w*.5;
cobbles(r,l,y-h,w,h,n3,n5);r.poly([[l-4,y-h],[x-w*.21,y-h*1.29],[x+w*.22,y-h*1.29],[l+w+4,y-h]],mix(br0,s2,.52));r.rect(x-w*.14,y-h*1.76,w*.28,h*.49,n2);r.rect(x-w*.2,y-h*1.78,w*.4,4,n4);
for(let t=0;t<w*.7;t++){let dx=t-w*.35,sh=Math.sqrt(Math.max(0,1-(dx/(w*.35))**2)),hh=22+sh*h*.23;for(let yy=0;yy<hh;yy++){let a=yy/hh,heat=Math.floor(((Math.sin(t*.4)+Math.sin(t*.9+2))*3+9));let flame=a>.45&&(hh-yy<heat+8);r.dot(x+dx,y-hh+yy,mix(bl0,flame?bl4:br2,flame?.48+rn()*.48:a*.67))}}
r.arc(x,y-17,w*.37,h*.30,Math.PI,T,br0,4);for(let dx=-w*.28;dx<w*.32;dx+=8)r.rect(x+dx,y-22,2,21,ink);r.rect(l-7,y,w+14,3,br1)}
function reliquary(r,x,y,w,h){r.rect(x-w*.6,y,w*1.2,3,n5);r.rect(x-w*.52,y-3,w*1.04,3,n3);for(let j of [-.42,.42])pier(r,x+w*j,y-3,y-h*.7,6,s1,br1);
r.poly([[x-w*.59,y-h*.66],[x,y-h],[x+w*.59,y-h*.66],[x+w*.48,y-h*.61],[x-w*.48,y-h*.61]],n4);r.line(x-w*.56,y-h*.68,x,y-h,n6,2);stem(r,x,y-h,.54,br1,br2);banner(r,x+w*.32,y-h*.68,w*.10,h*.45);
r.rect(x-w*.26,y-7,w*.52,5,n3);r.poly([[x-w*.18,y-8],[x-w*.10,y-h*.42],[x,y-h*.52],[x+w*.10,y-h*.41],[x+w*.20,y-8]],n5);r.el(x,y-h*.5,w*.075,h*.07,n7);r.poly([[x-w*.07,y-h*.48],[x-w*.04,y-h*.67],[x+w*.022,y-h*.55],[x+w*.08,y-h*.63],[x+w*.07,y-h*.48]],n7);r.line(x-w*.10,y-10,x-1,y-h*.4,n6)}
function extra(id,far,mid,near,w){
 if(id===5){ // The archivist's eight-tier scriptorium with rolling bronze ladder.
  for(let x=-20;x<w;x+=104){wallbay(mid,x+52,226,104,197,id);scrollrack(mid,x+5,91,96,115)}
  for(let x=42;x<w;x+=267){scrollrack(near,x+56,42,56,54);let y=226;near.line(x,y,x+39,67,br0,4);near.line(x+12,y,x+51,67,br1,3);for(let i=0;i<14;i++){let t=i/14;near.line(x+t*39,y-t*159,x+14+t*39,y-t*159,br1,2)}near.el(x+42,65,4,4,br1)}
  for(let x=18;x<w;x+=156){altar(near,x,225,47,18);near.rect(x-15,204,11,2,n7);near.rect(x-3,203,14,3,n6);chain(near,x,9,57);candle(near,x,68)}
 }else if(id===6){ // Wind-chime suspension span, loose ribbons frame an open sky.
  for(let x=-12;x<w;x+=183){pier(mid,x,250,95,12,n3,n5);mid.poly([[x-12,96],[x,64],[x+13,96]],n4);for(let z=0;z<=60;z++){let t=z/60,yy=93+46*Math.sin(t*Math.PI);mid.rect(x+t*183,yy,4,2,n4);if(z%5===0)mid.rect(x+t*183,yy,1,189-yy,n4)}mid.rect(x,188,183,4,n3);pennant(near,x+16,101,43,45,1,bl0)}
  for(let x=106;x<w;x+=119){for(let j=0;j<4;j++){let hh=ri(14,40);chain(near,x+j*5,74,hh);near.rect(x+j*5,74+hh,3,11+2*j,br1);near.dot(x+j*5,74+hh+2,br3)}}
 }else if(id===7){ // Glazier's workshop with unfinished leaded circular panel on trestles.
  for(let x=-8;x<w;x+=125){wallbay(mid,x+62,237,125,162,id);for(let j=0;j<3;j++)pane(mid,x+32+j*25,110+j%2*6,18,54,mix([wa2,bl1,br1][j],n4,.3))}
  for(let x=110;x<w;x+=258){near.line(x-8,210,x-39,146,br0,5);near.line(x+10,210,x+36,145,br1,4);near.rect(x-37,168,74,3,br1);glassRose(near,x,140,35);for(let i=0;i<5;i++){let xx=x-30+i*15;near.poly([[xx,192],[xx+15,187],[xx+9,195]],choose([bl1,wa3,br2]))}altar(near,x+72,222,63,23);pane(near,x+70,160,12,31,wa2);near.line(x+55,197,x+88,190,br2)}
 }else if(id===8){ // Funeral quay: chained ferry coffins reflected beneath a hoist.
  water(mid,0,182,w,164);for(let x=34;x<w;x+=ri(96,148)){pier(mid,x,231,161,8,n2,wa2);mid.rect(x-7,160,15,3,br0);mid.rect(x-11,176,75,4,n2);coffin(mid,x+35,176,52,14)}
  for(let x=25;x<w;x+=224){near.rect(x-2,70,7,157,br0);near.rect(x-2,70,1,152,br1);near.line(x,73,x+83,103,br0,6);near.line(x+2,143,x+60,97,br0,4);chain(near,x+70,101,55);coffin(near,x+70,172,51,14)}
  for(let x=19;x<w;x+=143){cloth(near,x,113,x+94,103,10,bl0);candelabrum(near,x,224,19)}
 }else if(id===9){ // Mirror ambulatory: lancet mirrors reflect cooler, offset geometry.
  for(let x=-28;x<w;x+=94){wallbay(mid,x+47,238,94,200,id);mirror(mid,x+48,190,47,99);pane(mid,x+46,63,8,26,wa3)}
  for(let x=78;x<w;x+=187){mirror(near,x,222,42,105);archBay(near,x+71,239,105,212,true);candle(near,x+24,219)}
 }else if(id===10){ // Observatory: Saturn-like armillary spheres and an open tiled dome.
  for(let x=15;x<w;x+=111){mid.poly([[x,192],[x+31,155],[x+51,154],[x+82,194]],n2);dome(mid,x+40,152,32,n3);pier(mid,x+40,202,159,14,n3,n4)}
  for(let x=101;x<w;x+=298){screen(near,x,120,46);near.poly([[x-6,161],[x+5,161],[x+18,216],[x-21,216]],br0);near.line(x-5,165,x-11,212,br1,2);near.rect(x-26,214,49,4,n5);for(let j of [-63,62])pier(near,x+j,226,175,8,s1,br1)}
  for(let x=32;x<w;x+=157){near.arc(x,10,99,59,0,Math.PI,n4,3);for(let i=0;i<6;i++){let xx=x-42+i*16;chain(near,xx,9,10+i%3*2)}}
 }else if(id===11){ // Iron-clad furnace and red-hot spillway, distinct from blood telegraphs.
  for(let x=-5;x<w;x+=121){cobbles(mid,x,39,122,194,n2,n4);mid.rect(x+24,64,43,9,br0);mid.rect(x+29,67,33,4,s1);for(let i=0;i<8;i++)mid.rect(x+28+i*4,67,2,4,br1)}
  for(let x=51;x<w;x+=171){forge(near,x,213,91,82+ri(0,16));chain(near,x+61,4,81);near.poly([[x+55,86],[x+66,86],[x+70,94],[x+52,94]],br0);near.rect(x+54,95,14,2,ruby);near.poly([[x+30,217],[x+59,215],[x+89,219],[x+44,221]],br1)}
  for(let x=0;x<w;x+=105){near.rect(x,30,109,9,br0);near.rect(x,31,109,1,br1);near.rect(x+8,27,6,15,br1)}
 }else if(id===12){ // Ash-veil votive court: voluminous silk under broken chapel masonry.
  for(let x=-28;x<w;x+=94){wallbay(mid,x+47,235,94,173,id);reliquary(mid,x+44,214,57,84)}
  for(let x=6;x<w;x+=148){cloth(near,x,58,x+117,89,34,mix(n4,n6,.35));cloth(near,x+28,66,x+124,90,20,mix(n3,n6,.35));chain(near,x+15,15,45);altar(near,x+54,222,69,24);for(let j=0;j<9;j++)candle(near,x+29+j*6,199-j%3*2)}
 }else if(id===13){ // Lunar lift pit, colossal gear with carved eclipse counterweight.
  for(let x=-11;x<w;x+=81){cobbles(mid,x,12,17,251,n2,n4);mid.line(x+6,40,x+74,93,n3,4);mid.line(x+5,133,x+75,96,n3,4);mid.rect(x,98,81,4,n3)}
  for(let x=74;x<w;x+=237){near.arc(x,104,34,34,0,T,br0,5);near.arc(x,104,31,31,0,T,br1,2);for(let i=0;i<14;i++){let a=i*T/14,dx=Math.cos(a),dy=Math.sin(a);near.rect(x+dx*35-2,104+dy*35-2,6,5,br0);if(i%2===0)near.line(x,104,x+dx*31,104+dy*31,br1,3)}near.el(x,104,7,7,br2);chain(near,x-35,104,61);chain(near,x+35,104,80);near.el(x-35,176,12,15,n4);near.arc(x-35,175,9,12,-2.6,1.6,n7);near.rect(x+27,183,18,25,br0);near.rect(x+29,184,3,22,br1)}
 }else if(id===14){ // Processional forecourt: the porcelain hare relic foreshadows the duel.
  for(let x=-28;x<w;x+=124){archBay(mid,x+60,244,124,198,false);pane(mid,x+60,77,21,67,bl1);banner(mid,x+18,73,17,67)}
  for(let x=177;x<w;x+=348){reliquary(near,x,218,96,166);for(let d of [-1,1]){candelabrum(near,x+d*62,221,43);pier(near,x+d*78,218,106,13,n3,n5);near.poly([[x+d*78-10,106],[x+d*78,79],[x+d*78+11,106]],n4);banner(near,x+d*90,109,13,60)}}
 }
}


/* Reclaimed materials from the approved, local boss room. Cuts are bespoke
   silhouettes, never a whole backdrop. Together they carry the room's carved
   stone, red silk and hand-painted highlights backward into the district. */
function decode(pathname){let b=fs.readFileSync(pathname),w=b.readUInt32BE(16),h=b.readUInt32BE(20);if(b[24]!==8||![2,6].includes(b[25]))throw Error('Expected RGB(A)8 chapel');let step=b[25]===6?4:3,i=8,parts=[];
while(i+12<=b.length){let n=b.readUInt32BE(i),t=b.subarray(i+4,i+8).toString();if(t==='IDAT')parts.push(b.subarray(i+8,i+8+n));i+=12+n}let raw=zlib.inflateSync(Buffer.concat(parts)),r=new R(w,h),stride=w*step,last=Buffer.alloc(stride),off=0;
for(let y=0;y<h;y++){let f=raw[off++],row=Buffer.alloc(stride);for(let x=0;x<stride;x++){let a=x>=step?row[x-step]:0,c=x>=step?last[x-step]:0,bb=last[x],p=a+bb-c,da=Math.abs(p-a),db=Math.abs(p-bb),dc=Math.abs(p-c);let g=f===0?0:f===1?a:f===2?bb:f===3?(a+bb)>>1:da<=db&&da<=dc?a:db<=dc?bb:c;row[x]=(raw[off++]+g)&255}for(let x=0;x<w;x++){let q=x*step;r.dot(x,y,[row[q],row[q+1],row[q+2],step===4?row[q+3]:255])}last=row}return r}
const chapel=decode(path.resolve(out,'../../crimson_chapel/boss/chapel.png'));
const relics={
 column:[93,30,48,187,[[0,0],[47,0],[45,8],[42,11],[39,23],[37,28],[37,137],[43,141],[43,148],[46,151],[46,185],[3,185],[3,155],[7,150],[7,145],[10,141],[10,27],[7,23],[7,15],[3,12]]],
 drape:[139,54,33,104,[[1,0],[32,0],[29,87],[25,96],[23,91],[18,103],[13,94],[10,99],[6,91]]],
 bust:[169,149,85,70,[[0,67],[6,61],[12,56],[16,48],[17,39],[22,26],[24,15],[29,11],[34,8],[38,2],[47,0],[49,5],[48,8],[57,8],[65,13],[77,13],[80,17],[78,22],[77,48],[81,52],[82,57],[80,62],[84,65],[84,69]]],
 altar:[284,156,80,61,[[0,60],[0,53],[5,52],[6,30],[2,27],[2,23],[13,23],[14,15],[15,13],[16,16],[17,22],[50,22],[51,18],[52,12],[53,18],[54,22],[62,22],[62,9],[64,7],[65,19],[68,23],[75,23],[75,27],[70,29],[71,51],[76,52],[76,56],[79,58]]],
 hatch:[414,97,37,123,[[1,122],[1,29],[5,20],[12,11],[19,1],[26,13],[32,20],[36,29],[36,122]]],
 wynd:[22,95,72,122,[[0,120],[0,60],[1,42],[9,28],[16,20],[27,9],[36,1],[48,11],[60,25],[68,40],[70,52],[70,120]]],
 medallion:[227,7,146,141,'ellipse'],
 saint:[26,49,40,55,[[2,52],[4,25],[10,14],[13,6],[23,1],[30,6],[36,18],[38,35],[37,52]]]
};
function inside(poly,x,y){let inside=false;for(let a=0,b=poly.length-1;a<poly.length;b=a++){let [u,v]=poly[a],[q,t]=poly[b];if((v>y)!==(t>y)&&x<(q-u)*(y-v)/(t-v)+u)inside=!inside}return inside}
function piece(to,key,dx,dy,scale,shade,flip=false){const [sx,sy,w,h,shape]=relics[key];let ww=Math.round(w*scale),hh=Math.round(h*scale);for(let j=0;j<hh;j++)for(let k=0;k<ww;k++){let xx=Math.min(w-1,Math.floor((flip?ww-1-k:k)/scale)),yy=Math.min(h-1,Math.floor(j/scale));if(shape==='ellipse'?((xx-w*.5)/(w*.5))**2+((yy-h*.5)/(h*.5))**2>1:!inside(shape,xx+.5,yy+.5))continue;let off=((sy+yy)*chapel.w+sx+xx)*4,col=chapel.b.subarray(off,off+3);to.dot(dx+k,dy+j,mix(col,shade,.13))}}
function spolia(m,n,id,w){
switch(id){
 case 0:for(let x of [0,386,690])piece(n,'column',x,103,.68,n3);piece(m,'wynd',474,115,.72,n4);break;
 case 1:for(let x of [9,330,667]){piece(n,'column',x,28,1.05,n3);piece(n,'drape',x+49,65,.73,s2);piece(m,'bust',x+135,170,.73,n3)}piece(m,'medallion',468,30,.68,s2);break;
 case 2:for(let x of [32,513])piece(m,'column',x,103,.65,br0);break;
 case 3:for(let x of [90,420,719])piece(m,'hatch',x,127,.75,wa2);piece(n,'bust',582,168,.81,wa2);break;
 case 4:for(let x of [17,341]){piece(m,'saint',x+55,82,1.0,n4);piece(n,'altar',x+56,171,.84,n3);piece(n,'drape',x+15,74,.65,br1)}break;
 case 5:for(let x of [112,436,705]){piece(n,'column',x,102,.67,br0);piece(n,'saint',x+64,48,.62,br1)}break;
 case 6:for(let x of [187,471])piece(m,'wynd',x,96,.69,n4);break;
 case 7:piece(n,'medallion',335,104,.50,wa2);piece(m,'drape',154,90,.75,s2);piece(n,'drape',567,89,.75,s1);break;
 case 8:piece(n,'bust',319,127,.66,wa2);piece(m,'hatch',654,105,.72,wa1);break;
 case 9:for(let x of [100,394,687]){piece(n,'column',x,78,.8,wa1);piece(m,'hatch',x+44,92,.79,wa2,true)}break;
 case 10:piece(m,'medallion',201,24,.45,wa2);piece(n,'bust',497,164,.83,n4);break;
 case 11:piece(m,'wynd',132,93,.71,br0);piece(n,'column',482,98,.68,br0);break;
 case 12:for(let x of [44,303,654]){piece(n,'bust',x,149,1.05,n4);piece(n,'drape',x+54,54,.79,n4,true)}break;
 case 13:for(let x of [155,515])piece(m,'hatch',x,65,1.03,n4);break;
 case 14:for(let x of [29,340,638]){piece(n,'column',x,41,.97,n3);piece(n,'drape',x+45,63,.88,s1);piece(m,'saint',x+74,97,.82,n3);piece(n,'altar',x+79,169,.89,n3)}break;
}}

const widths=[760,920,680,850,680,830,840,790,880,815,810,850,775,710,760], names=['gate','nave','belfry','cistern','vestry','archives','windbridge','glazier','quay','mirrors','observatory','forge','ashaltar','moonlift','forecourt'];
function scene(id){seed=35671+id*1447;let wid=widths[id],rh=430;
let far=new R(wid,rh);horizon(far,id,[206,596,286,632,210,110,215,412,355,98,123,680,288,293,477][id]);
// Mid group is transparent between architecture and shares a visual vocabulary, not a tile repeat.
let mid=new R(wid,rh),near=new R(wid,rh);
if(id===1||id===4){let bw=id===1?106:92;for(let x=id===1?-20:-10;x<wid+bw;x+=bw)wallbay(mid,x,240,bw,id===1?194:164,id)}
if(id===3){for(let x=-10;x<wid+85;x+=81)wallbay(mid,x,213,81,90,id)}
if(id===2){for(let x=22;x<wid+120;x+=238){let px=x+11;cobbles(mid,px,66,44,205,n2,n4);pane(mid,px+20,84,20,66,s2)}}
if(id>=5){extra(id,far,mid,near,wid)}else if(id===0){
 church(mid,520,120,115,98,true);dome(mid,369,153,28,n3);spire(mid,418,120,19,75,n3,n4);spire(mid,634,91,24,90,n3,n4);
 for(let x=-14;x<wid+40;x+=58){archBay(mid,x,250,58,75,true);mid.rect(x-32,165,64,6,n3);mid.rect(x-32,165,64,1,n5)}
 // Fragmentary outer gatehouse on the left; intact flying buttresses mark the right.
 for(let x of [15,140,405,688]){let h=x===140?79:ri(45,91);pier(near,x,238,h,20,s1,n5);near.poly([[x-13,h+1],[x,h-27],[x+12,h+1]],s1);near.line(x-12,h,x,h-26,n6);stem(near,x,h-29,.57,n4,br1)}
 arch(near,76,118,61,61,11,n4,n3);arch(near,550,152,145,72,7,n3,s1);banner(near,121,112,16,52);
 for(let x=5;x<wid;x+=ri(21,33)){near.line(x,219,x,ri(191,203),n2,2);near.poly([[x-3,197],[x,190],[x+3,197]],n4)}
 near.rect(0,210,wid,2,n3);near.rect(0,217,wid,2,n5);
}else if(id===1){
 for(let x=-20;x<wid+30;x+=106){archBay(mid,x,247,102,207,true);for(let a of [-19,0,19])pane(mid,x+a,91+(Math.abs(a)>0?18:0),15,69-(Math.abs(a)>0?18:0),s2)}
 glassRose(mid,282,83,34);glassRose(mid,700,79,27);
 for(let x=-26;x<wid+42;x+=157){archBay(near,x,244,157,270,false);let p=x+60;if(p>0)banner(near,p,66,15,55+ri(-4,13));}
 for(let x=44;x<wid;x+=148){candelabrum(near,x,224,22);near.poly([[x+12,218],[x+36,211],[x+64,211],[x+65,215],[x+48,221],[x+19,222]],s1);near.line(x+20,218,x+51,213,br0,2)}
}else if(id===2){
 for(let x=20;x<wid+40;x+=119){pier(mid,x,280,-8,15,n2,n4);for(let y=55;y<225;y+=53){mid.line(x,y,x+119,y+40,n4,4);mid.line(x,y+40,x+119,y,n3,5);mid.line(x,y+40,x+119,y+40,n3,4)}}
 for(let x=57;x<wid+50;x+=177){near.rect(x-53,9,105,6,br0);near.rect(x-54,9,107,2,br1);near.line(x-49,34,x-22,13,br0,4);near.line(x+18,12,x+48,35,br0,4);bell(near,x,ri(33,62),ri(24,40));chain(near,x-36,11,ri(110,160));}
 for(let j=0;j<4;j++){let x=85+j*184;near.line(x,183,x+37,149,n3,4);near.line(x-45,183,x,183,n4,4)}
 arch(near,334,50,65,72,8,n4,n3);
}else if(id===3){
 for(let x=-10;x<wid+35;x+=81){archBay(mid,x,237,81,78,true);cobbles(mid,x-40,136,81,16,n3,n5);mid.rect(x-40,134,81,2,n5)}
 for(let x=85;x<wid;x+=ri(135,196)){let y=153;for(let j=0;j<14;j++){let h=ri(33,59);mid.rect(x+j,y,1,h,choose([wa1,wa2,wa3,wa2]));}mid.el(x+6,y+54,14,3,wa2)}
 water(mid,0,210,wid,98);for(let x=-21;x<wid+20;x+=147){archBay(near,x,286,147,280,false);near.rect(x-68,122,13,40,s1);chain(near,x-60,162,34)}
 let xx=389;near.arc(xx,128,48,48,0,T,br0,4);near.arc(xx,128,45,45,0,T,br1);for(let a=0;a<T;a+=T/10){near.line(xx,128,xx+45*Math.cos(a),128+45*Math.sin(a),br0,3);near.dot(xx+45*Math.cos(a),128+45*Math.sin(a),br2)}for(let v=0;v<12;v++){let a=v*T/12,xc=xx+46*Math.cos(a),yc=128+46*Math.sin(a);near.poly([[xc-4,yc-4],[xc+5,yc-2],[xc+7,yc+2],[xc-2,yc+3]],br0);near.rect(xc,yc,2,1,br2)}near.rect(xx,125,64,8,wa0);near.rect(xx,125,64,1,wa2);near.el(xx,128,8,8,br1);near.el(xx,128,4,4,n4);
 for(let x=0;x<wid;x+=ri(6,14)){near.line(x,232,x+ri(-2,3),ri(219,229),wa1)}
}else{
 for(let x=-10;x<wid+40;x+=92){archBay(mid,x,246,90,211,true);cobbles(mid,x-28,133,56,88,n2,n4);near.rect(x-32,201,65,3,n3);for(let y=149;y<199;y+=17){mid.rect(x-23,y+9,49,3,br0);for(let j=0;j<ri(4,7);j++){let dx=ri(-20,18);mid.rect(x+dx,y+ri(-3,2),ri(2,4),8,choose([s2,br0,n4]));}}}
 church(mid,330,117,82,74,true);near.rect(208,109,110,70,lo);for(let i=0;i<19;i++){let x=211+i*5,h=27+Math.abs(9-i)*4+8*Math.cos(i*.9);near.rect(x,109-h,4,h+51,br0);near.rect(x,110-h,1,h+48,br2);near.el(x+2,109-h,2,1,n3);near.line(x,120,x+3,117,ink)}near.rect(202,156,121,4,br1);near.rect(206,162,113,4,br0);for(let x=211;x<316;x+=4)near.rect(x,161,3,2,n7);
 for(let x of [40,170,425,590]){archBay(near,x,246,110,234,false);candelabrum(near,x+13,218,25)}
}
furnishings(near,id,wid);
if(id===1||id===4){for(let x=id===1?20:75;x<wid;x+=139)shaft(mid,x,103,47,116,ruby)}
if(id===3){for(let x=0;x<wid;x+=127)shaft(mid,x,155,51,65,wa4)}
spolia(mid,near,id,wid);
for(let r of [far,mid,near])r.tex(0,0,wid-1,Math.min(280,rh-1),wid*8,[ink,n8,s3,br1]);png(far,names[id]+'_sky.png');png(mid,names[id]+'_rear.png');png(near,names[id]+'_stone.png')}
for(let id=0;id<15;id++)scene(id);