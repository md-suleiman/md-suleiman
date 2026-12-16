// Isolated GitHub responses. Store writes mirror the production If-Match rules.
import { test } from 'node:test'
import { readFileSync } from 'node:fs'
import assert from 'node:assert/strict'
import { collect, request } from '../lib/collect.mjs'
import { refresh } from '../lib/update.mjs'
import { manifest, paths, unpack, slotKey } from '../lib/shared.mjs'

const fixture = JSON.parse(readFileSync('data/profile.json'))
const when = Date.parse(fixture.through+'T12:00Z')
const repo = {id:1,owner:{login:fixture.user},name:'tool',full_name:fixture.user+'/tool',
  private:false,stargazers_count:2,pushed_at:'now',default_branch:'main',size:28,language:'Java'}
const counts = {commits:112,pull_requests:18,issues:9}
const complete = n => Response.json({incomplete_results:false,total_count:n})
const calendar = {from:fixture.from,through:fixture.through,daily_counts:fixture.daily_counts}
const live = {...calendar,daily_counts:[...fixture.daily_counts.slice(0,-1),17]}

function fakeGitHub(overrides={}) {
  const calls = []
  const fetcher = async (url,{headers})=>{
    const {pathname,searchParams} = new URL(url)
    const q = searchParams.get('q')
    const field = pathname.endsWith('contributions') ? 'calendar'
      : pathname.endsWith('languages') ? 'languages'
      : pathname.endsWith('/repos') ? 'inventory'
      : pathname.endsWith('/commits') ? 'commits'
      : q.includes('is:pr') ? 'pull_requests' : 'issues'
    calls.push(field)
    if (field==='calendar') assert.equal(headers.Authorization,undefined)
    if (field in overrides) return overrides[field](calls.filter(f=>f===field).length,q)
    if (field==='calendar') return new Response('calendar')
    if (field==='inventory') return Response.json([repo])
    if (field==='languages') return Response.json({Java:88})
    return complete(counts[field])
  }
  return {calls,fetcher}
}

function collectWith(fake,opts={}) {
  return collect({engine:{calendar:()=>live},fallback:async()=>fixture,fetcher:fake.fetcher,
    signal:new AbortController().signal,now:when,deadline:Date.now()+18000,...opts})
}

function memory() {
  const slots = new Map()
  let data,rev=0,reads=0,writes=0
  return {
    get data(){return data},get reads(){return reads},get writes(){return writes},
    async getWithMetadata(){return data ? {data,etag:String(rev)} : null},
    async setJSON(key,value,condition){
      assert.equal(key,manifest)
      if (condition.onlyIfNew ? !!data : condition.onlyIfMatch!==String(rev)) return {modified:false}
      data=structuredClone(value)
      return {modified:true,etag:String(++rev)}
    },
    async get(key){reads++;return slots.get(key)},
    async set(key,bytes){writes++;slots.set(key,bytes)},
    current(){return JSON.parse(unpack(Buffer.from(slots.get(slotKey(data.current.slot))),data.current.digest).files['/profile.json'])}
  }
}

function render(s) {
  return JSON.stringify(Object.fromEntries([...paths].map(k=>[k,k==='/profile.json'
    ? JSON.stringify(s) : '<svg xmlns="http://www.w3.org/2000/svg"></svg>'])))
}
const initial = ()=>({snapshot:fixture,languages:{},render})
const build = fake=>async(previous,now,fallback)=>({
  ...await collectWith(fake,{previous,now,fallback}),render
})
const incomplete = ()=>Response.json({total_count:0,incomplete_results:true})
const timeout = ()=>{throw new DOMException('slow response','TimeoutError')}

test('no extra requests or bundle work on healthy repeated checks',async()=>{
  const s=memory(), fake=fakeGitHub()
  await refresh(s,build(fake),{},()=>when)
  assert.equal(fake.calls.length,6)
  assert.equal(s.current().commits,counts.commits)
  const same = fakeGitHub()
  const check=await refresh(s,build(same),{},()=>when+900000)
  assert.equal(check.result,'checked')
  assert.equal(same.calls.length,5)
  assert.ok(!same.calls.includes('languages'))
  assert.equal(s.reads,1) // staging verification only
  assert.equal(s.writes,1)
})

