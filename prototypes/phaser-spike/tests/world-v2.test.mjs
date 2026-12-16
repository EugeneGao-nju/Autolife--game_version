import test from 'node:test'
import assert from 'node:assert/strict'
import { initial, terrainSample, apply, tick, view, capacity } from '../server/world-v2.mjs'
function run(s, op, data = {}) {
  return apply(s, { op, rev: s.rev, ...data }).s
}
function forest() {
  return { ...initial(), map: 'wood', p: [64, 64] }
}
function edit(s, kind, ...cells) {
  return run(s, 'edit', { kind, cells, r: 0 })
}
const p = [65, 64],
  tool = (s, tool) => run(s, 'tool', { tool }),
  use = (s, op = 'e') => run(s, op, { p })
test('all initial portals are reachable and symmetric, even behind closed doors', () => {
  const s = initial()
  for (const [map, m] of Object.entries(s.maps)) {
    const keys = Object.keys(m.ports)
    let t = { ...s, map, p: keys[0].split(',').map(Number) }
    for (const key of keys) {
      const q = key.split(',').map(Number)
      for (let i = 0; i < 10; i++) {
        t = run(t, 'go', { p: q })
        if (String(t.p) === key) break
        const a = view(t).actions.find((a) => a.label === '开门')
        t = run(t, 'e', { p: a.target })
      }
      assert.deepEqual(t.p, q)
      const other = run(t, 'e', { p: q })
      t = run(other, 'e', { p: other.p })
      assert.equal(t.map, map)
      assert.deepEqual(t.p, q)
    }
    for (const key in m.closed)
      assert.throws(() => run(t, 'go', { p: key.split(',').map(Number) }))
  }
})
test('floor, fixed walls, closed doors, no indoor ignition', () => {
  const s = initial()
  assert.throws(() => run(s, 'go', { p: [16, 10] }))
  assert.throws(() => edit({ ...s, tier: 3 }, '灯', [16, 9]))
  assert.throws(() => run(tool(s, '火把'), 'q', { p: [10, 9] }))
  assert.equal(
    view(tool(s, '火把')).actions.some((a) => a.op === 'q'),
    false,
  )
})
test('grass, trunk collision, atomic brush, unknown fields, permissions, capacity and compensation', () => {
  let s = forest()
  assert.equal(s.maps.wood.w, 128)
  assert.equal(s.maps.wood.h, 128)
  assert.deepEqual(s.maps.wood.items, {})
  for (const k of ['住宅', '玫瑰', 'nope']) assert.throws(() => edit(s, k, p))
  assert.throws(() => run(s, 'go', { p, unknown: 1 }))
  assert.throws(() => edit(s, '小树', p, [128, 1]))
  assert.equal(s.seq, initial().seq)
  const prior = capacity(s)
  s = edit(s, '小树', p, [66, 64])
  assert.equal(s.tier, 1)
  assert.equal(capacity(s)[1], 720)
  assert.equal(capacity(s)[3], 3750)
  assert.throws(() => run(s, 'go', { p }))
  assert.deepEqual(capacity(run(s, 'undo')), prior)
  s = edit(s, '拆除', p, [66, 64])
  assert.equal(capacity(s)[0], 0)
  for (let i = 0; i < 120; i++)
    s.maps.wood.items[[i, 0]] = { k: '大树', p: [i, 0] }
  assert.throws(() => edit(s, '大树', p), /容量/)
})
test('axe, persistent stump, replay, storage and wood costs', () => {
  let s = edit(forest(), '小树', p)
  s = use(s)
  assert.throws(() => run(s, 'undo'))
  s = use(JSON.parse(JSON.stringify(s)))
  const rev = s.rev
  s = use(s)
  assert.equal(s.bag.木, 10)
  assert.throws(() => use(s))
  assert.throws(() => apply(s, { op: 'e', p, rev }))
  s = edit(s, '拆除', p)
  s = edit({ ...s, tier: 2 }, '储物箱', p)
  s = use(tool(s, '放木'))
  assert.equal(s.bag.木, 6)
  s = use(tool(s, '斧'))
  assert.equal(s.bag.木, 7)
})
test('active Q only, range, no water, suppression, no undo after fire', () => {
  let s = edit(forest(), '小树', p)
  assert.throws(() => use(s, 'q'))
  s = tool(s, '火把')
  tick(s)
  assert.ok(view(s).actions.some((a) => a.op === 'q'))
  assert.ok(!s.maps.wood.items[p].fire)
  assert.throws(() => run(s, 'q', { p: [70, 64] }))
  s = use(s, 'q')
  assert.throws(() => run(s, 'undo'))
  assert.throws(() => use(tool(s, '斧')))
  s = tool(s, '水桶')
  s.bag.水 = 0
  assert.throws(() => use(s))
  s.bag.水 = 2
  s = use(s)
  assert.equal(s.maps.wood.items[p].fire, 1)
  s = use(s)
  assert.equal(s.bag.水, 0)
  assert.equal(s.maps.wood.items[p].fire, 0)
  assert.throws(() => use(tool(s, '火把'), 'q'))
})
test('bounded orthogonal spread, wet and stone barriers, burn terminal', () => {
  let s = forest()
  for (let y = 61; y < 68; y++)
    s = edit(s, '小树', ...Array.from({ length: 6 }, (_, i) => [65 + i, y]))
  s.maps.wood.wet['66,64'] = 30
  s.maps.wood.items['65,63'].k = '石路'
  s = use(tool(s, '火把'), 'q')
  for (let i = 0; i < 4; i++) tick(s)
  const items = s.maps.wood.items
  assert.deepEqual(
    Object.keys(items).filter((k) => items[k].fire),
    ['65,64', '65,65'],
  )
  let peak = 0
  for (let i = 0; i < 60; i++) {
    tick(s)
    const fires = Object.values(items).filter((o) => o.fire)
    peak = Math.max(peak, fires.length)
    for (const {
      p: [x, y],
    } of fires)
      assert.ok(Math.abs(x - 65) + Math.abs(y - 64) <= 3)
  }
  assert.equal(peak, 12)
  assert.equal(items[p].k, '焦痕')
  assert.throws(() => use(tool(s, '斧')))
})
test('six seeds and watering, progression through T5, construction rollback and claims', () => {
  let s = edit(forest(), '小树', [66, 64])
  for (const k of Object.keys(s.bag).slice(5)) {
    s = edit(s, k, p)
    s.bag.水 = 3
    s = use(tool(s, '水桶'))
    tick(s)
    assert.equal(s.maps.wood.items[p].age, 6)
    for (let i = 0; i < 18; i++) tick(s)
    s = use(tool(s, '斧'))
    assert.equal(s.bag[k], 6)
    s = edit(s, '拆除', p)
  }
  s = edit(s, '灯', p)
  s = edit(s, '围栏', [67, 64])
  assert.equal(s.tier, 4)
  s.map = 'town'
  s.p = [65, 66]
  s.bag.木 = 8
  assert.throws(() => edit(s, '住宅', [65, 95]))
  assert.equal(s.bag.木, 8)
  assert.equal(Object.keys(s.maps).length, 11)
  s = edit(s, '住宅', p)
  assert.equal(s.tier, 5)
  const id = s.maps.town.items[p].room
  s.maps[id].claims.push('resident')
  assert.throws(() => edit(s, '拆除', p))
  assert.deepEqual(s.maps[id].claims, ['resident'])
  s.maps[id].claims = []
  s = edit(s, '拆除', p)
  assert.ok(!s.maps[id])
  assert.ok(!s.maps.town.ports['65,65'])
})
test('revocation, operation, scope, module, expiry and independent grant limits', () => {
  for (const patch of [
    { actor: 'other' },
    { revoked: true },
    { scope: ['yard'] },
    { ops: ['e'] },
    { types: ['灯'] },
    { until: 1 },
    { limit: 310 },
  ]) {
    const s = forest()
    Object.assign(s.grant, patch)
    tick(s)
    assert.throws(() => edit(s, '小树', p))
  }
  const s = tool(edit(forest(), '大树', p), '火把')
  s.grant.ops = ['edit']
  assert.throws(() => use(s, 'q'))
  assert.equal(view(s).actions.length, 0)
  assert.throws(() => edit(s, ['小树'], p))
})
test('last wood race, insufficient material, moving and demolition accounting', () => {
  const s = { ...forest(), tier: 3 }
  s.bag.木 = 2
  const first = edit(s, '桌', p)
  assert.equal(first.bag.木, 0)
  assert.throws(() =>
    apply(first, {
      op: 'edit',
      kind: '椅',
      cells: [[63, 64]],
      rev: s.rev,
      r: 0,
    }),
  )
  assert.throws(() => edit(first, '椅', [63, 64]))
  const moved = run(first, 'edit', {
    kind: '移动',
    from: p,
    cells: [[63, 64]],
    r: 1,
  })
  assert.deepEqual(capacity(first), capacity(moved))
  assert.equal(edit(moved, '拆除', [63, 64]).bag.木, 1)
})
test('workbench, lamp, campfire, well and building contents', () => {
  let s = { ...forest(), tier: 4 }
  s = edit(s, '工作台', p)
  s = use(s)
  assert.equal(s.bag.板, 1)
  s = edit(s, '拆除', p)
  s = edit(s, '灯', p)
  s = use(s)
  assert.equal(s.maps.wood.items[p].lit, true)
  s = edit(s, '拆除', p)
  s = edit(s, '篝火', p)
  s = use(tool(s, '火把'), 'q')
  assert.equal(s.maps.wood.items[p].fire, 2)
  s = edit(s, '井', [63, 64])
  s.bag.水 = 0
  s = run(s, 'e', { p: [63, 64] })
  assert.equal(s.bag.水, 3)
  s.map = 'town'
  s.p = [64, 44]
  s.bag.木 = 6
  s = run(s, 'e', { p: s.p })
  s = edit(s, '储物箱', [6, 14])
  s = run(s, 'e', { p: s.p })
  assert.throws(() => edit(s, '拆除', [64, 43]), /室内/)
})
test('legacy references resolve to distinct new scene IDs and persist after inn demolition', () => {
  const s = initial()
  for (let i = 1; i <= 19; i++) {
    const { map, p } = s.legacy['S' + String(i).padStart(3, '0')]
    assert.ok(s.maps[map] && !map.startsWith('S'))
    assert.ok(p.every(Number.isSafeInteger))
  }
  s.tier = 4
  s.map = 'town'
  s.p = [64, 44]
  const t = edit(s, '拆除', [64, 43])
  assert.ok(!t.maps[t.legacy.S013.map])
  assert.deepEqual(t.legacy, s.legacy)
})

