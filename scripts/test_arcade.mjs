// Offline checks. The optional path accepts a captured public profile.json.
import { readFileSync } from 'node:fs';
import assert from 'node:assert/strict';
import { calendar,session,steer,advance,start,pause,contact } from '../public/arcade/engine.mjs';

const raw=readFileSync(process.argv[2]||new URL('../data/profile.json',import.meta.url),'utf8');
const data=JSON.parse(raw), board=calendar(data);
function verify(b) {
  assert.equal(b.cells.length,b.paths.length);
  // All real dates, including those on both sides of a fold, are connected.
  const seen=new Set([0]);
  for(const i of seen)for(const j of Object.values(b.paths[i])){
    assert.ok(Object.values(b.paths[j]).includes(i));
    seen.add(j);
  }
  assert.equal(seen.size,b.cells.length);
  assert.equal(new Set(b.cells.map(c=>c.date)).size,b.cells.length);
  for(const c of b.cells)assert.equal(new Date(c.date).getUTCDay(),c.y);
}
verify(board);
assert.equal(board.cells[0].date,data.from);
assert.equal(board.cells.at(-1).date,data.through);
assert.deepEqual(board.cells.map(c=>c.count),data.daily_counts);
assert.equal(board.total,data.daily_counts.reduce((x,y)=>x+y,0));
assert.throws(()=>calendar({...data,daily_counts:data.daily_counts.slice(1)}));
for(let size=365;size<=372;size++){
  const through=new Date(Date.parse(data.from)+(size-1)*86400000).toISOString().slice(0,10);
  for(const value of [0,1]){
    const b=calendar({...data,through,daily_counts:Array(size).fill(value)});
    verify(b);
    if(!value)assert.equal(session(b).state,'empty');
  }
}
const g=session(board);
assert.equal(g.remaining.size,data.daily_counts.filter(n=>n).length);
start(g);
for(let i=0;i<24;i++)advance(g,1/120);
assert.ok(g.score>0);
assert.ok(g.ghosts.every(a=>a.next!==a.id));
pause(g);
const paused=g.elapsed;
advance(g,.05);
assert.equal(g.elapsed,paused);
start(g);
const prior=g.score;
for(let n=2;n>=0;n--){
  g.ghosts[0]={...g.player};
  advance(g,.03);
  assert.equal(g.lives,n);
  assert.equal(g.state,n?'hit':'lost');
  assert.ok(g.score>=prior);
  if(n)start(g);
}
assert.ok(contact({id:0,next:1,progress:.51},{id:1,next:0,progress:.49}));
const fresh=session(board);
assert.equal(fresh.score,0);
assert.equal(fresh.lives,3);
assert.equal(fresh.remaining.size,board.active.length);

// Play out the actual board. Only turn at junctions. Avoid the ghosts using
// a short route search that accounts for their current heading.
function route(s){
  const q=[[s.player.id,null]], reached=new Set([s.player.id]);
  const occupied=new Set(s.ghosts.flatMap(a=>[a.id,a.next]));
  for(const [i,first] of q){
    for(const [dir,j] of Object.entries(board.paths[i])){
      if(occupied.has(j)||reached.has(j))continue;
      if(s.remaining.has(j))return first||dir;
      q.push([j,first||dir]);reached.add(j);
    }
  }
  return 'right';
}
for(let i=0;i<60000 && !['won','lost'].includes(fresh.state);i++){
  if(fresh.player.id===fresh.player.next)steer(fresh,route(fresh));
  advance(fresh,1/120);
}
console.log('Playthrough',fresh.state,fresh.score,'of',board.total,'lives left',fresh.lives);
assert.equal(fresh.state,'won');
assert.equal(fresh.score,board.total);
assert.equal(fresh.remaining.size,0);
assert.deepEqual(board.cells.map(c=>c.count),data.daily_counts);
console.log('PASS',board.cells.length,'dates',board.active.length,'pellets, score, wrap, ghost collisions, lives, pause, restart, completion');
