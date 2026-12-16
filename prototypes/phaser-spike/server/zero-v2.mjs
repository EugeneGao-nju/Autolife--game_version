// Agent 0 bridge for the current V2 engine. Pure helpers over a world state:
// host-issued creative grant, incremental observation, region queries and
// world-level diffs. Every world change still goes through the engine.
import { readFileSync } from 'node:fs'
import {
  apply,
  catalog,
  initial,
  settlementSample,
  terrainSample,
  tick,
} from './world-v2.mjs'

// One canonical description of the plan interface, shared with the Python side.
const PLAN_FORMAT = JSON.parse(
  readFileSync(new URL('./zero_plan_format.json', import.meta.url), 'utf8'),
).plan_format

export const ENGINE_FIELDS = { edit: ['kind', 'cells', 'r', 'from'], undo: [] }
export const HOST_FIELDS = { tick: ['n'], look: ['map', 'rect'] }
export const MAX_TICKS = 100
export const MAX_REGION_SIDE = 96
export const DEFAULT_RADIUS = 12
export const MAX_LIST = 200
const STOCK = 999
const MATERIALS = ['木', '石', '水', '板', '纤维']

export const PROTOCOL = {
  prompt:
    '你是 0。你没有身体、角色或玩家化身，只能通过宿主提交的世界编辑指令影响这个世界。\n' +
    '本轮只输出一个 JSON 对象，不要输出解释、理由或任何私人内容。\n' +
    '可用决策只有两种：\n' +
    '1. {"op":"edit","kind":<部件>,"cells":[[x,y],...],"r":0-3} 建造；kind 必须是 parts 中的名称。\n' +
    '2. {"op":"edit","kind":"拆除","cells":[[x,y],...],"r":0-3} 移除格内物件。\n' +
    '3. {"op":"edit","kind":"移动","cells":[[x,y]],"r":0-3,"from":[x,y]} 把一个物件移到空位。\n' +
    '4. {"op":"wait"} 不操作。\n' +
    '可附加 "experience"（字符串，记录你这一轮的经历）。\n' +
    PLAN_FORMAT + '\n' +
    '除此之外没有其他可用动作：你不能移动角色、不能切换工具、不能执行需要站在旁边的动作，' +
    '也不能撤销或推进时间。\n' +
    '所有指令都由游戏引擎校验；被拒绝时返回真实错误，不会伪造成功。\n' +
    '宿主授予创造权限：建造不消耗材料，不受等级与容量限制，单笔格数不限。\n' +
    '仍然生效的结构规则：不能建在墙、入口、封闭格、角色脚下和农牧通道上；' +
    '建筑只能建在「边境聚落」；树木、花卉、灌木、石路和建筑只能建在室外；' +
    '隔墙只能建在室内；木桥只能架在河流上；水面与山岩不可施工；' +
    '每张地图最多 1800 个物件，场景最多 100 个；' +
    '任何编辑之后当前地图的所有入口和门必须仍然可达。\n' +
    '引擎没有地形编辑操作，也没有投放或创造生命的操作；生命只存在于已带聚落的存档中。\n' +
    '坐标从 0 开始，r 为朝向 0–3。objects 是当前地图的全部物件，' +
    'region 是角色周围的局部详情，reserved 是不可施工的格子。\n' +
    '没有指定任务，也没有必须建设、必须创造生命或必须发展的要求。\n',
}

function itemTuple(o) {
  return [
    o.k,
    o.r ?? 0,
    o.age ?? 0,
    o.hp ?? 0,
    o.fire ?? 0,
    o.open ? 1 : 0,
    o.stock ?? 0,
    o.drop ?? 0,
    o.lit ? 1 : 0,
  ]
}

function compactItem(o) {
  const out = { id: o.id, k: o.k, p: o.p, r: o.r ?? 0 }
  if (o.age) out.age = o.age
  if (o.hp !== undefined && o.hp !== null) out.hp = o.hp
  if (o.fire) out.fire = o.fire
  if (o.open !== undefined) out.open = o.open
  if (o.stock !== undefined) out.stock = o.stock
  if (o.drop) out.drop = o.drop
  if (o.lit !== undefined) out.lit = o.lit
  if (o.room) out.room = o.room
  return out
}

