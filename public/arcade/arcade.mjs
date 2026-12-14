import {calendar,session,start,pause,steer,advance,directions} from './engine.mjs';

const $=id=>document.getElementById(id);
const root=document.documentElement, field=$('field'), ctx=field.getContext('2d');
const base=document.createElement('canvas'), paint=base.getContext('2d');
const theme=matchMedia('(prefers-color-scheme: light)');
const quiet=matchMedia('(prefers-reduced-motion: reduce)');
const bestKey='midnight.arcade.best';
const read=key=>{try{return localStorage.getItem(key)}catch{return null}};
function store(key,value){try{localStorage.setItem(key,value)}catch{/* private browsing */}}
let game, points=[], pitch, dpr, palette, frame=0, last=0, flashes=[];
let best=Math.max(0,Number(read(bestKey))||0);
let audio,sound=false;
function tone(hz,duration=.09){
  if(!audio||!sound)return;
  const t=audio.currentTime, osc=audio.createOscillator(), gain=audio.createGain();
  osc.type='sine';osc.frequency.value=hz;
  gain.gain.setValueAtTime(.0001,t);gain.gain.exponentialRampToValueAtTime(.065,t+.007);
  gain.gain.exponentialRampToValueAtTime(.0001,t+duration);
  osc.connect(gain).connect(audio.destination);
  osc.start();osc.stop(t+duration+.01);
}
$('sound').onclick=()=>{
  try{
    audio??=new AudioContext(); audio.resume();
    sound=!sound;$('sound').setAttribute('aria-pressed',String(sound));
    tone(700);
  }catch{$('sound').disabled=true}
};
function setTheme(mode){
  root.dataset.theme=mode;
  const style=getComputedStyle(root);
  palette=Object.fromEntries(['muted','accent','dot','c0','c1','c2','c3','c4'].map(k=>[k,style.getPropertyValue('--'+k).trim()]));
  if(game)resize();
}
setTheme(read('midnight.arcade.theme')||(theme.matches?'light':'dark'));
theme.onchange=()=>{if(!read('midnight.arcade.theme'))setTheme(theme.matches?'light':'dark')};
$('theme').onclick=()=>{
  const next=root.dataset.theme==='dark'?'light':'dark';
  store('midnight.arcade.theme',next);setTheme(next);
};

function rect(c,x,y,w,h,r,fill){
  c.beginPath();c.roundRect(x,y,w,h,r);c.fillStyle=fill;c.fill();
}
function circle(c,x,y,r,fill){
  c.beginPath();c.arc(x,y,r,0,Math.PI*2);c.fillStyle=fill;c.fill();
}
// A miniature golden survey pod. Its two fins and visor show the current heading.
function pod(c,x,y,size,dir,boost){
  c.save();c.translate(x,y);c.rotate({up:-Math.PI/2,down:Math.PI/2,left:Math.PI,right:0}[dir]);
  c.scale(size/24,size/24);
  if(boost){
    c.beginPath();c.moveTo(-7,-3);c.lineTo(-14-boost*5,0);c.lineTo(-7,3);
    c.fillStyle='#78ddff';c.fill();
  }
  c.strokeStyle='#233048';c.lineWidth=1.3;
  for(const side of [-1,1]){
    rect(c,-10,side*7-2.6,9,5.2,2,'#ffac37');c.stroke();
  }
  rect(c,-8.8,-8.6,18.9,17.2,7.3,'#ffda54');c.stroke();
  rect(c,-5,-7.4,10,1.9,1,'#fff5ad');
  rect(c,-1,-5.4,11.4,10.8,4.5,'#122544');
  rect(c,5.1,-3.1,2.7,6.2,1.3,'#a7f4ff');
  rect(c,-10.5,-3.4,3.6,6.8,1.6,'#f59934');
  c.restore();
}
// Translucent drifting ghosts with trailing ribbons, in the original ghost colours.
function ghost(c,x,y,size,index,phase){
  c.save();c.translate(x,y);c.scale(size/24,size/24);
  const color=index?'#c7a5ff':'#67e6dc';
  c.lineJoin='round';c.lineCap='round';
  c.strokeStyle=color;c.lineWidth=3;
  for(let j=-1;j<=1;j++){
    const tail=Math.sin(phase+j)*1.7;
    c.beginPath();c.moveTo(j*5,2);c.bezierCurveTo(j*5+tail,6,j*5-tail,7,j*5+tail,9+(j===0?2:0));c.stroke();
  }
  rect(c,-9,-9,18,16,7.6,color);
  c.strokeStyle='#243560';c.lineWidth=.9;c.stroke();
  rect(c,-6.6,-4,13.2,8,4,'#25224e');
  for(const j of [-3,3])circle(c,j,-.25,1.7,'#f6fbff');
  c.restore();
}

