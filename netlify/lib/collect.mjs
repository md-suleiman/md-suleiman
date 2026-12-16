// Only public results. The credential, if configured, goes only to api.github.com.
import { setTimeout as sleep } from 'node:timers/promises'

const user = 'md-suleiman'
const api = 'https://api.github.com'
const calendarURL = 'https://github.com/users/' + user + '/contributions'
const integer = x => Number.isSafeInteger(x) && x >= 0

function retryAfter(value) {
  if (value === null) return null
  if (/^\d+$/.test(value)) return Number(value)*1000
  const when = Date.parse(value)
  return Number.isFinite(when) ? Math.max(0,when-Date.now()) : Infinity
}

// One retry per request, shared across HTTP, transport and incomplete results.
// A job-wide budget caps retries even if several independent metrics fail.
export async function request(url, signal, token, fetcher=fetch, options={}) {
  const {read, budget={retries:1}} = options
  const headers = { 'User-Agent':'md-suleiman-midnight', 'Accept-Language':'en-US', 'Cache-Control':'no-cache' }
  const rest = new URL(url).origin === api
  if (rest) {
    if (token) headers.Authorization = 'Bearer ' + token
    headers.Accept = 'application/vnd.github+json'
    headers['X-GitHub-Api-Version'] = '2022-11-28'
  }
  for (let attempt=0;;attempt++) {
    signal.throwIfAborted()
    if (rest && budget.limited) throw Error('GitHub HTTP rate limit')
    const remaining = (budget.deadline ?? Infinity)-Date.now()
    if (remaining < 100) throw Error('Refresh deadline for collection')
    let failure, delay = 400 + Math.floor(Math.random()*201)
    try {
      const timeout = AbortSignal.timeout(Math.min(6500,remaining))
      const response = await fetcher(url,{headers,signal:AbortSignal.any([signal,timeout]),redirect:'error'})
      if (response.ok) return read ? await read(response) : response
      const retry = retryAfter(response.headers.get('retry-after'))
      const exhausted = response.headers.get('x-ratelimit-remaining') === '0'
      const limited = exhausted || [403,429].includes(response.status)
      failure = Error('GitHub HTTP ' + response.status + (exhausted ? ' rate limit' : ''))
      if (rest && (limited || retry > 1600)) budget.limited = true
      if (limited || retry > 1600 || ![408,500,502,503,504].includes(response.status)) throw failure
      delay = Math.max(delay,retry ?? 0)
    } catch (error) {
      if (failure || signal.aborted) throw error
      failure = error
    }
    if (attempt || budget.retries < 1 || Date.now()+delay+500 > budget.deadline) throw failure
    budget.retries--
    await sleep(delay,undefined,{signal})
  }
}

