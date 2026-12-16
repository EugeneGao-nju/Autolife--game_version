export const flowers = ['玫瑰', '郁金香', '雏菊', '薰衣草', '风铃草', '金盏花']
// Single synthetic actor. A grant is issued by the host, never supplied in a command.
function authorize(s, op, k) {
  const g = s.grant
  check(
    g.actor === 'player' &&
      !g.revoked &&
      (!g.until || s.time < g.until) &&
      g.ops.includes(op) &&
      (g.scope.includes(s.map) ||
        (s.map.startsWith('house') && g.scope.includes('interiors'))) &&
      (!k || g.types.includes(k)),
    '当前授权无效',
  )
}
const defs = {}
function register(names, tier, cost, recipe = {}, flags = {}) {
  for (const name of names.split(' '))
    defs[name] = { version: 1, tier, cost, recipe, ...flags }
}
register('小树', 0, 3, {}, { tree: 2, burn: true })
register('大树', 0, 6, {}, { tree: 5, burn: true })
flowers.forEach((f, i) =>
  register(f, 1, 1, { [f]: 1 }, { grow: 24 + i * 6, burn: true }),
)
register('灌木', 1, 1, {}, { grow: 30, burn: true })
register('石路', 1, 1, { 石: 1 }, { pass: true })
register('桌 椅 书架 灯 地毯', 2, 2, { 木: 2 }, { burn: true })
defs.地毯.pass = true
register('储物箱', 2, 4, { 木: 3 })
register('围栏 篝火', 3, 1, { 木: 1 }, { burn: true })
register('工作台', 3, 5, { 木: 3 }, { burn: true })
register('井', 3, 5, { 石: 3 })
register('住宅', 4, 30, { 木: 4, 石: 2 }, { building: true })
register('酒馆 工坊', 4, 60, { 木: 6, 石: 3 }, { building: true })
register('公馆', 5, 100, { 木: 8, 石: 5 }, { building: true })
register('木桥', 0, 3, { 木: 2 }, { pass: true })
const settlementParts = ['仓库', '隔墙']
register('仓库', 4, 42, { 木: 8, 石: 3 }, { building: true })
register('隔墙', 2, 2, { 石: 1 })
export const catalog = structuredClone(defs)
register('集市摊位 门 庄园 遗迹 马厩 石堆 树桩 焦痕 木堆', 0, 0)
const dirs = [
  [0, 1],
  [1, 0],
  [0, -1],
  [-1, 0],
]
const near = ([x, y]) => dirs.map(([a, b]) => [x + a, y + b])
const vals = Object.values
function check(ok, why = '无效操作') {
  if (!ok) throw Error(why)
}
function scene(name, w, h, inside = false) {
  return {
    name,
    w,
    h,
    inside,
    walls: {},
    items: {},
    ports: {},
    spots: {},
    wet: {},
    closed: {},
  }
}
function put(s, m, k, p, r = 0) {
  const o = (m.items[p] = {
    id: ++s.seq,
    k,
    p,
    r,
    v: 1,
    hp: defs[k].tree,
    age: 0,
    fuel: 60,
  })
  if (k === '门') o.open = false
  if (k === '储物箱') o.stock = 0
  return o
}
function partition(s, m, y, holes) {
  for (let x = 0; x < m.w; x++)
    if (holes.includes(x)) put(s, m, '门', [x, y])
    else m.walls[[x, y]] = 1
}
function link(s, a, p, b, q) {
  s.maps[a].ports[p] = { to: b, at: q, name: s.maps[b].name }
  s.maps[b].ports[q] = { to: a, at: p, name: s.maps[a].name }
}
function build(s, m, o) {
  const id = (o.room = 'house' + o.id)
  const room = (s.maps[id] = scene(o.k + ' · ' + o.id, 18, 16, true))
  room.claims = []
  partition(s, room, 7, [8])
  if (o.k === '仓库') {
    put(s, room, '储物箱', [7, 14])
    for (const x of [5, 6, 7]) put(s, room, '隔墙', [x, 12])
  }
  room.spots.内室 = [8, 5]
  link(s, s.map, near(o.p)[o.r], id, [8, 15])
}
export function initial() {
  const hall = scene('暮钟庄园', 48, 40, true),
    yard = scene('庄园外围', 96, 96),
    town = scene('边境聚落', 128, 96),
    wood = scene('边境森林', 128, 128),
    ruin = scene('遗迹外围', 64, 64),
    vault = scene('遗迹内围', 48, 48, true)
  const s = {
    grant: {
      actor: 'player',
      ops: ['edit', 'undo', 'q', 'e'],
      types: Object.keys(defs).filter(k => k !== '木桥' && !settlementParts.includes(k)),
      scope: ['hall', 'yard', 'town', 'wood', 'ruin', 'vault', 'interiors'],
      until: null,
      limit: 9500,
      revoked: false,
    },
    maps: { hall, yard, town, wood, ruin, vault },
    seq: 0,
    map: 'town',
    p: [9, 9],
    rev: 0,
    time: 0,
    tier: 0,
    tool: '斧',
    bag: {
      木: 8,
      石: 16,
      水: 3,
      板: 0,
      纤维: 0,
      ...Object.fromEntries(flowers.map((f) => [f, 5])),
    },
  }
  hall.spots = {
    起居书房: [9, 9],
    走廊: [23, 14],
    门厅: [23, 37],
    大厅: [23, 22],
    餐厅: [37, 9],
    储藏工房: [37, 24],
    炉厅: [9, 24],
  }
  for (const x of [16, 31])
    for (let y = 0; y < 32; y++)
      if ([10, 25].includes(y)) put(s, hall, '门', [x, y])
      else hall.walls[[x, y]] = 1
  partition(s, hall, 17, [9, 23, 37])
  partition(s, hall, 32, [23])
  hall.closed['23,0'] = '扩建'
  for (const [x, y, k] of [
    [7, 7, '书架'],
    [8, 7, '书架'],
    [10, 9, '灯'],
    [9, 11, '地毯'],
    [11, 7, '储物箱'],
    [12, 8, '桌'],
    [12, 9, '椅'],
    [8, 23, '篝火'],
    [37, 23, '工作台'],
    [38, 23, '储物箱'],
    [23, 20, '灯'],
    [37, 8, '桌'],
    [37, 7, '椅'],
    [37, 10, '椅'],
  ])
    put(s, hall, k, [x, y])
  yard.spots = {
    庭院: [48, 45],
    花园: [40, 46],
    马厩: [56, 46],
    大门: [48, 93],
  }
  put(s, yard, '庄园', [48, 39])
  put(s, yard, '马厩', [56, 45])
  flowers.forEach((f, i) => (put(s, yard, f, [39 + i, 44]).age = 80))
  town.spots = {
    村口: [2, 48],
    中央广场: [64, 48],
    居民街: [64, 54],
    预留地: [73, 49],
  }
  for (const m of [yard, town]) {
    const x = m.w / 2
    for (let i = -6; i <= 6; i++) put(s, m, '石路', [x + i, 47])
    put(s, m, '井', [x - 2, 46])
    put(s, m, '石堆', [x + 3, 46])
    put(s, m, '灯', [x + 2, 49])
    put(s, m, '小树', [x - 1, 44])
    put(s, m, '大树', [x + 1, 44])
  }
  for (const [k, x, y] of [
    ['酒馆', 64, 43],
    ['工坊', 71, 43],
    ['住宅', 58, 52],
    ['住宅', 64, 52],
    ['住宅', 70, 52],
  ])
    build(s, town, put(s, town, k, [x, y]))
  town.closed = { '127,48': '远方', '64,0': '住宅扩建', '64,95': '住宅扩建' }
  wood.spots = { 林间路: [64, 63], 空地: [72, 72] }
  wood.closed['64,127'] = '深林'
  put(s, ruin, '遗迹', [32, 31])
  partition(s, vault, 24, [24])
  vault.closed['24,0'] = '地下'
  vault.spots = { 祭坛: [24, 10] }
  put(s, vault, '灯', [24, 9])
  link(s, 'hall', [23, 39], 'yard', [48, 40])
  link(s, 'yard', [48, 95], 'town', [0, 48])
  link(s, 'yard', [95, 48], 'wood', [0, 64])
  link(s, 'town', [127, 50], 'wood', [64, 0])
  link(s, 'wood', [127, 64], 'ruin', [0, 32])
  link(s, 'ruin', [32, 32], 'vault', [24, 47])
  s.map = 'hall'
  // Historical references are lookup-only. Even a demolished tavern keeps its original ID.
  const inn = town.items['64,43'].room
  s.legacy = Object.fromEntries(
    [
      ...Object.values(hall.spots)
        .slice(0, 6)
        .map((p) => ['hall', p]),
      ...Object.values(yard.spots).map((p) => ['yard', p]),
      ['town', town.spots.村口],
      ['town', town.spots.中央广场],
      [inn, [8, 15]],
      ['town', town.spots.居民街],
      ['wood', [0, 64]],
      ['wood', wood.spots.林间路],
      ['wood', wood.spots.空地],
      ['ruin', [32, 32]],
      ['vault', [24, 47]],
    ].map(([map, p], i) => ['S' + String(i + 1).padStart(3, '0'), { map, p }]),
  )
  return s
}
// Opt-in forest sample, never applied to loaded saves.
export function terrainSample() {
  const s = initial()
  s.map = 'wood'
  s.p = [66, 63]
  s.grant.types.push('木桥')
  const m = s.maps.wood
  const land = m.terrain = {}
  for (let y = 0; y < m.h; y++) {
    land[[68, y]] = '河流'
    land[[67, y]] = land[[69, y]] = '沙地'
  }
  for (let x = 58; x <= 65; x++)
    for (let y = 62; y <= 68; y++) {
      const distance = ((x - 61) / 3) ** 2 + ((y - 65) / 2) ** 2
      if (distance <= 1) land[[x,y]] = '湖泊'
      else if (distance <= 2) land[[x,y]] = '泥土'
    }
  for (const p of [[70,60],[71,60],[72,60],[71,61],[72,59],[73,59]])
    land[p] = '山岩'
  put(s, m, '木桥', [68,63])
  Object.assign(m.spots, { 西岸: [66,63], 东岸: [70,63], 湖畔: [65,65], 山脚: [71,62] })
  return s
}
export function settlementSample() {
  const s = terrainSample()
  s.map = 'town'
  s.p = [73, 49]
  s.tier = 4
  s.bag.木 = 20
  s.grant.types.push(...settlementParts)
  const town = s.maps.town
  town.village = {
    residents: [{ id: 'farmer', name: '安禾', p: [70,53], energy: 10, activity: '出门' }],
    animals: [{ id: 'ram', name: '绵羊', p: [76,53], hunger: 0, activity: '散步' }],
    plots: {
      '75,53': { kind: '麦田', growth: 0, mature: 5, harvests: 0 },
      '78,53': { kind: '牧草', growth: 3, mature: 3, harvests: 0 },
    },
    grain: 0, trades: 0,
  }
  const farmer = town.village.residents[0]
  farmer.home = town.items['70,52'].room
  farmer.job = '农夫'
  farmer.carry = 0
  s.maps[farmer.home].claims.push(farmer.id)
  put(s, town, '集市摊位', [73,52])
  town.spots.集市 = [73,51]
  s.bag.麦子 = 0
  town.spots.牧场 = [75,51]
  return s
}
// Shared walking lane. Players may pass through villagers, never build over them.
function lane(m, [x,y]) {
  return m.village && y === 53 && x >= 70 && x <= 78
}
function stepVillage(v) {
  for (const plot of vals(v.plots))
    plot.growth = Math.min(plot.mature, plot.growth + 1)
  const grass = v.plots['78,53']
  const person = v.residents[0], sheep = v.animals[0]
  if (!person.energy) {
    person.energy = 10
    person.activity = '休息'
  } else {
    person.activity = person.energy > 5 ? '出行' : '回家'
    person.p[0] += person.energy > 5 ? 1 : -1
    person.energy--
  }
  const field = v.plots[person.p]
  if (person.job === '农夫' && field?.kind === '麦田' &&
      field.growth === field.mature && !person.carry) {
    field.growth = 0
    field.harvests++
    person.carry = 1
    person.activity = '收麦'
  }
  if (person.carry && person.p[0] === 73) {
    v.grain += person.carry
    person.carry = 0
    person.activity = '交粮'
  }
  sheep.hunger = Math.min(10, sheep.hunger + 2)
  sheep.activity = sheep.hunger >= 4 ? '觅食' : '散步'
  sheep.p[0] += Math.sign((sheep.hunger >= 4 ? 78 : 76) - sheep.p[0])
  if (sheep.p[0] === 78 && sheep.hunger >= 4 && grass.growth === grass.mature) {
    grass.growth = 0
    grass.harvests++
    sheep.hunger = 0
    sheep.activity = '吃草'
  }
}
function barrier(m, p) {
  return ['河流', '湖泊', '山岩'].includes(m.terrain?.[p])
}
function inside(m, [x, y]) {
  return x >= 0 && y >= 0 && x < m.w && y < m.h
}
function free(m, p, doors = false) {
  const o = m.items[p]
  return (
    inside(m, p) &&
    !m.walls[p] &&
    !m.closed[p] &&
    (!barrier(m, p) || o?.k === '木桥') &&
    (!o || o.open || defs[o.k].pass || (doors && o.k === '门'))
  )
}
// Walk a verified shortest route. Construction checks may traverse operable doors.
function walk(m, start, targets, doors = false) {
  const parent = new Map(),
    left = new Set(targets.map(String)),
    seen = new Set([String(start)]),
    queue = [start]
  for (const p of queue) {
    left.delete(String(p))
    if (!left.size) {
      const path = []
      for (let q = p; q; q = parent.get(String(q))) path.unshift(q)
      return path
    }
    for (const q of near(p))
      if (!seen.has(String(q)) && free(m, q, doors)) {
        seen.add(String(q))
        parent.set(String(q), p)
        queue.push(q)
      }
  }
  throw Error('通行受阻 · 请先开门或移除障碍')
}
export const goals = [
  '到庄园外种树',
  '种植花卉或灌木',
  '布置家具',
  '架设设施',
  '建造建筑',
  '区域建设已开放',
]
function used(m) {
  return vals(m.items).reduce((n, o) => n + defs[o.k].cost, 0)
}
export function capacity(s) {
  return [
    used(s.maps[s.map]),
    Math.floor(600 * 1.2 ** s.tier),
    vals(s.maps).reduce((n, m) => n + used(m), 0),
    Math.floor(3000 * 1.25 ** s.tier),
  ]
}
function edit(s, m, a) {
  // A host-issued creative grant lifts material, tier and batch limits only.
  const creative = s.grant.creative === true
  check(
    typeof a.kind === 'string' && (a.kind === '移动' || a.from === undefined),
  )
  if (a.kind === '移动') point(a.from)
  check(
    Array.isArray(a.cells) &&
      a.cells.length >= 1 &&
      (creative || a.cells.length <= 16),
    creative ? '请选择地块' : '每笔限 1–16 格',
  )
  check(Number.isInteger(a.r) && a.r >= 0 && a.r < 4)
  const before = {
    tier: s.tier,
    map: s.map,
    items: structuredClone(m.items),
    bag: { ...s.bag },
  }
  let advance = false,
    undoable = true
  for (const [index, p] of a.cells.entries()) {
    point(p)
    try {
      const old = m.items[p],
        remove = a.kind === '拆除',
        move = a.kind === '移动'
      const k = remove ? old?.k : move ? m.items[a.from]?.k : a.kind
      check(
        Object.hasOwn(catalog, k) || (remove && ['树桩', '焦痕'].includes(k)),
        '请选择可编辑部件',
      )
      authorize(s, 'edit', k)
      const d = defs[k]
      if (!creative) check(s.tier >= d.tier, '需要 T' + d.tier + ' 授权')
      check(
        inside(m, p) &&
          !m.walls[p] &&
          !m.closed[p] &&
          !m.ports[p] &&
          String(p) !== String(s.p),
        '结构或落点受保护',
      )
      check(!lane(m, p), '保留农牧通道')
      if (k === '隔墙') check(m.inside, '隔墙仅限室内')
      if (k === '木桥') check(m.terrain?.[p] === '河流', '木桥仅可架在河流上')
      else check(!barrier(m, p), '水面与山岩不可施工')
      if (d.building || d.tree || d.grow || k === '石路')
        check(!m.inside, '需要室外地面')
      if (d.building) {
        check(s.map === 'town', '建筑仅限聚落')
        undoable = false
      }
      if (remove) {
        check(!old.fire && !old.stock && !old.drop, '请先灭火或清空物品')
        if (old.room) {
          const room = s.maps[old.room]
          check(
            !room.claims.length &&
              Object.keys(room.ports).length === 1 &&
              vals(room.items).every((i) => i.k === '门'),
            '室内仍有物品或权利未清',
          )
          delete s.maps[old.room]
          delete m.ports[near(p)[old.r]]
        }
        if (!creative)
          for (const [key, n] of Object.entries(d.recipe))
            s.bag[key] += Math.floor(n * 0.7)
        delete m.items[p]
      } else {
        check(!old, '已有物件')
        if (move) {
          point(a.from)
          check(
            a.cells.length === 1 && !d.building && !m.items[a.from].fire,
            '无法移动',
          )
          m.items[p] = { ...m.items[a.from], p, r: a.r }
          delete m.items[a.from]
        } else {
          if (!creative)
            for (const [key, n] of Object.entries(d.recipe)) {
              check(s.bag[key] >= n, key + ' 不足')
              s.bag[key] -= n
            }
          const o = put(s, m, k, p, a.r)
          if (d.building) {
            const door = near(p)[o.r]
            check(
              free(m, door) && !lane(m, door) && !m.items[door] && !m.ports[door],
              '门口被占用',
            )
            build(s, m, o)
          }
          advance ||= k !== '木桥' && d.tier === s.tier && (s.tier !== 1 || d.grow)
        }
      }
    } catch (e) {
      throw Error('第 ' + (index + 1) + ' 格 (' + p + ') · ' + e.message)
    }
  }
  const [u, max, w, total] = capacity(s)
  check(
    creative ||
      (u <= max && w <= total && w <= s.grant.limit) ||
      a.kind === '拆除' ||
      a.kind === '移动',
    '容量不足 · 请拆除或升级',
  )
  check(
    s.seq < 1000000 &&
      Object.keys(m.items).length <= 1800 &&
      Object.keys(s.maps).length <= 100,
    '达到安全上限',
  )
  walk(
    m,
    s.p,
    [
      ...Object.keys(m.ports).map((key) => key.split(',').map(Number)),
      ...vals(m.items)
        .filter((o) => o.k === '门')
        .map((o) => o.p),
    ],
    true,
  )
  if (advance && s.tier < 5) s.tier++
  s.undo = undoable && !vals(m.items).some((o) => o.fire) ? before : null
  return '建设已保存'
}
function point(p) {
  check(
    Array.isArray(p) && p.length === 2 && p.every(Number.isSafeInteger),
    '坐标无效',
  )
}
function flammable(m, o) {
  return (
    o &&
    defs[o.k].burn &&
    !o.fire &&
    !m.wet[o.p] &&
    !m.inside &&
    vals(m.items).filter((i) => i?.fire).length < 12
  )
}
function ignite(o, p, t) {
  o.fire = 2
  o.origin = p
  o.since = t
}
function interact(s, m, p, key) {
  point(p)
  authorize(s, key, m.items[p]?.k)
  const o = m.items[p],
    k = o?.k,
    d = defs[k],
    bag = s.bag,
    gate = m.ports[p]
  const distance = Math.abs(s.p[0] - p[0]) + Math.abs(s.p[1] - p[1])
  check(distance === 1 || (distance === 0 && gate), '请走到目标旁')
  if (key === 'q') {
    check(
      s.tool === '火把' && flammable(m, o),
      '需要火把、干燥可燃物与用火许可',
    )
    ignite(o, p, s.time)
    return '点燃'
  }
  if (gate) {
    const dest = s.maps[gate.to]
    check(
      dest && free(dest, gate.at) && dest.ports[gate.at]?.to === s.map,
      '入口受阻',
    )
    s.map = gate.to
    s.p = gate.at
    return (dest.inside ? '进入 ' : '前往 ') + dest.name
  }
  check(inside(m, p) && !m.walls[p] && !m.closed[p] && !barrier(m, p))
  check(!lane(m, p), '保留农牧通道')
  if (k === '门') {
    o.open = !o.open
    return o.open ? '开门' : '关门'
  }
  if (k === '集市摊位') {
    check(m.village.grain > 0, '农夫尚未交粮')
    check(bag.石 > 0, '交换需要石材')
    m.village.grain--
    m.village.trades++
    bag.石--
    bag.麦子++
    return '石材 ×1 换麦子 ×1'
  }
  if (k === '井') {
    bag.水 = 3
    return '补满水桶'
  }
  if (s.tool === '水桶') {
    check(bag.水 > 0, '水桶已空')
    check(o?.fire || d?.tree || d?.grow || !o, '无法浇水')
    bag.水--
    const burning = o?.fire
    if (burning && --o.fire) return '灭火 · 火势减弱'
    m.wet[p] = 30
    return burning ? '灭火 · 已熄灭' : '浇水'
  }
  if (!o && s.tool === '放木') {
    check(bag.木 > 0)
    bag.木--
    put(s, m, '木堆', p).drop = 1
    return '放木'
  }
  check(o && !o.fire, '燃烧中请持水桶，或选择其他目标')
  if (d.tree) {
    check(s.tool === '斧', '请装备斧')
    if (!--o.hp) {
      o.k = '树桩'
      o.drop = d.tree
    }
    return '砍伐'
  }
  if (o.drop) {
    bag.木 += o.drop
    o.drop = 0
    if (k === '木堆') delete m.items[p]
    return '拾取木材'
  }
  if (k === '石堆') {
    bag.石 += 8
    delete m.items[p]
    return '拾取石材'
  }
  if (d.grow && o.age >= d.grow) {
    o.age = 0
    k === '灌木' ? bag.纤维++ : (bag[k] += 2)
    return '采收'
  }
  if (k === '灯') {
    o.lit = !o.lit
    return o.lit ? '开灯' : '关灯'
  }
  if (k === '储物箱') {
    if (s.tool === '放木') {
      check(bag.木 > 0)
      o.stock++
      bag.木--
      return '存木'
    }
    check(o.stock > 0, '空箱 · 装备放木存入')
    o.stock--
    bag.木++
    return '取木'
  }
  if (k === '工作台') {
    check(bag.木 >= 2, '需要木材 ×2')
    bag.木 -= 2
    bag.板++
    return '制作木板'
  }
  throw Error('暂无操作')
}
export function tick(s) {
  s.time += 3
  if (s.maps.town.village) stepVillage(s.maps.town.village)
  const caps = capacity(s)
  let remaining =
    s.grant.creative === true
      ? Infinity
      : Math.min(caps[3], s.grant.limit) - caps[2]
  for (const m of vals(s.maps)) {
    let space = s.grant.creative === true ? Infinity : caps[1] - used(m)
    for (const p in m.wet) if ((m.wet[p] -= 3) <= 0) delete m.wet[p]
    for (const o of vals(m.items)) {
      const d = defs[o.k]
      if (!o.fire) {
        if (d.grow && o.age < d.grow) o.age += m.wet[o.p] ? 6 : 3
        if (
          o.k === '小树' &&
          o.hp === 2 &&
          (o.age += m.wet[o.p] ? 6 : 3) >= 180 &&
          space >= 3 &&
          remaining >= 3
        ) {
          space -= 3
          remaining -= 3
          o.k = '大树'
          o.hp = 5
          s.undo = null
        }
        continue
      }
      if (o.since === s.time) continue
      if ((o.fuel -= 3) <= 0) {
        o.k = '焦痕'
        o.fire = 0
        continue
      }
      if ((s.time - o.since) % 12 === 0)
        for (const p of near(o.p)) {
          const target = m.items[p]
          if (
            Math.abs(p[0] - o.origin[0]) + Math.abs(p[1] - o.origin[1]) <= 3 &&
            flammable(m, target)
          )
            ignite(target, o.origin, s.time)
        }
    }
  }
}
export function apply(current, a) {
  check(
    a && typeof a === 'object' && a.rev === current.rev,
    '世界已更新，请重试',
  )
  const fields = {
    edit: ['kind', 'cells', 'r', 'from'],
    tool: ['tool'],
    go: ['p'],
    e: ['p'],
    q: ['p'],
    undo: [],
  }
  check(
    typeof a.op === 'string' &&
      Object.hasOwn(fields, a.op) &&
      Object.keys(a).every((k) => ['rev', 'op', ...fields[a.op]].includes(k)),
  )
  const s = structuredClone(current),
    m = s.maps[s.map]
  let message = '已保存',
    blockedDoor
  if (a.op === 'tool') {
    check(['斧', '火把', '水桶', '放木'].includes(a.tool))
    s.tool = a.tool
  } else if (a.op === 'go') {
    point(a.p)
    check(free(m, a.p), '无法到达')
    const path = walk(m, s.p, [a.p], true)
    const blocked = path.findIndex((q) => !free(m, q))
    if (blocked > 0) {
      s.p = path[blocked - 1]
      blockedDoor = path[blocked]
      message = '路线受阻 · 门 (' + blockedDoor + ') 已关闭'
    } else s.p = a.p
  } else if (a.op === 'edit') message = edit(s, m, a)
  else if (a.op === 'undo') {
    authorize(s, 'undo')
    const u = s.undo
    check(u && u.map === s.map, '已发生依赖事件，不能撤销')
    const liveItems = new Map(vals(m.items).map((i) => [i.id, i]))
    for (const item of vals(u.items)) {
      const live = liveItems.get(item.id)
      if (live) item.age = live.age
    }
    m.items = u.items
    s.bag = u.bag
    s.tier = u.tier
    s.undo = null
    check(
      free(m, s.p) &&
        (s.grant.creative === true || capacity(s)[2] <= s.grant.limit),
      '请检查原占地和授权额度',
    )
    walk(
      m,
      s.p,
      Object.keys(m.ports).map((key) => key.split(',').map(Number)),
      true,
    )
    message = '已补偿上一笔'
  } else {
    message = interact(s, m, a.p, a.op)
    s.undo = null
  }
  s.rev++
  return { s, message, blockedDoor }
}
export function view(s) {
  const { map, p, rev, time, tier, tool, bag } = s,
    m = s.maps[map],
    actions = []
  for (const target of [p, ...near(p)])
    for (const op of ['e', 'q']) {
      try {
        const copy = { ...s, bag: { ...bag } }
        const label = interact(
          copy,
          {
            ...m,
            village: m.village && { ...m.village },
            wet: { ...m.wet },
            items: { ...m.items, [target]: structuredClone(m.items[target]) },
          },
          target,
          op,
        )
        actions.push({ target, op, label })
      } catch {}
    }
  return {
    map,
    p,
    rev,
    time,
    tier,
    tool,
    bag,
    m,
    actions,
    capacity: capacity(s),
    goal: goals[tier],
  }
}
