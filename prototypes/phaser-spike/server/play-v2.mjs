import { stripTypeScriptTypes } from 'node:module'
import { DatabaseSync } from 'node:sqlite'
import { createServer } from 'node:http'
import { mkdirSync, readFileSync } from 'node:fs'
import { initial, apply, tick, view, catalog } from './world-v2.mjs'

import { createInterface } from 'node:readline'
import { enableCreative, experiment, handle } from './zero-v2.mjs'

const zero = process.env.V2_ZERO === '1'
const root = new URL('../', import.meta.url)
const treeSource = stripTypeScriptTypes(
  readFileSync(new URL('client/grass-sandbox/trees.ts', root), 'utf8'),
)
const dir = new URL('.work/world-v2/', root)
mkdirSync(dir, { recursive: true })
const db = new DatabaseSync(
  new URL(
    /^\d+$/.test(process.env.V2_TEST)
      ? (zero ? 'zero-test-' : 'test-') + process.env.V2_TEST + '.sqlite'
      : zero ? 'zero-v2.sqlite' : 'frontier-v2.sqlite',
    dir,
  ),
)
db.exec(
  'PRAGMA locking_mode=EXCLUSIVE; CREATE TABLE IF NOT EXISTS world(id INTEGER PRIMARY KEY, body TEXT); CREATE TABLE IF NOT EXISTS history(rev INTEGER PRIMARY KEY, time INTEGER, action TEXT)',
)
const save = db.prepare('INSERT OR REPLACE INTO world VALUES(1,?)')
let state =
  JSON.parse(db.prepare('SELECT body FROM world').get()?.body ?? 'null') ??
  (zero ? experiment() : initial())
if (zero) enableCreative(state)
save.run(JSON.stringify(state))
function commit(s, a) {
  db.exec('BEGIN IMMEDIATE')
  try {
    save.run(JSON.stringify(s))
    if (a)
      db.prepare('INSERT INTO history VALUES(?,?,?)').run(
        s.rev,
        s.time,
        JSON.stringify({
          ...(zero ? { source: 'zero-channel' } : {}),
          command: a,
          map: state.map,
          issuedAt: state.time,
          priorSeq: state.seq,
          seq: s.seq,
        }),
      )
    db.exec('COMMIT')
    state = s
  } catch (e) {
    db.exec('ROLLBACK')
    throw e
  }
}
if (zero) {
  createInterface({ input: process.stdin }).on('line', line => {
    console.log(JSON.stringify(handle(state, line, commit)))
  })
}
setInterval(() => {
  const s = structuredClone(state)
  tick(s)
  commit(s)
}, 1000)
createServer(async (req, res) => {
  res.setHeader('Cache-Control', 'no-store')
  const send = (data, status = 200) => {
    res.writeHead(status, { 'Content-Type': 'application/json' })
    res.end(JSON.stringify(data))
  }
  if (req.method === 'GET') {
    if (req.url === '/state')
      return send({ ...view(state), zero, camera: state.camera, catalog, navigation: 2 })
    if (req.url === '/trees.js') {
      res.writeHead(200, { 'Content-Type': 'application/javascript' })
      return res.end(treeSource)
    }
    if (/^\/(bookshelf|desk|lamp-on|lamp-off)\.png$/.test(req.url)) {
      res.writeHead(200, { 'Content-Type': 'image/png' })
      return res.end(
        readFileSync(new URL('assets/scene-preview/furniture' + req.url, root)),
      )
    }
    const file = {
      '/': 'index.html',
      '/game.js': 'game.js',
      '/style.css': 'style.css',
    }[req.url]
    if (!file) return send({}, 404)
    res.writeHead(200, {
      'Content-Type': file.endsWith('js')
        ? 'application/javascript'
        : file.endsWith('css')
          ? 'text/css'
          : 'text/html; charset=utf-8',
    })
    return res.end(readFileSync(new URL('client/world-v2/' + file, root)))
  }
  if (
    zero || req.method !== 'POST' ||
    !['/act', '/preview'].includes(req.url) ||
    req.headers['content-type'] !== 'application/json'
  )
    return send({}, 403)
  try {
    let body = ''
    req.setEncoding('utf8')
    for await (const part of req) {
      body += part
      if (body.length > 4096) throw Error('请求过大')
    }
    const a = JSON.parse(body)
    const { s, message, blockedDoor } = apply(state, a)
    if (req.url === '/preview') return send({ ok: true })
    commit(s, a)
    send({ ...view(state), message, blockedDoor })
  } catch (e) {
    send({ ...view(state), error: e.code ? '写入失败' : e.message }, 409)
  }
}).listen(Number(process.env.PORT || 3000), process.env.V2_HOST || '127.0.0.1')