function lifeOf(m) {
  const v = m?.village
  if (!v) return null
  return {
    residents: v.residents.map((r) => ({
      id: r.id,
      name: r.name,
      p: r.p,
      energy: r.energy,
      activity: r.activity,
      job: r.job ?? null,
      home: r.home ?? null,
      carry: r.carry ?? 0,
    })),
    animals: v.animals.map((a) => ({
      id: a.id,
      name: a.name,
      p: a.p,
      hunger: a.hunger,
      activity: a.activity,
    })),
    plots: Object.entries(v.plots).map(([key, plot]) => ({
      p: key.split(',').map(Number),
      kind: plot.kind,
      growth: plot.growth,
      mature: plot.mature,
      harvests: plot.harvests,
    })),
    grain: v.grain,
    trades: v.trades,
  }
}

export function creativeGrant(s) {
  const recipeKeys = new Set(MATERIALS)
  for (const def of Object.values(catalog))
    for (const key of Object.keys(def.recipe || {})) recipeKeys.add(key)
  s.grant = {
    ...s.grant,
    actor: 'player',
    ops: ['edit', 'undo', 'q', 'e'],
    types: Object.keys(catalog),
    scope: [...new Set([...Object.keys(s.maps), 'interiors'])],
    until: null,
    revoked: false,
    creative: true,
  }
  s.tier = 5
  for (const key of recipeKeys)
    if (typeof s.bag[key] === 'number') s.bag[key] = Math.max(s.bag[key], STOCK)
  return s
}

export function isCreative(s) {
  return s?.grant?.creative === true
}

export function grantComplete(s) {
  const g = s?.grant
  if (!g || g.creative !== true || g.actor !== 'player' || g.revoked || g.until)
    return false
  if (s.tier !== 5) return false
  if (!['edit', 'undo', 'q', 'e'].every((op) => (g.ops || []).includes(op)))
    return false
  if (!Object.keys(catalog).every((name) => (g.types || []).includes(name)))
    return false
  if (!(g.scope || []).includes('interiors')) return false
  // Mirror the engine: buildings create interiors that the 'interiors' scope
  // entry already authorises, so they must not appear in the literal list.
  return Object.keys(s.maps).every(
    (id) => g.scope.includes(id) || (id.startsWith('house') && g.scope.includes('interiors')),
  )
}

export function experiment(sample) {
  const s =
    sample === 'settlement'
      ? settlementSample()
      : sample === 'terrain'
        ? terrainSample()
        : initial()
  if (sample !== 'terrain') s.map = 'town'
  return creativeGrant(s)
}

export function summary(s) {
  const maps = {}
  for (const [id, m] of Object.entries(s.maps)) {
    const items = {}
    for (const [key, o] of Object.entries(m.items)) items[key] = itemTuple(o)
    maps[id] = { items, life: lifeOf(m) }
  }
  return {
    rev: s.rev,
    time: s.time,
    map: s.map,
    p: [...s.p],
    tier: s.tier,
    tool: s.tool,
    maps,
  }
}

function capped(list) {
  return list.length > MAX_LIST
    ? { total: list.length, shown: list.slice(0, MAX_LIST) }
    : { total: list.length, shown: list }
}

export function diffSummary(before, after) {
  const added = [],
    removed = [],
    changed = [],
    life = []
  const mapsAdded = Object.keys(after.maps).filter((id) => !before.maps[id])
  const mapsRemoved = Object.keys(before.maps).filter((id) => !after.maps[id])
  for (const id of Object.keys(after.maps)) {
    const oldMap = before.maps[id]
    const newMap = after.maps[id]
    if (!oldMap) continue
    for (const key of Object.keys(newMap.items)) {
      const next = newMap.items[key]
      const prev = oldMap.items[key]
      const p = key.split(',').map(Number)
      if (!prev) added.push({ map: id, p, k: next[0], r: next[1] })
      else if (String(prev) !== String(next))
        changed.push({ map: id, p, before: prev, after: next })
    }
    for (const key of Object.keys(oldMap.items))
      if (!newMap.items[key])
        removed.push({
          map: id,
          p: key.split(',').map(Number),
          k: oldMap.items[key][0],
          r: oldMap.items[key][1],
        })
    if (JSON.stringify(oldMap.life) !== JSON.stringify(newMap.life))
      life.push({ map: id, before: oldMap.life, after: newMap.life })
  }
  return {
    rev: [before.rev, after.rev],
    time: [before.time, after.time],
    map: [before.map, after.map],
    position: [before.p, after.p],
    maps_added: mapsAdded,
    maps_removed: mapsRemoved,
    added: capped(added),
    removed: capped(removed),
    changed: capped(changed),
    life,
  }
}

export function changedWorld(diff) {
  if (!diff) return false
  return Boolean(
    diff.added.total ||
      diff.removed.total ||
      diff.changed.total ||
      diff.life.length ||
      diff.maps_added.length ||
      diff.maps_removed.length,
  )
}

