import { chromium } from '../client/node_modules/playwright/index.mjs'
import { spawn } from 'node:child_process'
import { once } from 'node:events'
import { setTimeout as wait } from 'node:timers/promises'
import assert from 'node:assert/strict'
const url = 'http://127.0.0.1:3187',
  id = String(Date.now())
let server, browser, page
const state = () => fetch(url + '/state').then((res) => res.json())
async function start() {
  server = spawn(process.execPath, ['server/play-v2.mjs'], {
    stdio: 'inherit',
    env: { ...process.env, V2_TEST: id, PORT: '3187' },
  })
  for (let i = 0; i < 100; i++) {
    if (server.exitCode !== null) throw Error('server stopped')
    try {
      return await state()
    } catch {
      await wait(50)
    }
  }
  throw Error('start timeout')
}
async function stop() {
  if (server?.exitCode === null) {
    server.kill()
    await once(server, 'exit')
  }
}
const button = (t) => page.getByText(t, { exact: true }).first().click()
const route = (t) =>
  page.locator('#routes button').filter({ hasText: t }).first().click()
async function doAct(fn) {
  const result = page.waitForResponse((res) => res.url() === url + '/act', {
    timeout: 4000,
  })
  await fn()
  const data = await (await result).json()
  await page.waitForTimeout(100)
  assert.ok(!data.error, data.error)
  return data
}
const press = (k) => doAct(() => page.keyboard.press(k))
const go = (t) => doAct(() => route(t))
async function plot(k, x, y) {
  await page.locator('#parts button').filter({ hasText: k }).first().click()
  const b = await page.locator('canvas').boundingBox()
  await page.mouse.click(
    b.x + b.width / 2 + (x - y) * 32,
    b.y + b.height / 2 + (x + y) * 16,
  )
  await page.mouse.move(1, 1)
  return press('Enter')
}
async function snap(name) {
  await page.screenshot({ path: '.work/v2-' + name + '.png' })
}
try {
  await start()
  browser = await chromium.launch({
    executablePath: process.env.CHROMIUM || '/usr/bin/chromium',
    args: ['--no-sandbox'],
  })
  page = await browser.newPage({ viewport: { width: 1440, height: 900 } })
  page.setDefaultTimeout(5000)
  const errors = []
  page.on('pageerror', (e) => errors.push(e.message))
  await page.goto(url)
  await page.waitForSelector('#routes button')
  await press('e')
  await snap('hall')
  for (let i = 0; i < 6; i++) {
    const d = await go('庄园外围')
    const next = await press('e')
    if (next.map === 'yard') break
    assert.equal(next.message, '开门')
  }
  assert.equal((await state()).map, 'yard')
  await go('庭院')
  await plot('小树', 0, 1)
  await press('2')
  assert.match(await page.locator('#hint').innerText(), /\[Q\] 点燃/)
  await wait(1100)
  assert.ok(!(await state()).m.items['48,46'].fire)
  const fire = await press('q')
  await snap('fire')
  assert.equal(fire.m.items['48,46'].fire, 2)
  await stop()
  await wait(2100)
  const restored = await start()
  assert.equal(restored.time, (await state()).time)
  assert.ok(restored.time - fire.time <= 3)
  await page.reload()
  await page.waitForSelector('#routes button')
  await press('3')
  await press('e')
  const wet = await press('e')
  assert.equal(wet.bag.水, 1)
  assert.equal(wet.m.items['48,46'].fire, 0)
  await press('1')
  await press('e')
  await press('e')
  assert.equal((await press('e')).bag.木, 10)
  await plot('拆除', 0, 1)
  await plot('玫瑰', 0, 1)
  await press('3')
  await press('e')
  await plot('椅', 2, 1)
  await plot('围栏', 4, 1)
  await go('边境聚落')
  await press('e')
  await go('酒馆')
  assert.match((await press('e')).map, /house/)
  assert.equal((await press('e')).map, 'town')
  await go('预留地')
  await plot('住宅', 0, -1)
  await snap('town')
  const home = await press('e')
  assert.match(home.map, /house/)
  assert.equal((await press('e')).map, 'town')
  await plot('拆除', 0, -1)
  await go('边境森林')
  assert.equal((await press('e')).map, 'wood')
  await go('空地')
  await plot('大树', 1, 0)
  await plot('拆除', 1, 0)
  await go('遗迹外围')
  await press('e')
  await go('遗迹内围')
  assert.equal((await press('e')).map, 'vault')
  assert.deepEqual(errors, [])
  console.log(
    'PASS Chromium hall → yard, Q, restart, water, wood, gardening, T5, inn, build/enter/remove, forest → vault',
  )
} finally {
  await browser?.close()
  await stop()
}
