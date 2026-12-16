import { renderer } from '../lib/engine.mjs'
import { collect } from '../lib/collect.mjs'
import { refresh } from '../lib/update.mjs'
import { storage } from '../lib/shared.mjs'

// UTC minutes 07, 22, 37 and 52. No public HTTP route or webhook.
// The Netlify dashboard's authenticated Run now action uses this job too.
export const config = { schedule:'7,22,37,52 * * * *' }

export default async function handler(req, context) {
  if (context.deploy.context !== 'production' || !context.deploy.published) return
  const event = await req.json().catch(()=>({}))
  const next = event?.next_run && !isNaN(Date.parse(event.next_run))
    ? new Date(event.next_run).toISOString() : null
  const controller = new AbortController()
  const timer = setTimeout(()=>controller.abort(),23500)
  try {
    const result = await refresh(storage(context),async (previous,now,fallback)=>{
      const engine = renderer()
      const collection = await collect({engine,previous,now,fallback,signal:controller.signal,
        token:Netlify.env.get('MIDNIGHT_GITHUB_TOKEN')})
      return {...collection,render:(await engine).render}
    },{next,request:context.requestId})
    console.log('MIDNIGHT refresh',JSON.stringify(result))
  } catch (err) {
    const safe = /^(GitHub HTTP |Invalid |Incomplete |Staged |Refresh deadline|Manifest |Rendered |Missing |Out-of-order )/.test(err.message)
    console.error('MIDNIGHT refresh failed',safe ? err.message.slice(0,80) : err.name)
    throw Error('Refresh failed, previous snapshot retained')
  } finally { controller.abort();clearTimeout(timer) }
}
