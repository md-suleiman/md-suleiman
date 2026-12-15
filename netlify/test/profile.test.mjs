// Only a private loopback emulator is used. Tests never touch a deployed store.
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { readFile, mkdtemp, rm } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { randomUUID } from 'node:crypto'
import { getStore } from '@netlify/blobs'
import { BlobsServer } from '@netlify/blobs/server'
import { renderer } from '../lib/engine.mjs'
import { request } from '../lib/collect.mjs'
import { refresh } from '../lib/update.mjs'
import { reader } from '../lib/serve.mjs'
import { paths, manifest, slotKey } from '../lib/shared.mjs'

test('GitHub credentials stay off the calendar, bounded rate-limit handling',async()=>{
  let count=0
  const signal=new AbortController().signal
  await assert.rejects(request('https://github.com/users/md-suleiman/contributions',signal,'dummy',async (_,init)=>{
    count++
    assert.equal(init.headers.Authorization,undefined)
    return new Response('',{status:429,headers:{'Retry-After':'3600'}})
  }),/HTTP 429/)
  assert.equal(count,1)
})

test('Strong manifest, scheduled refresh and all local endpoints',async t=>{
  const directory=await mkdtemp(join(tmpdir(),'midnight-blobs-'))
  const token=randomUUID()
  const server=new BlobsServer({directory,token,logger:()=>{}})
  const {port}=await server.start()
  t.after(async()=>{await server.stop();await rm(directory,{recursive:true,force:true})})
  const apiURL='http://127.0.0.1:'+port
  const store=getStore({name:'test',token,siteID:'local-test',apiURL,consistency:'strong'})
  const snapshot=JSON.parse(await readFile(process.env.TEST_CALENDAR||'data/profile.json'))
  const start=performance.now()
  const {render}=await renderer()
  console.log('Offline interpreter startup ms',Math.round(performance.now()-start))
  let now=Date.UTC(2026,11,15,4,15)
  const clock=()=>now
  const run=(build)=>refresh(store,build,{},clock)
  const meta=()=>store.get(manifest,{type:'json'})
  const fresh=()=>({snapshot,render,languages:{}})
  const req=(path,etag)=>new Request('http://localhost'+path,{headers:etag?{'If-None-Match':etag}:{}})
  const serve=reader(()=>store,undefined,clock)
  const first=await run(fresh)
  assert.equal(first.result,'published')
  const files=JSON.parse(render(snapshot))
  assert.equal(Object.keys(files).length,13)
  for (const path of paths) {
    const begin=performance.now()
    const response=await serve(req(path))
    if(path==='/profile.json'||path==='/stats/overview.svg') console.log(path,'local handler ms',(performance.now()-begin).toFixed(2))
    assert.equal(response.headers.get('X-Midnight-Source'),'blobs')
    assert.equal(response.headers.get('X-Midnight-Snapshot'),first.version)
    assert.equal(await response.text()===files[path],true,path)
    assert.equal((await serve(req(path,response.headers.get('ETag')))).status,304)
  }
  assert.equal((await serve(req('/arcade/'))).status,404)
  assert.equal((await run(fresh)).result,'recent or running')
  now+=900000
  const again=await run(()=>({snapshot,languages:{},render(){throw Error('Unexpected render')}}))
  assert.equal(again.result,'checked')
  const checked=await meta()
  assert.ok(checked.checked>checked.current.changed)
  assert.equal(checked.current.changed,checked.current.calendarChanged)
  now+=900000
  const updated={...snapshot,commits:snapshot.commits+1}
  const changed=await run(()=>({snapshot:updated,render,languages:{}}))
  assert.notEqual(changed.version,first.version)
  const current=await meta()
  assert.equal(current.current.calendarChanged,checked.current.calendarChanged)
  assert.equal((await serve(req('/profile.json'))).headers.get('X-Midnight-Snapshot'),first.version)
  now+=60000
  const late=await serve(req('/profile.json'))
  assert.equal(late.headers.get('X-Midnight-Snapshot'),changed.version)
  assert.equal((await late.json()).commits,updated.commits)
  now+=900000
  await assert.rejects(run(()=>{throw Error('temporary API outage')}),/temporary/)
  assert.equal((await meta()).current.version,changed.version)
  const hold=store.get.bind(store)
  store.get=async()=>{throw Error('temporary outage')}
  assert.equal((await serve(req('/profile.json'))).headers.get('X-Midnight-Source'),'memory')
  const cold=reader(()=>store,undefined,clock)
  assert.equal((await cold(req('/profile.json'))).headers.get('X-Midnight-Source'),'bundled')
  store.get=async(k,opt)=>k===slotKey(current.current.slot)?null:hold(k,opt)
  const fallback=reader(()=>store,undefined,clock)
  assert.equal((await fallback(req('/profile.json'))).headers.get('X-Midnight-Snapshot'),first.version)
  store.get=hold
  now+=900000
  let resume,started
  const pending=new Promise(r=>{resume=r})
  const acquired=new Promise(r=>{started=r})
  const slow=run(async()=>{started();await pending;return fresh()})
  await acquired
  assert.equal((await run(fresh)).result,'recent or running')
  resume()
  assert.equal((await slow).result,'published')
  now+=900000
  await assert.rejects(run(()=>({snapshot:updated,render(){return '{}'}})),/Incomplete/)
  assert.equal((await meta()).current.version,first.version)
})
