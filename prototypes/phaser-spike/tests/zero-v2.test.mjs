import test from 'node:test'
import assert from 'node:assert/strict'
import { experiment, handle } from '../server/zero-v2.mjs'

const tree = { op: 'edit', kind: '小树', cells: [[10, 10]], r: 0, rev: 0 }

test('remote edits are optional, atomic and undoable', () => {
  let s = experiment()
  const run = (mode, action) => handle(s, JSON.stringify({ mode, action }), next => { s = next })
  const before = structuredClone(s)
  assert.equal(run('observe').p, undefined)
  assert.equal(run('wait').saved, false)
  assert.equal(run('preview', tree).tier, 5)
  for (const bad of [{ op: 'go', p: [1, 2], rev: 0 }, { ...tree, grant: {} },
    { ...tree, kind: '不存在' }, { ...tree, cells: [[10, 10], s.p] }])
    assert.ok(run('commit', bad).error)
  assert.deepEqual(s, before)
  assert.equal(run('commit', tree).saved, true)
  assert.equal(s.maps.town.items['10,10'].k, '小树')
  assert.deepEqual(s.p, before.p)
  assert.ok(run('commit', tree).error)
  assert.equal(run('commit', { op: 'undo', rev: 1 }).saved, true)
  assert.deepEqual(s.maps.town.items, before.maps.town.items)
  s.grant.revoked = true
  assert.ok(run('commit', { ...tree, rev: 2 }).error)
})

test('creative batch exceeds legacy item, sequence, packet and material limits', () => {
  const s = experiment()
  s.seq = 1000000
  s.grant.limit = 1
  const cells = []
  const m = s.maps.town
  for (let x = 1; x < 127 && cells.length < 1900; x++)
    for (let y = 1; y < 95; y++) {
      const p = [x, y]
      if (!m.items[p] && !m.ports[p] && !m.walls[p] && String(p) !== String(s.p))
        cells.push(p)
    }
  let saved
  const result = handle(s, JSON.stringify({ mode: 'commit',
    action: { ...tree, kind: '石路', cells } }), next => { saved = next })
  assert.equal(result.saved, true, result.error)
  assert.deepEqual(saved.bag, s.bag)
  assert.equal(Object.keys(saved.maps.town.items).length, Object.keys(m.items).length + cells.length)
})

test('101 mansions create 101 accessible interiors in one edit', () => {
  const s = experiment()
  const cells = Array.from({ length: 101 }, (_, i) =>
    [10 + (i % 11) * 2, 10 + Math.floor(i / 11) * 2])
  const result = handle(s, JSON.stringify({
    mode: 'commit', action: { ...tree, kind: '公馆', cells },
  }), next => {
    assert.equal(Object.keys(next.maps).length, Object.keys(s.maps).length + 101)
    for (const [x, y] of cells) {
      const room = next.maps.town.items[[x, y]].room
      assert.equal(next.maps.town.ports[[x, y + 1]].to, room)
      assert.equal(next.maps[room].ports['8,15'].to, 'town')
    }
  })
  assert.equal(result.saved, true, result.error)
})
