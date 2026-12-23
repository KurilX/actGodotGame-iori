// Deterministic transparent sprite cels. Draw on a 100×100 nearest-neighbour pixel grid.
// Curves are artist-authored polygons and swept ribbons, never traced from old raster data.
const {deflateSync}=require('node:zlib'),fs=require('node:fs');
function png(w,h,buf) {
 const raw=Buffer.alloc(h*(w*4+1)); for(let y=0;y<h;y++)buf.copy(raw,y*(w*4+1)+1,y*w*4,(y+1)*w*4);
 const crc=b=>{let v=-1;for(const n of b){v^=n;for(let i=0;i<8;i++)v=(v>>>1)^((v&1)?0xedb88320:0);}return (v^-1)>>>0};
 function chunk(s,b){let n=Buffer.alloc(b.length+12);n.writeUInt32BE(b.length);n.write(s,4);b.copy(n,8);n.writeUInt32BE(crc(n.subarray(4,-4)),n.length-4);return n}
 const d=Buffer.alloc(13);d.writeUInt32BE(w);d.writeUInt32BE(h,4);d[8]=8;d[9]=6;
 return Buffer.concat([Buffer.from('89504e470d0a1a0a','hex'),chunk('IHDR',d),chunk('IDAT',deflateSync(raw,{level:9})),chunk('IEND',Buffer.alloc(0))]);}
class Cel{
 constructor(){this.n=100;this.b=Buffer.alloc(this.n*this.n*4);this.M=[[1,0,0,1,0,0]];}
 push(x,y,deg=0,scale=1){let t=deg*Math.PI/180,c=Math.cos(t)*scale,s=Math.sin(t)*scale;let [a,b,d,e,u,v]=this.M.at(-1);this.M.push([a*c+d*s,b*c+e*s,d*c-a*s,e*c-b*s,a*x+d*y+u,b*x+e*y+v]);}
 pop(){this.M.pop();}
 xy(x,y){let [a,b,c,d,e,f]=this.M.at(-1);return [a*x+c*y+e,b*x+d*y+f];}
 poly(col,pts){if(typeof pts==='string')pts=pts.trim().split(/\s+/).map(p=>p.split(',').map(Number));pts=pts.map(p=>this.xy(...p));let rgb=parseInt(col,16);
 const lo=Math.max(0,Math.floor(Math.min(...pts.map(p=>p[1])))),hi=Math.min(this.n-1,Math.ceil(Math.max(...pts.map(p=>p[1]))));
 for(let y=lo;y<=hi;y++){const q=y+.5,h=[];for(let i=0,j=pts.length-1;i<pts.length;j=i++){let [x1,y1]=pts[i],[x2,y2]=pts[j];if((y1>q)==(y2>q))continue;h.push(x1+(q-y1)*(x2-x1)/(y2-y1));}
 h.sort((a,b)=>a-b);for(let i=0;i<h.length;i+=2)for(let x=Math.max(0,Math.ceil(h[i]-.5));x<Math.min(this.n,Math.ceil(h[i+1]-.5));x++){let j=(y*this.n+x)*4;this.b[j]=rgb>>16;this.b[j+1]=(rgb>>8)&255;this.b[j+2]=rgb&255;this.b[j+3]=255;}}}
 // A strip varies in thickness along an authored gesture line. We retain hard pixel clusters.
 strip(col,p,w){let a=[],b=[];for(let i=0;i<p.length;i++){let L=p[Math.max(0,i-1)],R=p[Math.min(p.length-1,i+1)],dx=R[0]-L[0],dy=R[1]-L[1],len=Math.hypot(dx,dy)||1,s=w[i]/len;
 a.push([p[i][0]-dy*s,p[i][1]+dx*s]);b.push([p[i][0]+dy*s,p[i][1]-dx*s]);}this.poly(col,a.concat(b.reverse()));}
 data(){let b=Buffer.alloc(300*300*4);for(let y=0;y<300;y++)for(let x=0;x<300;x++){
 const sy=Math.floor((y+1)/3);if(sy>99)continue;let j=(sy*100+(x/3|0))*4;this.b.copy(b,(y*300+x)*4,j,j+4);}return png(300,300,b);}
}
module.exports={Cel,png};