test('incomplete result is retried once, with no duplicate healthy calls',async()=>{
  const fake=fakeGitHub({commits:n=>n===1 ? incomplete() : complete(39)})
  const result=await collectWith(fake)
  assert.equal(result.snapshot.commits,39)
  assert.deepEqual(result.retained,[])
  assert.equal(fake.calls.length,7)
})

test('failed calendar keeps its range, as-of and every daily count together',async()=>{
  const result=await collectWith(fakeGitHub(),{engine:{calendar(){throw Error('Invalid total')}},now:when+86400000})
  assert.deepEqual(result.retained,['calendar'])
  for(const key of ['daily_counts','through','from','as_of_date']) assert.deepEqual(result.snapshot[key],fixture[key])
  assert.equal(result.snapshot.issues,counts.issues)
})

test('timeout followed by incomplete response cannot restart retry budget',async()=>{
  const fake=fakeGitHub({issues:n=>n===1 ? timeout() : incomplete()})
  const result=await collectWith(fake)
  assert.equal(fake.calls.filter(f=>f==='issues').length,2)
  assert.equal(result.snapshot.issues,fixture.issues)
  assert.deepEqual(result.snapshot.daily_counts,live.daily_counts)
})

test('5xx retries, rate-limit and large Retry-After stop further attempts',async()=>{
  const fake=fakeGitHub({inventory:n=>n===1 ? new Response('',{status:503}) : Response.json([repo])})
  assert.equal((await collectWith(fake)).snapshot.stars,2)
  for (const [status,headers] of [[429,{}],[403,{'x-ratelimit-remaining':'0'}],[503,{'retry-after':'120'}]]) {
    let calls=0
    await assert.rejects(request('https://api.github.com/search/issues',new AbortController().signal,null,
      async()=>{calls++;return new Response('',{status,headers})}),/GitHub HTTP/)
    assert.equal(calls,1)
  }
})

test('multiple failures read the previous archive once, preserve freshness and recover',async()=>{
  const s=memory()
  await refresh(s,initial,{},()=>when)
  const old=s.data.current.version
  const fake=fakeGitHub({commits:incomplete,languages:timeout})
  const partial=await refresh(s,build(fake),{},()=>when+900000)
  assert.deepEqual(partial.retained,['commits','languages'])
  assert.equal(s.data.previous.version,old)
  assert.equal(s.data.verified.commits,when)
  assert.equal(s.data.verified.calendar,when+900000)
  assert.equal(s.reads,3)
  assert.deepEqual(s.current().language_bytes,fixture.language_bytes)
  assert.equal(s.current().commits,fixture.commits)
  assert.deepEqual(s.current().daily_counts,live.daily_counts)
  assert.equal(s.current().issues,counts.issues)
  await refresh(s,build(fakeGitHub()),{},()=>when+1800000)
  assert.equal(s.current().commits,counts.commits)
  assert.equal(s.data.verified.commits,when+1800000)
  assert.deepEqual(s.current().language_bytes,{Java:88})
  assert.equal(s.data.checks[0].retained,undefined)
})

test('fresh calendar survives rejected inventory and rate limits',async()=>{
  const result=await collectWith(fakeGitHub({inventory:()=>new Response('',{status:429})}))
  assert.deepEqual(result.snapshot.daily_counts,live.daily_counts)
  assert.deepEqual(result.snapshot.language_bytes,fixture.language_bytes)
  assert.equal(result.snapshot.stars,fixture.stars)
  assert.equal(result.snapshot.repositories,fixture.repositories)
})

test('UTC rollover preserves the true period for retained indexed commit totals',async()=>{
  const day=new Date(Date.parse(calendar.through)+86400000).toISOString().slice(0,10)
  const window={...calendar,through:day,daily_counts:[...calendar.daily_counts,1]}
  const opts={engine:{calendar:()=>window},now:when+86400000}
  const {snapshot}=await collectWith(fakeGitHub({commits:incomplete}),opts)
  assert.equal(snapshot.through,day)
  assert.equal(snapshot.commits,fixture.commits)
  assert.deepEqual(snapshot.commit_window,{from:calendar.from,through:calendar.through})
  const result=await collectWith(fakeGitHub(),{...opts,fallback:async()=>snapshot})
  assert.equal(result.snapshot.commit_window,undefined)
})

