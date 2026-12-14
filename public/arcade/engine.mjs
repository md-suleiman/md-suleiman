// The calendar is immutable. Only the local session's set of pellets is consumed.
export const directions = Object.freeze({right:[1,0],left:[-1,0],up:[0,-1],down:[0,1]});
const reverse = {left:'right', right:'left', up:'down', down:'up'};
const tick = 1/120;
const dayMs = 86400000;

export function calendar(snapshot) {
  const first = Date.parse(snapshot.from+'T00:00:00Z');
  const n = (Date.parse(snapshot.through+'T00:00:00Z') - first)/dayMs + 1;
  const counts = snapshot.daily_counts;
  if (snapshot.user !== 'md-suleiman' || !Array.isArray(counts) || n!==counts.length ||
      n<365 || n>372 || !counts.every(v=>Number.isSafeInteger(v) && v>=0))
    throw new Error('Invalid public calendar');
  const skip = new Date(first).getUTCDay();
  const cells = counts.map((count,i) => Object.freeze({
    date:new Date(first+i*dayMs).toISOString().slice(0,10),
    count, level:count>=8?4:count>=4?3:count>=2?2:count?1:0,
    x:Math.floor((i+skip)/7), y:(i+skip)%7, id:i
  }));
  const width = cells.at(-1).x+1;
  // Skip the blank padding of partial weeks. Every real date is traversable.
  const paths = cells.map(({x,y,id}) => {
    const exits={};
    for (const [dir,[dx,dy]] of Object.entries(directions)) {
      let u=x,v=y,j;
      do {
        u=(u+width+dx)%width; v=(v+7+dy)%7;
        j=u*7+v-skip;
      } while (j<0 || j>=n);
      if(j!==id)exits[dir]=j;
    }
    return Object.freeze(exits);
  });
  const active=cells.filter(c=>c.count>0).map(c=>c.id);
  return Object.freeze({cells:Object.freeze(cells),paths:Object.freeze(paths),
    width,active:Object.freeze(active),total:counts.reduce((a,b)=>a+b,0)});
}

function actor(id,dir) {
  return {id,next:id,dir,progress:0};
}

export function session(board) {
  const game={board, remaining:new Set(board.active), score:0, lives:3,
    state:board.active.length?'ready':'empty', elapsed:0, accumulator:0, events:[]};
  spawn(game);
  return game;
}

function spawn(g) {
  const {cells,paths,width}=g.board;
  // Approach the first surviving pellet from an empty tile, even in sparse years.
  const goal = g.remaining.values().next().value ?? Math.floor(cells.length/2);
  const start = paths[goal].left;
  g.player=actor(start,'right');
  const home=cells[start];
  const at=(delta,y)=>cells.find(c=>c.x===(home.x+width+delta)%width && c.y===y)
                   ?? cells.find(c=>c.x===(home.x+width+delta)%width);
  g.ghosts=[actor(at(9,(home.y+3)%7).id,'left'),actor(at(-8,(home.y+5)%7).id,'right')];
  g.queued='right';
  g.elapsed=0;
  g.accumulator=0;
}

function eat(g,id) {
  if(!g.remaining.delete(id))return;
  const food=g.board.cells[id];
  g.score+=food.count;
  g.events.push({kind:'eat',id,value:food.count});
  if(!g.remaining.size){
    g.state='won';
    g.events.push({kind:'won'});
  }
}

export function start(g) {
  if(['ready','hit','paused'].includes(g.state)){
    g.state='playing';
    if(g.player.id===g.player.next)eat(g,g.player.id);
  }
}
export function pause(g){
  if(g.state==='playing')g.state='paused';
}
export function steer(g,dir) {
  if(!Object.hasOwn(directions,dir))return;
  start(g);
  if(g.state!=='playing')return;
  g.queued=dir;
  const p=g.player;
  // Immediate reversal on the same edge, with no jump in world coordinates.
  if(p.next!==p.id && reverse[p.dir]===dir){
    [p.next,p.id]=[p.id,p.next];
    p.progress=1-p.progress;
    p.dir=dir;
  }
}

// Breadth-first distance includes the wrap lanes and short end weeks.
function distances(board,goal) {
  const dist=new Int16Array(board.cells.length).fill(-1);
  const q=[goal];
  dist[goal]=0;
  for(let i=0;i<q.length;i++){
    for(const j of Object.values(board.paths[q[i]])){
      if(dist[j]<0){dist[j]=dist[q[i]]+1;q.push(j)}
    }
  }
  return dist;
}
function pursuit(g,which) {
  const ghost=g.ghosts[which], b=g.board;
  let target=g.player.next;
  // The cyan ghost tracks the player. The violet one cuts ahead, then retreats.
  if(which){
    for(let j=0;j<4;j++)target=b.paths[target][g.queued]??target;
    if(g.elapsed%12>8)target=Math.floor(b.cells.length*.75);
  }
  const d=distances(b,target);
  let best, cost=Infinity;
  for(const [dir,j] of Object.entries(b.paths[ghost.id])){
    const v=d[j]+(dir===reverse[ghost.dir]?2.5:0)+(g.ghosts[1-which].next===j?4:0);
    if(v<cost){cost=v;best=dir}
  }
  return best;
}

function move(g,a,velocity,turn){
  if(a.next===a.id){
    const exits=g.board.paths[a.id], request=turn();
    a.dir=Object.hasOwn(exits,request)?request:Object.hasOwn(exits,a.dir)?a.dir:Object.keys(exits)[0];
    a.next=exits[a.dir];
  }
  a.progress+=tick*velocity;
  if(a.progress>=1){
    a.id=a.next;
    a.progress-=1;
    if(a===g.player)eat(g,a.id);
  }
}

export function contact(a,b){
  // Edge distances keep wrap transitions from crossing unrelated columns.
  if(a.id===b.id && a.next===b.next)return Math.abs(a.progress-b.progress)<.66;
  if(a.id===b.next && a.next===b.id)return Math.abs(1-a.progress-b.progress)<.66;
  if(a.id===b.id)return a.progress+b.progress<.66;
  if(a.next===b.id)return 1-a.progress+b.progress<.66;
  if(a.id===b.next)return a.progress+1-b.progress<.66;
  if(a.next===b.next)return 2-a.progress-b.progress<.66;
  return false;
}

export function advance(g,dt) {
  if(g.state!=='playing')return;
  g.accumulator+=Math.min(dt,.1);
  while(g.accumulator>=tick && g.state==='playing'){
    g.accumulator-=tick;
    g.elapsed+=tick;
    move(g,g.player,5.35,()=>g.queued);
    if(g.state==='won')break;
    for(let i=0;i<2;i++){
      const ghost=g.ghosts[i];
      move(g,ghost,i?3.3:3.65,()=>pursuit(g,i));
      if(contact(g.player,ghost)){
        g.lives--;
        g.state=g.lives?'hit':'lost';
        g.events.push({kind:g.state});
        if(g.lives)spawn(g);
        break;
      }
    }
  }
}
