import { getStore } from '@netlify/blobs'
import { createHash } from 'node:crypto'
import { gunzipSync } from 'node:zlib'

export const manifest = 'calendar-v1'
export const hash = b => createHash('sha256').update(b).digest('hex')
export const slotKey = slot => 'art-' + slot + '.gz'
export const paths = new Set(['/profile.json'])
for (const suffix of ['.svg','-compact.svg']) {
  for (const part of ['overview','streak']) paths.add('/stats/'+part+suffix)
  for (const theme of ['dark','light']) {
    paths.add('/galaxy/timeline-'+theme+suffix)
    paths.add('/pacman/calendar-'+theme+suffix)
  }
}

export function storage(context) {
  return getStore({name:context.deploy.context === 'production' ? 'midnight' : 'midnight-staging', consistency:'strong'})
}

export function unpack(compressed, expected) {
  if (expected && hash(compressed) !== expected) throw Error('Archive integrity check failed')
  const files = JSON.parse(gunzipSync(compressed,{maxOutputLength:8*1024*1024}))
  for (const path of paths) {
    const body = files[path]
    if (!body || (path.endsWith('.svg') && (!body.startsWith('<svg ') || !body.trim().endsWith('</svg>'))))
      throw Error('Incomplete rendered bundle')
  }
  const data = JSON.parse(files['/profile.json'])
  const version = hash(files['/profile.json']).slice(0,20)
  if (data.user!=='md-suleiman'|| data.daily_counts.length<365 || data.daily_counts.length>372)
    throw Error('Invalid fallback')
  return {files,version}
}
