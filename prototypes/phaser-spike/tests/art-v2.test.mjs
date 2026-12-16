import test from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync, readdirSync } from 'node:fs'
import { createHash } from 'node:crypto'
import {
  catalog,
  initial,
  terrainSample,
  settlementSample,
} from '../server/world-v2.mjs'
import { artNames, props, inventoryArt } from '../client/world-v2/art.js'
const root = new URL('../assets/world-v2/', import.meta.url)
const read = (path) => readFileSync(new URL(path, root))
const check = (id) => assert.ok(artNames.includes(id), String(id))
test('V2: exact PNG allowlist and archived GPT sheets', () => {
  const files = readdirSync(new URL('gpt/', root)).filter((n) =>
    n.endsWith('.png'),
  )
  assert.deepEqual(files.sort(), artNames.map((n) => n + '.png').sort())
  const rows = read('sources/atlas.tsv')
    .toString()
    .trim()
    .split('\n')
    .map((r) => r.split('\t'))
  assert.equal(new Set(rows.map((r) => r[2])).size, 96)
  const sheets = new Set()
  for (const line of read('sources/SHA256SUMS').toString().trim().split('\n')) {
    const [hash, path] = line.split(/\s+/)
    assert.equal(createHash('sha256').update(read(path)).digest('hex'), hash)
    sheets.add(path)
  }
  assert.equal(sheets.size, 8)
  for (const [sheet, , name] of rows) {
    check(name)
    assert.ok(sheets.has('sources/' + sheet + '.png'))
  }
})
test('V2: build catalog, map items, inventory and state variants', () => {
  for (const world of [initial(), terrainSample(), settlementSample()]) {
    for (const k of Object.keys(world.bag)) check('icon-' + inventoryArt[k])
    for (const m of Object.values(world.maps))
      for (const { k } of Object.values(m.items))
        if (k !== '门') check(props[k]?.[0])
  }
  for (const k of Object.keys(catalog)) check(props[k]?.[0])
  for (const [id] of Object.values(props)) check(id)
  for (const id of Object.values(inventoryArt)) check('icon-' + id)
  for (const axis of ['x', 'y'])
    for (const id of [
      'wall-' + axis,
      'wall-' + axis + '-cap',
      'door-' + axis + '-open',
      'door-' + axis + '-closed',
    ])
      check(id)
  for (const actor of ['player', 'farmer', 'sheep'])
    for (const dir of ['sw', 'se', 'nw', 'ne']) check(actor + '-' + dir)
  for (const id of 'wall-cross wall-tee icon-bucket-empty lamp-on chest-wood campfire-on flame-1 flame-2 sprout buds bush-young bush-half wheat-young wheat stubble pasture-0 pasture-1 pasture-2 pasture-3'.split(
    ' ',
  ))
    check(id)
})
