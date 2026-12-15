import { readFile } from 'node:fs/promises'
import { manifest, slotKey, hash, paths, unpack } from './shared.mjs'

export function reader(open,seed=()=>readFile('artifacts/seed.gz'),clock=Date.now) {
  let memory, inFlight, cold=true
  const get = async (context,now) => {
    if (memory && memory.expires>now) return memory
    if (inFlight) return inFlight
    inFlight = (async()=>{
      try {
        const store = open(context)
        const metadata = await store.get(manifest,{type:'json'})
        if (!metadata?.current) throw Error('No snapshot')
        const {current,previous,checked,checks} = metadata
        const selected = previous && now<current.switchAt ? previous : current
        const options = selected===current && previous ? [current,previous] : [selected]
        for (const ref of options) {
          try {
            const cached = memory?.info?.digest===ref.digest
            const data = cached ? memory : unpack(Buffer.from(await store.get(slotKey(ref.slot),{type:'arrayBuffer'})),ref.digest)
            if (data.version!==ref.version) throw Error('Revision mismatch')
            if (memory?.info && memory.info.changed>ref.changed) throw Error('Older snapshot')
            const expires = (Math.floor(now/60000)+1)*60000
            return memory = {files:data.files,version:ref.version,info:ref,expires,
              checked,checks,source:ref===selected?'blobs':'previous'}
          } catch (err) { console.error('MIDNIGHT archive unavailable',err.name) }
        }
        throw Error('No readable archive')
      } catch (err) {
        console.warn('MIDNIGHT fallback',err.name)
        const data = memory || unpack(await seed())
        return memory = {...data,source:data.info?'memory':'bundled',expires:now+15000}
      }
    })()
    try { return await inFlight } finally { inFlight=undefined }
  }
  return async (request,context) => {
    const start = performance.now()
    const first = cold
    cold=false
    const path = new URL(request.url).pathname
    const key = path==='/'?'/profile.json':path
    if (key!=='/status.json' && !paths.has(key)) return new Response('Not found',{status:404})
    const data = await get(context,clock())
    const stamp = value => value ? new Date(value).toISOString() : null
    const body = key==='/status.json' ? JSON.stringify({
      snapshot:data.version,source:data.source,collected:stamp(data.checked),
      changed:stamp(data.info?.changed),calendarChanged:stamp(data.info?.calendarChanged),
      checks:(data.checks||[]).map(({request,...check})=>check)
    }) : data.files[key]
    const tag = '"'+hash(body)+'"'
    const ttl = Math.max(1,Math.floor((data.expires-clock())/1000))
    const headers = {
      'Content-Type': (key.endsWith('.svg')?'image/svg+xml':'application/json')+'; charset=utf-8',
      'X-Content-Type-Options':'nosniff','ETag':tag,
      'Cache-Control':'public, no-cache, max-age=0, s-maxage=60, must-revalidate',
      'Netlify-CDN-Cache-Control':'public, durable, s-maxage='+ttl+', must-revalidate',
      'Netlify-Vary':'query=none',
      'X-Midnight-Snapshot':data.version,'X-Midnight-Source':data.source,
      'X-Midnight-Instance':first?'first':'warm',
      'Server-Timing':'handler;dur='+(performance.now()-start).toFixed(1)
    }
    for (const [label,ms] of [['Collected',data.checked],['Changed',data.info?.changed],['Calendar-Changed',data.info?.calendarChanged]]) {
      if (ms) headers['X-Midnight-'+label]=String(Math.floor(ms/1000))
    }
    const same = request.headers.get('If-None-Match')?.replace(/^W\//,'')===tag
    return new Response(same||request.method==='HEAD'?null:body,{status:same?304:200,headers})
  }
}