test('failed owner releases the lease, bounds repeated attempts and retains good data',async()=>{
  const s=memory()
  await refresh(s,initial,{},()=>when)
  const fail=async()=>{throw Error('outage')}
  const now=()=>when+900000
  await assert.rejects(refresh(s,fail,{},now),/outage/)
  assert.equal(s.data.busyUntil,0)
  await assert.rejects(refresh(s,fail,{},now),/outage/)
  assert.equal((await refresh(s,fail,{},now)).result,'retry cooldown')
  assert.equal(s.data.checked,when)
  assert.deepEqual(s.current(),fixture)
  assert.equal((await refresh(s,initial,{},()=>when+1800000)).result,'checked')
})

test('an expired owner cannot unlock or overwrite its successor',async()=>{
  const s=memory()
  await assert.rejects(refresh(s,async()=>{
    await refresh(s,initial,{},()=>when+61000)
    throw Error('late failure')
  },{},()=>when),/late failure/)
  assert.equal(s.data.checked,when+61000)
  assert.equal(s.data.failedAt,undefined)
  assert.deepEqual(s.current(),fixture)
})

test('deadlines, missing fallback and total outages do not write bad archives',async()=>{
  const s=memory()
  const failed=fakeGitHub({commits:()=>new Response('',{status:404})})
  await assert.rejects(refresh(s,build(failed),{},()=>when),/HTTP 404/)
  let now=when+900000
  await assert.rejects(refresh(s,()=>{now+=20000;return initial()},{},()=>now),/deadline/)
  assert.equal(s.writes,0)
  const fake=fakeGitHub()
  await assert.rejects(collectWith(fake,{deadline:0}),/all sources/)
  assert.equal(fake.calls.length,0)
})

test('legacy manifest and consecutive failures retain the original verification time',async()=>{
  const s=memory()
  await refresh(s,initial,{},()=>when)
  delete s.data.verified
  const err=fakeGitHub({pull_requests:()=>new Response('',{status:404})})
  for (const delta of [900000,1800000]) {
    await refresh(s,build(err),{},()=>when+delta)
    assert.equal(s.data.verified.pull_requests,when)
    assert.equal(s.data.verified.calendar,when+delta)
    assert.equal(s.current().pull_requests,fixture.pull_requests)
    assert.equal(s.current().issues,counts.issues)
  }
  const logs=await refresh(s,build(fakeGitHub()),{},()=>when+2700000)
  assert.equal(logs.retained,undefined)
  assert.equal(s.data.verified.pull_requests,when+2700000)
})

test('lease cleanup is conditional even if storage lost the success response',async()=>{
  const s=memory()
  const save=s.setJSON.bind(s)
  s.setJSON=async(...args)=>{
    const written=await save(...args)
    if(written.modified && args[1].checked) throw Error('delivery failed')
    return written
  }
  await assert.rejects(refresh(s,initial,{},()=>when),/delivery failed/)
  assert.deepEqual(s.current(),fixture)
  assert.equal(s.data.checked,when)
  assert.equal(s.data.failedAt,undefined)
})

test('corrupt fallback and late staging fail closed without replacing good art',async()=>{
  const s=memory()
  await refresh(s,initial,{},()=>when)
  const get=s.get.bind(s),version=s.data.current.version
  s.get=async()=>new Uint8Array([1,2,3]).buffer
  const bad=fakeGitHub({inventory:()=>new Response('',{status:404})})
  await assert.rejects(refresh(s,build(bad),{},()=>when+900000),/integrity/)
  s.get=get
  let now=when+1800000
  const delayed=()=>({...initial(),snapshot:{...fixture,stars:8},render(data){now+=24600;return render(data)}})
  await assert.rejects(refresh(s,delayed,{},()=>now),/staging/)
  assert.equal(s.writes,1)
  assert.equal(s.data.current.version,version)
  assert.deepEqual(s.current(),fixture)
})
