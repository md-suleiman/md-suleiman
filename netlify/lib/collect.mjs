// Only public results. The credential, if configured, goes only to api.github.com.
const user = 'md-suleiman'
const api = 'https://api.github.com'
const calendarURL = 'https://github.com/users/' + user + '/contributions'
const integer = x => Number.isSafeInteger(x) && x >= 0
const pause = ms => new Promise(resolve => setTimeout(resolve, ms))

export async function request(url, signal, token, fetcher=fetch) {
  const headers = { 'User-Agent': 'md-suleiman-midnight', 'Accept-Language':'en-US', 'Cache-Control':'no-cache' }
  if (new URL(url).origin === api) {
    if (token) headers.Authorization = 'Bearer ' + token
    headers.Accept = 'application/vnd.github+json'
    headers['X-GitHub-Api-Version'] = '2022-11-28'
  }
  for (let attempt = 0; ; attempt++) {
    signal.throwIfAborted()
    let r
    try {
      r = await fetcher(url, {headers, signal:AbortSignal.any([signal, AbortSignal.timeout(6500)]), redirect:'error'})
    } catch (err) {
      if (attempt || signal.aborted) throw err
      await pause(450)
      continue
    }
    if (r.ok) return r
    const retry = r.headers.get('retry-after')
    const exhausted = r.headers.get('x-ratelimit-remaining') === '0'
    const delay = retry ? Number(retry)*1000 : 600
    if (exhausted || (!retry && [403,429].includes(r.status)) || attempt ||
        !Number.isFinite(delay) || delay > 1600 || ![403,408,429,500,502,503,504].includes(r.status))
      throw Error('GitHub HTTP ' + r.status + (exhausted ? ' rate limit' : ''))
    await pause(Math.max(450, delay))
  }
}

export async function collect({engine, previous={}, token, now, signal, fetcher}) {
  const get = async path => (await request(api + path,signal,token,fetcher)).json()
  const search = async (type, query) => {
    const params = new URLSearchParams({q:'author:'+user+' is:public '+query, per_page:'1'})
    const result = await get('/search/'+type+'?'+params)
    if (result.incomplete_results !== false || !integer(result.total_count)) throw Error('Incomplete GitHub search')
    return result.total_count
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
  const [window, repos] = await Promise.all([
    request(calendarURL,signal,null,fetcher).then(r=>r.text()).then(async page=>(await engine).calendar(page, new Date(now).toISOString())),
    inventory()
  ])
  const languages = {}, next = {}
  const sources = repos.filter(r=>!r.fork && r.name.toLowerCase()!==user)
  // Recheck unchanged repositories periodically in case Linguist indexed a push late.
  const fetchLanguages = async () => {
    for (const r of sources) {
      const signature = [r.pushed_at,r.size,r.default_branch,r.language].join('|')
      const entry = previous[r.id]
      const cached = entry && entry.signature===signature && now-entry.checked<4*3600000
      const bytes = cached ? entry.bytes : await get('/repos/'+user+'/'+encodeURIComponent(r.name)+'/languages')
      if (!bytes || typeof bytes !== 'object' || Array.isArray(bytes)) throw Error('Missing languages')
      for (const [name,value] of Object.entries(bytes)) {
        if (!integer(value)) throw Error('Invalid language breakdown')
        languages[name] = (languages[name] || 0) + value
      }
      next[r.id] = cached ? entry : {signature,checked:now,bytes}
    }
  }
  const searches = async () => [
    await search('commits','author-date:'+window.from+'..'+window.through),
    await search('issues','is:pr'), await search('issues','is:issue')
  ]
  const [[commits,pull_requests,issues]] = await Promise.all([searches(),fetchLanguages()])
  const snapshot = {
    user, from:window.from, through:window.through, as_of_date:new Date(now).toISOString().slice(0,10),
    stars:repos.reduce((sum,r)=>sum+r.stargazers_count,0), repositories:repos.length,
    commits, pull_requests, issues, language_bytes:Object.fromEntries(Object.entries(languages).sort(([a],[b])=>a<b?-1:a>b?1:0)),
    daily_counts:window.daily_counts
  }
  return {snapshot, languages:next}
}