function resize(){
  if(!game)return;
  const w=field.clientWidth;
  if(w<1)return;
  const board=game.board;
  const fold=w<694 && !matchMedia('(max-height:560px) and (orientation:landscape)').matches;
  const columns=Math.ceil(board.width/(fold?2:1));
  pitch=w/columns;
  const label=fold?23:28;
  const strip=7*pitch+label;
  const h=Math.ceil(strip*(fold?2:1)+(fold?8:0)+5);
  dpr=Math.min(devicePixelRatio||1,2.5);
  field.style.aspectRatio=w+' / '+h;
  for(const c of [field,base]){
    c.width=Math.round(w*dpr);c.height=Math.round(h*dpr);
  }
  paint.setTransform(dpr,0,0,dpr,0,0);
  points=board.cells.map(cell=>{
    const row=Math.floor(cell.x/columns);
    const x=(cell.x%columns+.5)*pitch, y=row*(strip+8)+label+(cell.y+.5)*pitch;
    const dim=pitch*.795;
    rect(paint,x-dim/2,y-dim/2,dim,dim,dim*.22,palette['c'+cell.level]);
    return {x,y,row};
  });
  paint.font=(fold?'10':'12')+'px Consolas,monospace';
  paint.fillStyle=palette.muted;
  for(let row=0;row<(fold?2:1);row++){
    const dates=board.cells.filter(c=>points[c.id].row===row);
    const labels=dates.filter(c=>c.date.endsWith('-01'));
    // Keep a partial month only if its caption fits before the next whole month.
    const gap=fold?24:28;
    if(!labels.length || (labels[0].x-dates[0].x)*pitch>=gap)labels.unshift(dates[0]);
    let lastX=-gap;
    for(const cell of labels){
      const p=points[cell.id];
      const max=w-(fold&&row===0?36:23);
      const x=Math.min(max,p.x-pitch/2+1);
      if(x-lastX<gap)continue;
      const month=Number(cell.date.slice(5,7))-1;
      paint.fillText('Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split(' ')[month],x,p.y-(cell.y+.5)*pitch-7);
      lastX=x;
    }
  }
  if(fold){
    paint.fillStyle=palette.accent;
    paint.textAlign='right';
    paint.fillText('↳',w-2,label-7);
  }
  draw();
}

function actorPoint(a){
  const from=points[a.id],to=points[a.next], [dx,dy]=directions[a.dir];
  if(a.id===a.next)return from;
  // A fold is a portal, not a trip through every intervening cell.
  if(from.row!==to.row||Math.hypot(to.x-from.x,to.y-from.y)>1.25*pitch){
    return a.progress<.5?from:to;
  }
  return {x:from.x+dx*pitch*a.progress,y:from.y+dy*pitch*a.progress};
}
function draw(){
  if(!points.length)return;
  ctx.setTransform(1,0,0,1,0,0);ctx.clearRect(0,0,field.width,field.height);ctx.drawImage(base,0,0);
  ctx.setTransform(dpr,0,0,dpr,0,0);
  for(const id of game.remaining){
    const {x,y}=points[id];
    const r=Math.max(1.7,pitch*.137);
    circle(ctx,x,y,r+.72,root.dataset.theme==='dark'?'#1a396999':'#effaff88');
    circle(ctx,x,y,r,palette.dot);
  }
  const phase=quiet.matches?0:game.elapsed*8;
  const size=Math.max(pitch*1.28,16);
  game.ghosts.forEach((a,i)=>{
    const p=actorPoint(a);
    ghost(ctx,p.x,p.y,size,i,phase);
  });
  const p=actorPoint(game.player);
  ctx.shadowColor='#f4b125';ctx.shadowBlur=5;
  pod(ctx,p.x,p.y,size*1.06,game.player.dir,game.state==='playing'?.62+.25*Math.sin(phase*2):0);
  ctx.shadowBlur=0;
  for(const f of flashes){
    const pos=points[f.id],k=(game.elapsed-f.time)/.56;
    ctx.globalAlpha=1-k;ctx.font='bold 13px Consolas,monospace';ctx.textAlign='center';
    ctx.fillStyle=palette.accent;ctx.fillText('+'+f.value,pos.x,pos.y-pitch*(.65+k));
  }
  ctx.globalAlpha=1;
}
function hud(){
  const g=game;
  if(g.score>best){best=g.score;store(bestKey,String(best))}
  $('score').textContent=g.score;$('best').textContent=best;
  const c=$('ships').getContext('2d');c.clearRect(0,0,166,48);
  for(let i=0;i<3;i++){c.globalAlpha=i<g.lives?1:.18;pod(c,24+i*56,24,48,'right',0)}
  $('lives').setAttribute('aria-label',g.lives+' lives');
  const status={ready:'Ready',playing:'In play',paused:'Paused',won:'Board cleared!',hit:'Life lost',lost:'Game over',empty:'No active days'};
  $('message').textContent=status[g.state];
  $('left').textContent=g.remaining.size+' pellet'+(g.remaining.size===1?'':'s')+' left';
  root.dataset.state=g.state;
  const play=$('play');
  play.disabled=g.state==='empty';$('restart').disabled=play.disabled;
  play.querySelector('span').textContent=({playing:'Pause',paused:'Resume',won:'Play again',lost:'Play again',hit:'Continue'})[g.state]||'Play';
  $('glyph').setAttribute('d',g.state==='playing'?'M6 5h4v14H6zM14 5h4v14h-4z':'M6 4v16l14-8Z');
}
function update(){
  if(game.events.length){
    for(const e of game.events){
      if(e.kind==='eat'){
        if(!quiet.matches)flashes.push({...e,time:game.elapsed});
        tone(430+Math.min(12,e.value)*33);
      }else{flashes=[];tone(e.kind==='won'?980:165,.35)}
    }
    game.events.length=0;
    hud();
  }
  flashes=flashes.filter(f=>game.elapsed-f.time<.56);
  draw();
}
function loop(now){
  frame=0;
  if(game.state!=='playing')return;
  advance(game,last?(now-last)/1000:0);last=now;
  update();
  if(game.state==='playing')frame=requestAnimationFrame(loop);
}
function sync(){
  hud();update();
  if(game.state==='playing'&&!frame){last=0;frame=requestAnimationFrame(loop)}
  else if(game.state!=='playing'&&frame){cancelAnimationFrame(frame);frame=0}
}
function reset(){game=session(game.board);flashes=[];sync()}
function toggle(){
  if(!game)return;
  if(game.state==='playing')pause(game);
  else{
    if(['won','lost'].includes(game.state))reset();
    start(game);
  }
  sync();
}
function turn(d){
  if(!game)return;
  steer(game,d);sync();
}
$('play').onclick=toggle;
$('restart').onclick=()=>{if(game)reset()};
window.addEventListener('keydown',e=>{
  if(!game||e.metaKey||e.altKey||e.ctrlKey)return;
  const key=e.key.toLowerCase();
  const dir=({arrowup:'up',w:'up',arrowdown:'down',s:'down',arrowleft:'left',a:'left',arrowright:'right',d:'right'})[key];
  if(dir){e.preventDefault();if(!e.repeat)turn(dir);return}
  if(e.repeat)return;
  if(key===' '){
    if(e.target.closest('button')&&e.target.matches(':focus-visible')&&e.target!==$('play'))return;
    e.preventDefault();toggle();
  }else if(key==='r')reset();
  else if(key==='escape'){pause(game);sync()}
});
function suspend(){
  if(game?.state==='playing'){pause(game);sync()}
}
window.addEventListener('blur',suspend);
document.addEventListener('visibilitychange',()=>{if(document.hidden)suspend()});
for(const button of document.querySelectorAll('[data-dir]')){
  button.onpointerdown=e=>{if(e.isPrimary){e.preventDefault();turn(button.dataset.dir)}};
  button.onclick=e=>{if(e.detail===0)turn(button.dataset.dir)};
}
let touch=null;
field.onpointerdown=e=>{
  if(!e.isPrimary)return;
  field.setPointerCapture(e.pointerId);touch={x:e.clientX,y:e.clientY};
};
field.onpointermove=e=>{
  if(!e.isPrimary||!touch)return;
  const x=e.clientX-touch.x,y=e.clientY-touch.y;
  if(Math.max(Math.abs(x),Math.abs(y))<15)return;
  turn(Math.abs(x)>Math.abs(y)?(x>0?'right':'left'):(y>0?'down':'up'));
  touch={x:e.clientX,y:e.clientY};
};
field.onpointerup=field.onpointercancel=field.onlostpointercapture=()=>{touch=null};
window.addEventListener('resize',resize);
async function load(){
  try{
    // This is the page's sole data request. Even restart reuses the frozen calendar.
    const r=await fetch('/profile.json',{credentials:'omit',signal:AbortSignal.timeout(12000)});
    if(!r.ok)throw Error('Unavailable');
    const data=await r.json(), board=calendar(data);
    const format=d=>new Date(d+'T00:00:00Z').toLocaleDateString('en-GB',{day:'numeric',month:'short',year:'numeric',timeZone:'UTC'});
    $('period').textContent=format(data.from)+' – '+format(data.through);
    game=session(board);
    resize();sync();
  }catch{
    $('period').textContent='Calendar unavailable';
    $('message').textContent='Could not load contribution data';
    $('play').disabled=false;
    $('play').querySelector('span').textContent='Retry';
    $('play').onclick=()=>location.reload();
  }
}
load();
