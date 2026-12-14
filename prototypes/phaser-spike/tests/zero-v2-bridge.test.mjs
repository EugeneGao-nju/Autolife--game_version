import test from 'node:test'
import assert from 'node:assert/strict'
import { spawn } from 'node:child_process'
import { once } from 'node:events'
import { createInterface } from 'node:readline'
import { DatabaseSync } from 'node:sqlite'
import { randomInt } from 'node:crypto'

const root = new URL('../', import.meta.url)

async function session(id, run) {
  const child = spawn(process.execPath, ['server/play-v2.mjs'], {
    cwd: root,
    env: { V2_ZERO: '1', V2_TEST: id, PORT: '0' },
    stdio: ['pipe', 'pipe', 'inherit'],
  })
  const exited = once(child, 'exit')
  const lines = createInterface({ input: child.stdout })[Symbol.asyncIterator]()
  try {
    await run(async (mode, action) => {
      child.stdin.write(JSON.stringify({ mode, action }) + '\n')
      const line = await lines.next()
      assert.equal(line.done, false)
      return JSON.parse(line.value)
    })
  } finally {
    child.kill()
    await exited
  }
}

test('synthetic host checks receipts, readback and restart in a separate database', async () => {
  const id = String(Date.now()) + randomInt(1000000)
  const action = { op: 'edit', rev: 0, kind: '灯', cells: [[10, 10]], r: 0 }
  function checkLamp(view) {
    assert.equal(view.rev, 1)
    assert.deepEqual(view.objects.filter(([, [x, y]]) => x === 10 && y === 10),
      [['灯', [10, 10], 0]])
  }
  await session(id, async send => {
    const start = await send('observe')
    assert.equal(start.rev, 0)
    assert.equal(start.map, 'town')
    assert.equal((await send('wait')).saved, false)
    assert.ok((await send('commit', { ...action, cells: [[-1, 1]] })).error)
    assert.ok((await send('commit', { ...action, actor: 'player' })).error)
    const preview = await send('preview', action)
    assert.equal(preview.saved, false)
    assert.equal(preview.error, undefined)
    assert.deepEqual((await send('observe')).objects, start.objects)
    assert.equal((await send('commit', action)).saved, true)
    assert.ok((await send('commit', action)).error)
    checkLamp(await send('observe'))
  })
  await session(id, async send => checkLamp(await send('observe')))
  const db = new DatabaseSync(new URL('.work/world-v2/zero-test-' + id + '.sqlite', root),
    { readOnly: true })
  try {
    const rows = db.prepare('SELECT action FROM history').all()
    assert.equal(rows.length, 1)
    const entry = JSON.parse(rows[0].action)
    assert.equal(entry.source, 'zero-channel')
    assert.deepEqual(entry.command, action)
  } finally {
    db.close()
  }
})
