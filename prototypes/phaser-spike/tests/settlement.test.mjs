import test from 'node:test'
import assert from 'node:assert/strict'
import { initial, terrainSample, settlementSample, apply, view, tick } from '../server/world-v2.mjs'

const act = (s, op, data) => apply(s, { rev: s.rev, op, ...data }).s
const edit = (s, kind, p) => act(s, 'edit', { kind, cells: [p], r: 0 })

test('isolated warehouse blueprint uses normal room, gates and editable components', () => {
  for (const s of [initial(), terrainSample()]) {
    assert.ok(!s.grant.types.includes('仓库'))
    assert.equal(s.maps.town.village, undefined)
  }
  let s = edit(settlementSample(), '仓库', [73,48])
  assert.equal(s.bag.木, 12)
  assert.throws(() => edit(s, '拆除', [73,48]), /室内/)
  s = act(s, 'e', { p: s.p })
  const room = s.maps[s.map]
  assert.equal(room.items['7,14'].k, '储物箱')
  assert.equal(room.items['8,7'].k, '门')
  assert.throws(() => edit(s, '隔墙', [8,15]))
  s = edit(s, '拆除', [7,12])
  s = edit(s, '隔墙', [9,12])
  assert.equal(s.maps[s.map].items['9,12'].k, '隔墙')
  assert.equal(act(s, 'e', { p: s.p }).map, 'town')
})

test('living actors walk, expend energy, rest and feed on a protected lane', () => {
  const s = settlementSample()
  assert.throws(() => edit(s, '小树', [74,53]), /农牧/)
  const { residents: [a], animals: [b] } = s.maps.town.village
  for (let i = 0; i < 2; i++) tick(s)
  assert.deepEqual(a.p, [72,53])
  assert.equal(a.energy, 8)
  assert.deepEqual(b.p, [77,53])
  tick(s)
  assert.equal(b.hunger, 0)
  for (let i = 3; i < 11; i++) tick(s)
  assert.equal(a.energy, 10)
  assert.deepEqual(a.p, [70,53])
})

test('grazing consumes ripe grass and regrowth is deterministic across saves', () => {
  const s = settlementSample()
  const grass = s.maps.town.village.plots['78,53']
  for (let i = 0; i < 3; i++) tick(s)
  assert.equal(grass.harvests, 1)
  assert.equal(grass.growth, 0)
  tick(s)
  assert.equal(grass.growth, 1)
  const restored = JSON.parse(JSON.stringify(s))
  for (let i = 0; i < 24; i++) {
    tick(s)
    tick(restored)
  }
  assert.ok(grass.harvests > 2)
  assert.deepEqual(s.maps.town.village, restored.maps.town.village)
})

test('home is protected, harvest is carried before sale and previews cannot consume grain', () => {
  const s = settlementSample(), v = s.maps.town.village
  assert.throws(() => edit(s, '拆除', [70,52]), /权利/)
  s.p = [73,51]
  const trade = x => act(x, 'e', { p: [73,52] })
  assert.throws(() => trade(s), /交粮/)
  for (let i = 0; i < 5; i++) tick(s)
  assert.equal(v.residents[0].carry, 1)
  assert.equal(v.grain, 0)
  tick(s)
  tick(s)
  assert.equal(v.grain, 1)
  assert.match(view(s).actions.find(a => a.op === 'e').label, /换麦子/)
  assert.equal(v.grain, 1)
  const result = trade(s)
  assert.equal(result.bag.麦子, 1)
  assert.equal(result.bag.石, s.bag.石 - 1)
  assert.equal(result.maps.town.village.grain, 0)
  assert.throws(() => trade(result), /交粮/)
  assert.equal(v.grain, 1)
})
