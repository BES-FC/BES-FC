// Original night-stadium backgrounds for BES FC TikToks, drawn on a canvas in the brand purple.
// No photos, so there is nothing to license or credit. Returns browser-side JS that draws scene `name`
// into <canvas id=bg> once; the video then slowly zooms it (see make_tiktok.js).
module.exports = (name) => `(function(){
const cv=document.getElementById('bg'), x=cv.getContext('2d'), W=1080, H=1920;
let s=${[...name].reduce((a, c) => a * 31 + c.charCodeAt(0), 7) % 99991};
const rnd=()=>(s=(s*16807)%2147483647)/2147483647;
const P='181,98,216';
function sky(){
  const g=x.createLinearGradient(0,0,0,H); g.addColorStop(0,'#12061c'); g.addColorStop(.55,'#1d0a2b'); g.addColorStop(1,'#07030b');
  x.fillStyle=g; x.fillRect(0,0,W,H);
}
function glow(cx,cy,r,a,c=P){const g=x.createRadialGradient(cx,cy,0,cx,cy,r); g.addColorStop(0,'rgba('+c+','+a+')'); g.addColorStop(1,'rgba('+c+',0)'); x.fillStyle=g; x.fillRect(cx-r,cy-r,2*r,2*r);}
function lights(cx,cy,cols,rows,sz){ // floodlight bank on a mast
  x.fillStyle='#2a1838'; x.fillRect(cx-6,cy,12,H*.5);
  x.fillStyle='#1b0f26'; x.fillRect(cx-cols*sz/2-10,cy-rows*sz/2-10,cols*sz+20,rows*sz+20);
  for(let i=0;i<cols;i++)for(let j=0;j<rows;j++){const px=cx-cols*sz/2+i*sz+sz/2, py=cy-rows*sz/2+j*sz+sz/2;
    glow(px,py,sz*1.4,.5,'255,240,255'); x.fillStyle='#fff'; x.beginPath(); x.arc(px,py,sz*.32,0,7); x.fill();}
  glow(cx,cy,sz*cols*2.2,.35);
}
function beam(x0,y0,x1,y1,w,a){const g=x.createLinearGradient(x0,y0,x1,y1); g.addColorStop(0,'rgba(240,220,255,'+a+')'); g.addColorStop(1,'rgba(240,220,255,0)');
  x.fillStyle=g; x.beginPath(); x.moveTo(x0,y0); x.lineTo(x1-w,y1); x.lineTo(x1+w,y1); x.closePath(); x.fill();}
function crowd(y0,y1,curve){ // seat tiers with crowd specks
  for(let y=y0;y<y1;y+=3){const t=(y-y0)/(y1-y0); for(let k=0;k<90;k++){const px=rnd()*W, py=y+curve*Math.pow((px-W/2)/(W/2),2);
    const l=20+rnd()*45*(1-t*.5); x.fillStyle='hsla('+(270+rnd()*40)+','+(30+rnd()*40)+'%,'+l+'%,'+(.5+rnd()*.5)+')'; x.fillRect(px,py,2+rnd()*3,2+rnd()*3);}}
  for(let k=0;k<160;k++){const px=rnd()*W, py=y0+rnd()*(y1-y0); x.fillStyle='rgba(255,255,255,'+(.3+rnd()*.6)+')'; x.beginPath(); x.arc(px,py,1+rnd()*2.5,0,7); x.fill();} // phone lights
}
function pitch(top,horizonW){ // perspective pitch from y=top to bottom
  const b=H, l0=W/2-horizonW/2, r0=W/2+horizonW/2, L=-W*1.2, R=W*2.2;
  for(let i=0;i<14;i++){const t0=i/14, t1=(i+1)/14, f=(t)=>top+(b-top)*Math.pow(t,1.8);
    const y0=f(t0), y1=f(t1), lx=(y)=>l0+(L-l0)*(y-top)/(b-top), rx=(y)=>r0+(R-r0)*(y-top)/(b-top);
    x.fillStyle=i%2?'#2c5a35':'#34693e'; x.beginPath(); x.moveTo(lx(y0),y0); x.lineTo(rx(y0),y0); x.lineTo(rx(y1),y1); x.lineTo(lx(y1),y1); x.fill();}
  const g=x.createLinearGradient(0,top,0,b); g.addColorStop(0,'rgba('+P+',.35)'); g.addColorStop(.6,'rgba(20,8,30,.15)'); g.addColorStop(1,'rgba(8,3,12,.45)');
  x.fillStyle=g; x.fillRect(0,top,W,b-top);
  x.strokeStyle='rgba(255,255,255,.8)'; x.lineWidth=4;
  x.beginPath(); x.moveTo(l0+40,top+6); x.lineTo(r0-40,top+6); x.stroke();
  const cy=top+(b-top)*.42; x.beginPath(); x.moveTo(0,cy); x.lineTo(W,cy); x.stroke();
  x.beginPath(); x.ellipse(W/2,cy,250,70,0,0,7); x.stroke();
  x.beginPath(); x.arc(W/2,cy,6,0,7); x.fillStyle='#fff'; x.fill();
}
function net(){
  x.strokeStyle='rgba(230,210,245,.22)'; x.lineWidth=2;
  for(let i=-30;i<60;i++){x.beginPath(); x.moveTo(i*40,0); x.quadraticCurveTo(i*40+60,H*.5,i*40-80+i*4,H); x.stroke();}
  for(let j=0;j<60;j++){const y=j*36; x.beginPath(); x.moveTo(0,y); x.quadraticCurveTo(W/2,y+50*Math.sin(j*.3),W,y+10); x.stroke();}
}
function grain(){ for(let k=0;k<9000;k++){x.fillStyle='rgba(255,255,255,'+(rnd()*.05)+')'; x.fillRect(rnd()*W,rnd()*H,2,2);} }
function vignette(){const g=x.createRadialGradient(W/2,H*.45,H*.2,W/2,H*.45,H*.8); g.addColorStop(0,'rgba(0,0,0,0)'); g.addColorStop(1,'rgba(5,2,8,.85)'); x.fillStyle=g; x.fillRect(0,0,W,H);}

sky();
if('${name}'==='stadium'){
  crowd(520,1060,-60); glow(W/2,300,700,.35);
  beam(140,240,W*.62,1500,260,.16); beam(W-140,240,W*.38,1500,260,.16);
  lights(140,240,4,3,34); lights(W-140,240,4,3,34);
  pitch(1060,1400);
}else if('${name}'==='pitch'){
  glow(W/2,0,900,.4); crowd(160,560,-30);
  beam(W/2,60,W/2,1600,520,.12); lights(W/2,90,6,2,30);
  pitch(560,1500);
}else{ // 'net': behind the goal, looking out at the floodlights
  crowd(300,900,-40); beam(220,170,W*.7,1500,300,.2); beam(W-220,170,W*.3,1500,300,.2);
  lights(220,170,4,3,30); lights(W-220,170,4,3,30); glow(W/2,700,900,.25);
  pitch(900,1600); net();
}
grain(); vignette();
})();`;
