// WebAssembly is bundled with the scheduled job only. No remote code or wheels.
import { loadPyodide } from 'pyodide'
import { readFile } from 'node:fs/promises'

let ready
async function initialize() {
  const runtime = await loadPyodide()
  const files = [
    ...['arcade','cards','galaxy','github_data','refresh','svg','timeline'].map(n => 'scripts/' + n + '.py'),
    'artwork/galaxy/disk.webp', 'artwork/galaxy/disk-compact.webp', 'netlify/lib/render.py'
  ]
  for (const path of files) {
    const target = '/midnight/' + path
    runtime.FS.mkdirTree(target.slice(0, target.lastIndexOf('/')))
    runtime.FS.writeFile(target, await readFile(path))
  }
  runtime.runPython("import sys; sys.path[:0] = ['/midnight/scripts', '/midnight/netlify/lib']; import render")
  const window = runtime.globals.get('render').calendar_window
  const encode = runtime.globals.get('render').encode
  return {
    calendar(page, now) { return JSON.parse(window(page, now)) },
    render(snapshot) { return encode(JSON.stringify(snapshot)) }
  }
}
export function renderer() {
  return ready ??= initialize().catch(error => { ready = undefined; throw error })
}
