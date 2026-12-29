// A refresh only reads the fixed public Pages build. No client-provided files,
// destinations, versions or credentials are accepted.
const upstream = 'https://gejin0425.github.io/my-trading-lab/boards-v1/'
const paths = new Map([['/', 'gr50'], ['/cr18/', 'cr18'], ['/ur30/', 'ur30']])
const releaseId = /^\d{1,16}-\d{1,8}$/
const key = name => 'boards-v1/' + name
const visible = { 'Content-Type': 'text/html; charset=utf-8', 'Cache-Control': 'no-store',
  'X-Content-Type-Options': 'nosniff', 'Referrer-Policy': 'strict-origin-when-cross-origin' }

function newer(candidate, saved) {
  if (!saved) return true
  const [id, attempt] = candidate.split('-').map(BigInt)
  const [oldId, oldAttempt] = saved.split('-').map(BigInt)
  return id > oldId || (id === oldId && attempt > oldAttempt)
}

async function download(file, tag, maxSize) {
  const controller = new AbortController()
  const timer = setTimeout(() => controller.abort(), 8000)
  try {
    const res = await fetch(upstream + file + '?v=' + tag, { redirect: 'manual', signal: controller.signal })
    if (res.status !== 200 || Number(res.headers.get('Content-Length')) > maxSize) throw Error('origin')
    const bytes = await res.arrayBuffer()
    if (!bytes.byteLength || bytes.byteLength > maxSize) throw Error('size')
    return bytes
  } finally { clearTimeout(timer) }
}

async function refresh(env) {
  // Visitors use the last confirmed page even while GitHub Pages is unavailable.
  const manifest = JSON.parse(new TextDecoder().decode(await download('manifest.json', Math.floor(Date.now()/10000), 4096)))
  const release = manifest.release
  if (!releaseId.test(release) || !manifest.boards) throw Error('manifest')
  const result = {}
  for (const name of paths.values()) {
    const expected = manifest.boards[name]
    if (!expected) { result[name] = 'missing'; continue }
    if (!/^[0-9a-f]{64}$/.test(expected)) throw Error('digest')
    const saved = await env.BOARDS.getWithMetadata(key(name), {type:'stream',cacheTtl:30})
    if (saved.value) await saved.value.cancel()
    if (!newer(release,saved.metadata?.release)) {
      result[name] = saved.metadata?.release === release ? 'current' : 'older'
      continue
    }
    const bytes = await download(name + '.html', release, 8 * 1024 * 1024)
    const head = new TextDecoder().decode(bytes.slice(0,4096))
    const marker = '<meta name="boards-release" content="' + release + '/' + name + '">'
    const hash = new Uint8Array(await crypto.subtle.digest('SHA-256', bytes))
    const actual = Array.from(hash, b => b.toString(16).padStart(2,'0')).join('')
    if (!head.includes(marker) || actual !== expected) throw Error('incomplete ' + name)
    // The HTML, CSS, scripts and data change as a single value per board.
    await env.BOARDS.put(key(name), bytes, {metadata:{release,sha256:actual}})
    result[name] = 'updated'
  }
  return {release, result}
}

export default {
  async fetch(request,env) {
    const path = new URL(request.url).pathname
    if (path === '/sync') {
      if (request.method !== 'POST') return new Response(null,{status:405, headers:{Allow:'POST'}})
      try {
        return Response.json(await refresh(env), {headers:{'Cache-Control':'no-store'}})
      } catch (error) {
        console.warn('Board update failed', error.message.slice(0,120))
        return Response.json({error:'Refresh unavailable'}, {status:503})
      }
    }
    const board = paths.get(path)
    if (!board) return env.ASSETS.fetch(request)
    if (!['GET','HEAD'].includes(request.method)) return new Response(null,{status:405,headers:{Allow:'GET, HEAD'}})
    try {
      const {value,metadata} = await env.BOARDS.getWithMetadata(key(board),{type:'stream',cacheTtl:30})
      if (value && metadata?.release) {
        return new Response(request.method === 'HEAD' ? null : value, {headers: {
          ...visible, 'X-Boards-Release': metadata.release, 'X-Boards-Source':'kv'
        }})
      }
    } catch (error) { console.warn('Board read failed', board, error.message.slice(0,120)) }
    return env.ASSETS.fetch(request)
  }
}
