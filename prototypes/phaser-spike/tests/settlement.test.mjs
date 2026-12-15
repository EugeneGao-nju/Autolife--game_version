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
