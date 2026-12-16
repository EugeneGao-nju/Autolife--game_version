import { stripTypeScriptTypes } from 'node:module'
import { DatabaseSync } from 'node:sqlite'
import { createServer } from 'node:http'
import { existsSync, mkdirSync, readFileSync } from 'node:fs'
import { basename, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'
import { initial, terrainSample, settlementSample, apply, tick, view, catalog } from './world-v2.mjs'

import { artNames } from '../client/world-v2/art.js'

const artFiles = new Set(artNames.map((name) => '/gpt/' + name + '.png'))
const village = process.env.V2_SETTLEMENT
if (village !== undefined && process.env.V2_TERRAIN !== undefined)
  throw Error('Select one isolated sample')
const sample = village ?? process.env.V2_TERRAIN
// A Zero bridge never opens this database, so it cannot collide with a sample
// save. V2_DB selects one explicit save and stays exclusive with every switch.
const explicit = process.env.V2_DB
if (explicit !== undefined && (sample !== undefined || process.env.V2_TEST !== undefined))
  throw Error('V2_DB cannot be combined with a sample or test save')
if (sample !== undefined && (!/^\d{1,20}$/.test(sample) || process.env.V2_TEST))
  throw Error('Sample requires a separate numeric save ID')
const root = new URL('../', import.meta.url)
const treeSource = stripTypeScriptTypes(
  readFileSync(new URL('client/grass-sandbox/trees.ts', root), 'utf8'),
)
const dir = new URL('.work/world-v2/', root)
mkdirSync(dir, { recursive: true })
const dbPath = explicit
  ? resolve(fileURLToPath(root), explicit)
  : fileURLToPath(
      new URL(
        sample ? (village ? 'settlement-' : 'terrain-') + sample + '.sqlite' : /^\d+$/.test(process.env.V2_TEST)
          ? 'test-' + process.env.V2_TEST + '.sqlite'
          : 'frontier-v2.sqlite',
        dir,
      ),
    )
// An explicit save is never created silently; copy one first.
if (explicit && !existsSync(dbPath)) throw Error('V2_DB save does not exist: ' + dbPath)
const db = new DatabaseSync(dbPath)
db.exec(
  'PRAGMA locking_mode=EXCLUSIVE; CREATE TABLE IF NOT EXISTS world(id INTEGER PRIMARY KEY, body TEXT); CREATE TABLE IF NOT EXISTS history(rev INTEGER PRIMARY KEY, time INTEGER, action TEXT)',
)
const save = db.prepare('INSERT OR REPLACE INTO world VALUES(1,?)')
let state =
  JSON.parse(db.prepare('SELECT body FROM world').get()?.body ?? 'null') ??
  (village ? settlementSample() : sample ? terrainSample() : initial())
// An explicit save must already hold a world; never start a new one in it.
if (explicit && !state) throw Error('V2_DB save has no world state: ' + dbPath)
save.run(JSON.stringify(state))
function commit(s, a, source = 'client') {
  db.exec('BEGIN IMMEDIATE')
  try {
    save.run(JSON.stringify(s))
    if (a)
      db.prepare('INSERT INTO history VALUES(?,?,?)').run(
        s.rev,
        s.time,
        JSON.stringify({
          source,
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
// Time only moves when a host asks for it. A shared-world session that must
// stay frozen sets V2_NO_TICK=1 so nothing changes behind the player's back.
if (process.env.V2_NO_TICK !== '1')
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
      return send({ ...view(state), catalog: Object.fromEntries(
        Object.entries(catalog).filter(([k]) => state.grant.types.includes(k))
      ), navigation: 2, save: basename(dbPath) })
    if (req.url.startsWith('/history')) {
      const since = Number(new URL(req.url, 'http://localhost').searchParams.get('since') ?? 0)
      if (!Number.isSafeInteger(since) || since < 0) return send({}, 400)
      const rows = db
        .prepare('SELECT rev,time,action FROM history WHERE rev > ? ORDER BY rev')
        .all(since)
        .slice(-200)
      return send({ rows: rows.map((row) => ({
        rev: row.rev, time: row.time, ...JSON.parse(row.action),
      })) })
    }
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
    if (artFiles.has(req.url)) {
      try {
        const png = readFileSync(new URL('assets/world-v2' + req.url, root))
        res.writeHead(200, { 'Content-Type': 'image/png' })
        return res.end(png)
      } catch {
        return send({}, 404)
      }
    }
    const file = {
      '/art.js': 'art.js',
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
    req.method !== 'POST' ||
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
    commit(s, a, req.headers['x-zero-channel'] === '1' ? 'zero-bridge' : 'client')
    send({ ...view(state), message, blockedDoor })
  } catch (e) {
    send({ ...view(state), error: e.code ? '写入失败' : e.message }, 409)
  }
}).listen(Number(process.env.PORT || 3000), process.env.V2_HOST || '127.0.0.1')