export async function collect({engine, previous={}, token, now, signal, fetcher, fallback, deadline=now+18000}) {
  const budget = {retries:2,deadline}
  const read = (url,parse) => request(url,signal,token,fetcher,{read:parse,budget})
  const get = path => read(api+path,r=>r.json())
  const retained = []
  // Fetch the integrity-checked previous bundle at most once, only on failure.
  let prior
  const metric = async (name,load,reuse) => {
    try { return await load() }
    catch (err) {
      if (!fallback) throw err
      const last = await (prior ??= fallback())
      if (!last) throw err
      retained.push(name)
      const reason = /^(GitHub HTTP |Incomplete GitHub search$|Refresh deadline)/.test(err.message)
        ? err.message : err.name
      console.warn('MIDNIGHT retained',name,reason)
      return reuse(last)
    }
  }
  const search = (type,query) => {
    const params = new URLSearchParams({q:'author:'+user+' is:public '+query,per_page:'1'})
    return read(api+'/search/'+type+'?'+params,async response=>{
      const result = await response.json()
      if (result?.incomplete_results !== false || !integer(result.total_count)) throw Error('Incomplete GitHub search')
      return result.total_count
    })
  }
  const inventory = async () => {
    const repos = []
    for (let page=1;;page++) {
      const batch = await get('/users/'+user+'/repos?type=owner&sort=full_name&per_page=100&page='+page)
      if (!Array.isArray(batch)) throw Error('Incomplete repository inventory')
      for (const r of batch) {
        if (r.private !== false || r.owner?.login?.toLowerCase() !== user) continue
        if (!integer(r.id) || !integer(r.stargazers_count) || !r.name ||
            r.full_name !== r.owner.login+'/'+r.name) throw Error('Malformed repository record')
        repos.push(r)
      }
      if (batch.length < 100) break
    }
    if (!repos.length || new Set(repos.map(r=>r.id)).size !== repos.length) throw Error('Repository inventory changed')
    return repos
  }
  const fetchLanguages = async repos => {
    const languages = new Map(), next = {}
    const sources = repos.filter(r=>!r.fork && r.name.toLowerCase()!==user)
    for (const r of sources) {
      const signature = [r.pushed_at,r.size,r.default_branch,r.language].join('|')
      const entry = previous[r.id]
      const cached = entry && entry.signature===signature && now-entry.checked<4*3600000
      const bytes = cached ? entry.bytes : await get('/repos/'+user+'/'+encodeURIComponent(r.name)+'/languages')
      if (!bytes || typeof bytes !== 'object' || Array.isArray(bytes)) throw Error('Missing languages')
      for (const [name,value] of Object.entries(bytes)) {
        if (!integer(value)) throw Error('Invalid language breakdown')
        languages.set(name,(languages.get(name)||0)+value)
      }
      next[r.id] = cached ? entry : {signature,checked:now,bytes}
    }
    return {bytes:Object.fromEntries([...languages].sort(([a],[b])=>a<b?-1:a>b?1:0)),cache:next}
  }
  const calendar = () => metric('calendar',async()=>{
    const page = await read(calendarURL,r=>r.text())
    const instant = new Date(now).toISOString()
    const window = (await engine).calendar(page,instant)
    return {...window,as_of_date:instant.slice(0,10)}
  },last=>last)
  const repoStats = async () => {
    const repos = await metric('inventory',inventory,()=>null)
    if (!repos) {
      const last = await prior
      retained.push('languages')
      return {stars:last.stars,repositories:last.repositories,bytes:last.language_bytes,cache:previous}
    }
    const language = await metric('languages',()=>fetchLanguages(repos),
      last=>({bytes:last.language_bytes,cache:previous}))
    return {stars:repos.reduce((sum,r)=>sum+r.stargazers_count,0),repositories:repos.length,...language}
  }
  // All-time counts can run while the calendar and interpreter are loading.
  const totals = async () => [
    await metric('pull_requests',()=>search('issues','is:pr'),last=>last.pull_requests),
    await metric('issues',()=>search('issues','is:issue'),last=>last.issues)
  ]
  const dated = async () => {
    const window = await calendar()
    const commits = await metric('commits',()=>search('commits','author-date:'+window.from+'..'+window.through),
      last=>last.commits)
    return {window,commits}
  }
  const [{window,commits},repos,[pull_requests,issues]] = await Promise.all([dated(),repoStats(),totals()])
  if (retained.length === 6) throw Error('Incomplete collection, all sources unavailable')
  const snapshot = {
    user, from:window.from, through:window.through, as_of_date:window.as_of_date,
    stars:repos.stars, repositories:repos.repositories, commits, pull_requests, issues,
    language_bytes:repos.bytes,daily_counts:window.daily_counts
  }
  // The public commit count can briefly refer to the preceding UTC window.
  if (retained.includes('commits')) {
    const last = await prior
    const range = last.commit_window ?? {from:last.from,through:last.through}
    if (range.from!==window.from || range.through!==window.through) snapshot.commit_window = range
  }
  return {snapshot,languages:repos.cache,retained:retained.sort()}
}
