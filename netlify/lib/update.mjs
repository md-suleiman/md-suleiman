import { gzipSync } from 'node:zlib'
import { manifest, hash, slotKey, unpack } from './shared.mjs'

const minGap = 90_000
const iso = ms => new Date(ms).toISOString()
const condition = entry => entry ? {onlyIfMatch:entry.etag} : {onlyIfNew:true}

// A lease excludes overlaps between dashboard Run now and a clock event.
// Only the final conditional manifest switch can make a new release visible.
export async function refresh(store, build, event, clock=Date.now) {
  const start = clock()
  const entry = await store.getWithMetadata(manifest,{type:'json'})
  const old = entry?.data ?? {}
  if (old.busyUntil > start || start - (old.checked || 0) < minGap) return {result:'recent or running'}
  const lease = await store.setJSON(manifest,{...old,busyUntil:start+60_000},condition(entry))
  if (!lease.modified || !lease.etag) return {result:'concurrent check'}
  const {snapshot,languages,render} = await build(old.languages, start)
  const dayKey = hash(JSON.stringify([snapshot.from,snapshot.through,snapshot.daily_counts]))
  const dataKey = hash(JSON.stringify(snapshot))
  if (old.current && (snapshot.through < old.current.through || start < old.checked)) throw Error('Out-of-order revision')
  const changed = dataKey !== old.current?.key
  let current = old.current
  let previous = old.previous
  if (changed) {
    const packed = gzipSync(render(snapshot),{level:5})
    const {version,files} = unpack(packed)
    if (JSON.stringify(JSON.parse(files['/profile.json'])) !== JSON.stringify(snapshot))
      throw Error('Rendered snapshot differs')
    const slot = [0,1,2].find(n=>n!==old.current?.slot && n!==old.previous?.slot)
    if (clock()-start>24500) throw Error('Refresh deadline before staging')
    await store.set(slotKey(slot),new Uint8Array(packed).buffer)
    const digest = hash(packed)
    const stored = await store.get(slotKey(slot),{type:'arrayBuffer'})
    if (!stored || hash(Buffer.from(stored)) !== digest) throw Error('Staged archive verification failed')
    const time = clock()
    previous = old.current
    current = {slot,digest,version,key:dataKey,dayKey,through:snapshot.through,changed:time,
      calendarChanged:dayKey===old.current?.dayKey ? old.current.calendarChanged : time,
      switchAt:previous ? (Math.floor(time/60000)+1)*60000 : time}
  }
  const checked = clock()
  if (checked-start>28000) throw Error('Refresh deadline before publication')
  const check = {collected:iso(checked),next:event.next || null,request:event.request || null,
    version:current.version,changed,elapsedMs:checked-start}
  const record = {checked,current,previous,languages,checks:[check,...(old.checks||[]).slice(0,7)]}
  const saved = await store.setJSON(manifest,record,{onlyIfMatch:lease.etag})
  if (!saved.modified) throw Error('Manifest superseded')
  return {...check,result:changed?'published':'checked'}
}