test('terrain sample separates barriers, walkable shores and ordinary V2 grants', () => {
  const s = terrainSample()
  assert.equal(forest().maps.wood.terrain, undefined)
  assert.throws(() => edit(forest(), '木桥', [68, 64]), /授权/)
  for (const p of [[68, 64], [61, 65], [71, 60]]) {
    assert.throws(() => run(s, 'go', { p }), /无法到达/)
    assert.throws(() => edit(s, '小树', p), /不可施工/)
  }
  for (const p of [[67, 63], [65, 65], [68, 63], [71, 62]])
    assert.deepEqual(run(s, 'go', { p }).p, p)
  const bank = run(s, 'go', { p: [67, 64] })
  assert.throws(() => run(tool(bank, '放木'), 'e', { p: [68, 64] }))
})

test('bridge costs, protected routes and atomic failures', () => {
  const s = terrainSample()
  const before = structuredClone(s)
  assert.throws(() => edit(s, '拆除', [68, 63]), /通行受阻/)
  assert.throws(() => edit(s, '木桥', [68, 64], [61, 65]), /仅可/)
  assert.throws(() => edit(s, '木桥', [67, 64]), /仅可/)
  assert.deepEqual(s, before)
  const built = edit(s, '木桥', [68, 64])
  assert.equal(built.bag.木, s.bag.木 - 2)
  assert.equal(built.tier, s.tier)
  const moved = edit(built, '拆除', [68, 63])
  assert.equal(moved.bag.木, s.bag.木 - 1)
  assert.throws(() => run(moved, 'go', { p: [68, 63] }))
  assert.deepEqual(run(moved, 'go', { p: [70, 63] }).p, [70, 63])
  assert.throws(() => run(moved, 'edit', {
    kind: '移动', from: [68, 64], cells: [[69, 64]], r: 0,
  }), /仅可/)
})
