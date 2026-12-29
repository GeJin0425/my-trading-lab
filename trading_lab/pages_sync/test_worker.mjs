import test from 'node:test'
import assert from 'node:assert/strict'
import {createHash} from 'node:crypto'
import worker from './worker.mjs'

test('only verified published releases replace the last good board', async t => {
  const pages = new Map()
  const stored = new Map()
  const env = {
    BOARDS: {
      async getWithMetadata(key) {
        const record = stored.get(key)
        return record ? {value:new Response(record.bytes).body, metadata:record.metadata} : {}
      },
      async put(key, bytes, {metadata}) { stored.set(key, {bytes,metadata}) }
    },
    ASSETS:{fetch:() => new Response('static backup')}
  }
  const request = (path, method='GET') => worker.fetch(new Request('https://example.org' + path, {method}), env)
  function publish(release, names) {
    const boards = {}
    for (const name of names) {
      const html = '<!doctype html><head><meta name="boards-release" content="' + release + '/' + name + '"></head>'
      boards[name] = createHash('sha256').update(html).digest('hex')
      pages.set(name+'.html', html)
    }
    pages.set('manifest.json',JSON.stringify({release,boards}))
  }
  t.mock.method(globalThis,'fetch',async url => {
    assert.ok(url.startsWith('https://gejin0425.github.io/my-trading-lab/boards-v1/'))
    const file = new URL(url).pathname.split('/').pop()
    return pages.has(file) ? new Response(pages.get(file)) : new Response(null,{status:404})
  })
  assert.equal((await request('/sync')).status,405)
  assert.equal(await (await request('/')).text(), 'static backup')
  publish('99-1',['gr50','cr18','ur30'])
  assert.equal((await request('/sync','POST')).status,200)
  for (const [path,name] of [['/','gr50'],['/cr18/','cr18'],['/ur30/','ur30']]) {
    const html = await request(path)
    assert.equal(html.headers.get('X-Boards-Release'),'99-1')
    assert.equal(await html.text(),pages.get(name+'.html'))
  }
  publish('100-1',['gr50','ur30'])
  assert.equal((await request('/sync','POST')).status,200)
  assert.equal((await request('/cr18/')).headers.get('X-Boards-Release'),'99-1')
  publish('100-2',['gr50'])
  pages.set('gr50.html',pages.get('gr50.html')+'bad')
  assert.equal((await request('/sync','POST')).status,503)
  publish('98-1',['gr50'])
  assert.equal((await (await request('/sync','POST')).json()).result.gr50,'older')
  assert.equal((await request('/')).headers.get('X-Boards-Release'),'100-1')
  pages.clear()
  assert.equal((await request('/sync','POST')).status,503)
  assert.equal((await request('/ur30/')).headers.get('X-Boards-Release'),'100-1')
})