function clampRect(m, rect) {
  const [x0, y0, x1, y1] = rect
  const lo = [Math.max(0, Math.min(x0, x1)), Math.max(0, Math.min(y0, y1))]
  const hi = [
    Math.min(m.w - 1, Math.max(x0, x1)),
    Math.min(m.h - 1, Math.max(y0, y1)),
  ]
  if (hi[0] - lo[0] + 1 > MAX_REGION_SIDE || hi[1] - lo[1] + 1 > MAX_REGION_SIDE)
    throw Error('区域边长不能超过 ' + MAX_REGION_SIDE)
  return [lo[0], lo[1], hi[0], hi[1]]
}

export function regionOf(s, mapId, rect) {
  const m = s.maps[mapId]
  if (!m) throw Error('地图不存在：' + mapId)
  const [x0, y0, x1, y1] = clampRect(m, rect)
  const items = [],
    walls = [],
    wet = [],
    terrain = [],
    closed = [],
    ports = []
  let outside = 0
  for (const [key] of Object.entries(m.items)) {
    const [x, y] = key.split(',').map(Number)
    if (x < x0 || x > x1 || y < y0 || y > y1) outside++
  }
  for (let y = y0; y <= y1; y++)
    for (let x = x0; x <= x1; x++) {
      const key = x + ',' + y
      const o = m.items[key]
      if (o) items.push(compactItem(o))
      if (m.walls[key]) walls.push([x, y])
      if (m.wet[key]) wet.push([x, y])
      if (m.terrain?.[key]) terrain.push([x, y, m.terrain[key]])
      if (m.closed[key]) closed.push([x, y, m.closed[key]])
      if (m.ports[key])
        ports.push({ at: [x, y], to: m.ports[key].to, name: m.ports[key].name })
    }
  const village = lifeOf(m)
  const life = village
    ? {
        residents: village.residents.filter(
          (r) => r.p[0] >= x0 && r.p[0] <= x1 && r.p[1] >= y0 && r.p[1] <= y1,
        ),
        animals: village.animals.filter(
          (a) => a.p[0] >= x0 && a.p[0] <= x1 && a.p[1] >= y0 && a.p[1] <= y1,
        ),
      }
    : null
  return {
    map: mapId,
    rect: [x0, y0, x1, y1],
    items: items.length > MAX_LIST ? items.slice(0, MAX_LIST) : items,
    items_in_region: items.length,
    items_truncated: items.length > MAX_LIST,
    walls,
    ports,
    closed,
    terrain,
    wet,
    life,
    items_outside_region: outside,
  }
}

export function rectAround(p, radius = DEFAULT_RADIUS) {
  return [p[0] - radius, p[1] - radius, p[0] + radius, p[1] + radius]
}

function kindsOf(m) {
  const counts = {}
  for (const o of Object.values(m.items)) counts[o.k] = (counts[o.k] || 0) + 1
  return counts
}

function buildableParts(s) {
  const out = {}
  for (const [name, def] of Object.entries(catalog)) {
    if (!s.grant.types.includes(name)) continue
    const entry = { tier: def.tier, cost: def.cost }
    if (def.recipe && Object.keys(def.recipe).length) entry.recipe = def.recipe
    if (def.tree) entry.tree = def.tree
    if (def.grow) entry.grow = def.grow
    if (def.burn) entry.burn = true
    if (def.pass) entry.pass = true
    if (def.building) entry.building = true
    out[name] = entry
  }
  return out
}

export function baselineDelta(baseline, now) {
  const diff = diffSummary(baseline, now)
  return {
    added: diff.added.total,
    removed: diff.removed.total,
    changed: diff.changed.total,
    maps_added: diff.maps_added,
    maps_removed: diff.maps_removed,
    added_objects: diff.added.shown,
    removed_objects: diff.removed.shown,
  }
}

