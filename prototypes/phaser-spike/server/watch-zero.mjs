// Node 24. Only reads the existing Zero host's public V2 state, never SQLite/stdin.
import { createServer } from 'node:http'
import { readFileSync } from 'node:fs'

const source = Number(process.argv[2] || 3010)
const port = Number(process.argv[3] || 3011)
if (source === port || ![source, port].every(n => Number.isInteger(n) && n > 0 && n <= 65535))
  throw Error('Expected distinct source and observer ports')
const page = readFileSync(new URL('../client/world-v2/watch-zero.html', import.meta.url))
createServer(async (req, res) => {
  res.setHeader('Cache-Control', 'no-store')
  res.setHeader('Content-Security-Policy', "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; frame-ancestors 'none'")
  if (req.method !== 'GET' || req.headers.host !== '127.0.0.1:' + port)
    return res.writeHead(403).end()
  if (req.url === '/') return res.writeHead(200, {'Content-Type':'text/html; charset=utf-8'}).end(page)
  if (req.url !== '/state') return res.writeHead(404).end()
  try {
    const r = await fetch('http://127.0.0.1:' + source + '/state', {
      redirect:'error', signal:AbortSignal.timeout(3000),
    })
    if (!r.ok) throw Error()
    const {zero, navigation, map, rev, time, m, camera} = await r.json()
    if (zero !== true || navigation !== 2 || typeof map !== 'string' ||
        !Number.isSafeInteger(rev) || !Number.isFinite(time) ||
        ![m.w,m.h].every(n => Number.isInteger(n) && n > 0 && n <= 512)) throw Error()
    const valid = p => Array.isArray(p) && p.length === 2 &&
      p.every((v,i) => Number.isInteger(v) && v >= 0 && v < (i ? m.h : m.w))
    const items = Object.values(m.items).map(({p,k,r}) => {
      if (!valid(p) || typeof k !== 'string') throw Error()
      return {p,k,r:Number.isInteger(r) ? r : null}
    })
    res.writeHead(200, {'Content-Type':'application/json'}).end(JSON.stringify({
      source,map,rev,time,w:m.w,h:m.h,items,camera:valid(camera) ? camera : null,
    }))
  } catch {
    res.writeHead(502).end()
  }
}).listen(port, '127.0.0.1', () => console.log('http://127.0.0.1:' + port))
