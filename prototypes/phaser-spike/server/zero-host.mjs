// Agent 0 host for the current V2 engine. Single writer: decisions arrive on
// stdin, the HTTP side only serves the world view, the client and captures.
import { stripTypeScriptTypes } from 'node:module'
import { DatabaseSync } from 'node:sqlite'
import { createServer } from 'node:http'
import {
  appendFileSync,
  existsSync,
  lstatSync,
  mkdirSync,
  readFileSync,
  renameSync,
  writeFileSync,
} from 'node:fs'
import { basename, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'
import { createInterface } from 'node:readline'
import { catalog, view } from './world-v2.mjs'
import {
  brief,
  experiment,
  grantComplete,
  normalizeAction,
  regionOf,
  rectAround,
  runAction,
  summary,
} from './zero-v2.mjs'
import { artNames } from '../client/world-v2/art.js'

const viewOnly = process.env.V2_VIEW_ONLY === '1'
const root = new URL('../', import.meta.url)
const rootPath = fileURLToPath(root)
const captureDir = process.env.V2_CAPTURE_DIR
  ? resolve(rootPath, process.env.V2_CAPTURE_DIR)
  : null
const statusFile = process.env.V2_STATUS_FILE
  ? resolve(rootPath, process.env.V2_STATUS_FILE)
  : null
const snapshotDir = process.env.V2_SNAPSHOT_DIR
  ? resolve(rootPath, process.env.V2_SNAPSHOT_DIR)
  : null
const host = process.env.V2_HOST || '127.0.0.1'
for (const dir of [captureDir, snapshotDir]) {
  if (!dir) continue
  if (!['127.0.0.1', '::1', 'localhost'].includes(host))
    throw Error('捕获与快照接口仅允许回环地址')
  mkdirSync(dir, { recursive: true })
  if (lstatSync(dir).isSymbolicLink()) throw Error('目录不能是符号链接')
}
const artFiles = new Set(artNames.map((name) => '/gpt/' + name + '.png'))
const treeSource = stripTypeScriptTypes(
  readFileSync(new URL('client/grass-sandbox/trees.ts', root), 'utf8'),
)
const dbPath = process.env.V2_DB
  ? resolve(rootPath, process.env.V2_DB)
  : resolve(rootPath, '.work/world-v2/zero-v2.sqlite')
if (viewOnly && !existsSync(dbPath)) throw Error('只读观察需要已有实验存档')
const db = new DatabaseSync(dbPath, { readOnly: viewOnly })
if (viewOnly) db.exec('PRAGMA query_only=ON')
else
  db.exec(
    'PRAGMA locking_mode=EXCLUSIVE; CREATE TABLE IF NOT EXISTS world(id INTEGER PRIMARY KEY, body TEXT); CREATE TABLE IF NOT EXISTS history(rev INTEGER PRIMARY KEY, time INTEGER, action TEXT); CREATE TABLE IF NOT EXISTS zero_actions(seq INTEGER PRIMARY KEY AUTOINCREMENT, rev INTEGER, time INTEGER, action TEXT)',
  )
const save = viewOnly ? null : db.prepare('INSERT OR REPLACE INTO world VALUES(1,?)')
const logAction = viewOnly
  ? null
  : db.prepare('INSERT INTO zero_actions(rev,time,action) VALUES(?,?,?)')
const restored = JSON.parse(db.prepare('SELECT body FROM world').get()?.body ?? 'null')
if (viewOnly && !restored) throw Error('只读观察需要已有实验存档')
let state = restored ?? experiment(process.env.V2_SAMPLE)
if (!viewOnly) {
  if (!grantComplete(state))
    throw Error('存档没有完整的宿主创造授权')
  save.run(JSON.stringify(state))
}
let previous = null
let baseline = null

function commit(s, action, history = true) {
  let actionSeq = null
  db.exec('BEGIN IMMEDIATE')
  try {
    save.run(JSON.stringify(s))
    if (action && history)
      db.prepare('INSERT INTO history VALUES(?,?,?)').run(
        s.rev,
        s.time,
        JSON.stringify({
          source: 'zero-channel',
          command: action,
          map: state.map,
          issuedAt: state.time,
          priorSeq: state.seq,
          seq: s.seq,
        }),
      )
    if (action)
      actionSeq = Number(logAction.run(s.rev, s.time, JSON.stringify(action)).lastInsertRowid)
    db.exec('COMMIT')
    state = s
  } catch (e) {
    db.exec('ROLLBACK')
    throw e
  }
  return actionSeq
}

function logSeq() {
  try {
    const row = db.prepare('SELECT MAX(seq) AS seq FROM zero_actions').get()
    return row && Number.isSafeInteger(row.seq) ? row.seq : 0
  } catch {
    return 0
  }
}

function cameraFor(action, s) {
  if (action.op === 'edit') return action.cells[0]
  return s.camera
}

function reply(line) {
  let request
  try {
    request = JSON.parse(line)
  } catch {
    return { error: 'JSON 格式错误' }
  }
  const mode = request?.mode
  try {
    if (mode === 'observe') {
      const out = brief(state, { previous, baseline })
      previous = summary(state)
      out.log_seq = logSeq()
      return out
    }
    if (mode === 'digest') return summary(state)
    if (mode === 'baseline') {
      baseline = request.summary ?? null
      return { ok: true }
    }
    if (mode === 'actions') {
      const since = Number.isSafeInteger(request.since) ? request.since : 0
      const rows = db
        .prepare('SELECT seq, rev, time, action FROM zero_actions WHERE seq > ? ORDER BY seq')
        .all(since)
      return {
        rows: rows.map((row) => ({
          seq: row.seq,
          rev: row.rev,
          time: row.time,
          action: JSON.parse(row.action),
        })),
      }
    }
    if (mode === 'snapshot') {
      if (!snapshotDir) return { error: '未配置快照目录' }
      const name = request.name
      if (typeof name !== 'string' || !/^[A-Za-z0-9._-]{1,64}$/.test(name) || name.includes('..'))
        return { error: '快照名称无效' }
      const file = resolve(snapshotDir, name + '.sqlite')
      if (!file.startsWith(snapshotDir + '\\') && !file.startsWith(snapshotDir + '/'))
        return { error: '快照路径无效' }
      const temp = file + '.tmp-' + process.pid + '-' + Date.now()
      const image = db.serialize()
      writeFileSync(temp, image, { flag: 'wx' })
      renameSync(temp, file)
      return { saved: true, file, bytes: image.length, rev: state.rev, time: state.time }
    }
    if (mode === 'look') {
      const mapId = request.map ?? state.map
      const m = state.maps[mapId]
      if (!m) return { error: '地图不存在：' + mapId }
      const center =
        mapId === state.map ? state.p : [Math.floor(m.w / 2), Math.floor(m.h / 2)]
      return regionOf(state, mapId, request.rect ?? rectAround(center))
    }
    if (mode === 'wait') return { rev: state.rev, saved: false }
    if (mode !== 'preview' && mode !== 'commit')
      return { error: '未知模式：' + String(mode) }
    if (viewOnly) return { saved: false, rev: state.rev, error: '只读观察模式不能写入' }
    const action = normalizeAction(request.action)
    if (action.op === 'wait') return { rev: state.rev, saved: false }
    const result = runAction(state, action)
    if (mode === 'preview') return { ok: true, rev: state.rev }
    if (action.op === 'look') return { rev: state.rev, saved: false, look: result.look }
    const next = result.s
    next.camera = cameraFor(action, next)
    const actionSeq = commit(next, action, action.op !== 'tick')
    return {
      saved: true,
      rev: state.rev,
      time: state.time,
      message: result.message ?? null,
      blockedDoor: result.blockedDoor ?? null,
      ticked: Boolean(result.ticked),
      action_seq: actionSeq,
      log_seq: logSeq(),
    }
  } catch (e) {
    return { saved: false, rev: state.rev, error: e.code ? '保存失败' : e.message }
  }
}

createInterface({ input: process.stdin }).on('line', (line) => {
  if (line.trim()) console.log(JSON.stringify(reply(line)))
})

async function packet(req, limit) {
  const chunks = []
  let size = 0
  for await (const chunk of req) {
    size += chunk.length
    if (size > limit) throw Error('记录超过大小限制')
    chunks.push(chunk)
  }
  return Buffer.concat(chunks)
}

function saveCapture(name, body) {
  const file = resolve(captureDir, name)
  if (!file.startsWith(captureDir + '\\') && !file.startsWith(captureDir + '/'))
    throw Error('捕获路径无效')
  const temp = file + '.tmp-' + process.pid + '-' + Date.now()
  writeFileSync(temp, body, { flag: 'wx' })
  renameSync(temp, file)
  appendFileSync(
    resolve(captureDir, 'captures.jsonl'),
    JSON.stringify({ file: basename(file), bytes: body.length, capturedAt: Date.now() }) + '\n',
  )
}

createServer(async (req, res) => {
  res.setHeader('Cache-Control', 'no-store')
  const send = (data, status = 200) => {
    res.writeHead(status, { 'Content-Type': 'application/json' })
    res.end(JSON.stringify(data))
  }
  if (req.method === 'POST' && captureDir && req.url?.startsWith('/capture')) {
    try {
      const url = new URL(req.url, 'http://localhost')
      const png = url.pathname === '/capture.png'
      const webm = url.pathname === '/capture.webm'
      if (!png && !webm) return send({ saved: false }, 404)
      if (png && req.headers['content-type'] !== 'image/png')
        throw Error('PNG 类型无效')
      if (webm && !req.headers['content-type']?.startsWith('video/webm'))
        throw Error('WebM 类型无效')
      const body = await packet(req, png ? 8 * 1024 * 1024 : 128 * 1024 * 1024)
      if (png && body.subarray(0, 8).toString('hex') !== '89504e470d0a1a0a')
        throw Error('PNG 内容无效')
      if (webm && body.subarray(0, 4).toString('hex') !== '1a45dfa3')
        throw Error('WebM 内容无效')
      const rev = url.searchParams.get('rev')
      const time = url.searchParams.get('time')
      if (png && (!/^\d+$/.test(rev) || !Number.isSafeInteger(Number(rev))))
        throw Error('截图 revision 无效')
      if (png && time !== null && (!/^\d+$/.test(time) || !Number.isSafeInteger(Number(time))))
        throw Error('截图时间无效')
      const name = png
        ? 'rev-' + Number(rev) + (time === null ? '' : '-time-' + Number(time)) + '.png'
        : 'recording-' + Date.now() + '.webm'
      saveCapture(name, body)
      return send({ saved: true, kind: png ? 'screenshot' : 'recording', bytes: body.length })
    } catch (e) {
      return send({ saved: false, error: e.message }, 400)
    }
  }
  if (req.method === 'GET') {
    if (req.url === '/state') {
      const experimentStatus =
        statusFile && existsSync(statusFile)
          ? JSON.parse(readFileSync(statusFile, 'utf8'))
          : null
      return send({
        ...view(state),
        zero: true,
        camera: state.camera,
        catalog: Object.fromEntries(
          Object.entries(catalog).filter(([k]) => state.grant.types.includes(k)),
        ),
        navigation: 2,
        capture: Boolean(captureDir),
        experiment: experimentStatus,
      })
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
      '/': 'index.html',
      '/art.js': 'art.js',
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
  // World decisions never arrive over HTTP; only the stdin channel may write.
  return send({}, 403)
}).listen(Number(process.env.PORT || 3000), host)