export function brief(s, options = {}) {
  const { radius = DEFAULT_RADIUS, baseline = null, previous = null } = options
  const m = s.maps[s.map]
  const now = summary(s)
  const objects = Object.entries(m.items)
    .sort(([a], [b]) => (a < b ? -1 : a > b ? 1 : 0))
    .map(([key, o]) => [o.k, key.split(',').map(Number), o.r ?? 0])
  const reserved = [
    ...Object.keys(m.walls),
    ...Object.keys(m.ports),
    ...Object.keys(m.closed),
  ].sort()
  return {
    protocol: PROTOCOL,
    rev: s.rev,
    time: s.time,
    tier: s.tier,
    tool: s.tool,
    bag: s.bag,
    creative: true,
    map: {
      id: s.map,
      name: m.name,
      w: m.w,
      h: m.h,
      inside: m.inside,
      spots: m.spots,
      kinds: kindsOf(m),
      items: Object.keys(m.items).length,
    },
    size: [m.w, m.h],
    anchor: { map: s.map, p: s.p },
    objects: objects.slice(0, MAX_LIST),
    objects_total: objects.length,
    reserved: reserved.slice(0, MAX_LIST),
    reserved_total: reserved.length,
    parts: buildableParts(s),
    maps: Object.entries(s.maps).map(([id, mm]) => ({
      id,
      name: mm.name,
      w: mm.w,
      h: mm.h,
      inside: mm.inside,
      items: Object.keys(mm.items).length,
      ports: Object.entries(mm.ports).map(([key, port]) => ({
        at: key.split(',').map(Number),
        to: port.to,
        name: port.name,
      })),
      spots: mm.spots,
      life: Boolean(mm.village),
    })),
    region: regionOf(s, s.map, rectAround(s.p, radius)),
    life: lifeOf(s.maps.town),
    delta: previous ? diffSummary(previous, now) : null,
    since_baseline: baseline ? baselineDelta(baseline, now) : null,
    log_seq: 0,
  }
}

function isPoint(p) {
  return (
    Array.isArray(p) &&
    p.length === 2 &&
    p.every((axis) => Number.isSafeInteger(axis))
  )
}

export function normalizeAction(action) {
  if (!action || typeof action !== 'object' || Array.isArray(action))
    throw Error('动作必须是对象')
  const op = action.op
  if (typeof op !== 'string') throw Error('动作缺少 op')
  if (op === 'wait') return { op: 'wait' }
  if (op === 'look') {
    const out = { op: 'look' }
    if (action.map !== undefined) {
      if (typeof action.map !== 'string') throw Error('look 的 map 无效')
      out.map = action.map
    }
    if (action.rect !== undefined) {
      if (
        !Array.isArray(action.rect) ||
        action.rect.length !== 4 ||
        !action.rect.every(Number.isSafeInteger)
      )
        throw Error('look 的 rect 必须是四个整数')
      out.rect = action.rect
    }
    return out
  }
  if (op === 'tick') {
    const n = action.n
    if (!Number.isSafeInteger(n) || n < 1 || n > MAX_TICKS)
      throw Error('tick 的 n 必须是 1 到 ' + MAX_TICKS + ' 的整数')
    return { op: 'tick', n }
  }
  if (!Object.hasOwn(ENGINE_FIELDS, op)) throw Error('未知动作：' + op)
  const allowed = ENGINE_FIELDS[op]
  for (const key of Object.keys(action))
    if (key !== 'op' && !allowed.includes(key))
      throw Error('动作 ' + op + ' 不接受字段 ' + key)
  const out = { op }
  for (const key of allowed) if (action[key] !== undefined) out[key] = action[key]
  if (op === 'edit') {
    if (typeof out.kind !== 'string' || !out.kind) throw Error('edit 缺少 kind')
    if (!Array.isArray(out.cells) || !out.cells.length)
      throw Error('edit 的 cells 必须非空')
    if (!out.cells.every(isPoint)) throw Error('edit 的坐标无效')
    if (!Number.isSafeInteger(out.r) || out.r < 0 || out.r > 3)
      throw Error('edit 的 r 必须是 0 到 3 的整数')
    if ((out.kind === '移动') !== (out.from !== undefined))
      throw Error('移动必须且只能附带 from')
    if (out.from !== undefined && !isPoint(out.from))
      throw Error('edit 的 from 坐标无效')
  }
  return out
}

export function runAction(s, action) {
  if (action.op === 'look') {
    const mapId = action.map ?? s.map
    const m = s.maps[mapId]
    if (!m) throw Error('地图不存在：' + mapId)
    const center =
      mapId === s.map ? s.p : [Math.floor(m.w / 2), Math.floor(m.h / 2)]
    const rect = action.rect ?? rectAround(center)
    return { s, look: regionOf(s, mapId, rect) }
  }
  if (action.op === 'tick') {
    const next = structuredClone(s)
    for (let i = 0; i < action.n; i++) tick(next)
    return { s: next, message: '时间推进 ' + action.n * 3 + ' 秒', ticked: true }
  }
  const command = { rev: s.rev, op: action.op }
  for (const key of ENGINE_FIELDS[action.op])
    if (action[key] !== undefined) command[key] = action[key]
  const result = apply(s, command)
  return { s: result.s, message: result.message, blockedDoor: result.blockedDoor }
}

