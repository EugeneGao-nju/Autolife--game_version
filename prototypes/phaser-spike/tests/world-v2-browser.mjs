import { DatabaseSync } from 'node:sqlite'
import { chromium } from '../client/node_modules/playwright/index.mjs'
import { spawn } from 'node:child_process'
import { once } from 'node:events'
import { setTimeout as wait } from 'node:timers/promises'
import assert from 'node:assert/strict'
import { artNames } from '../client/world-v2/art.js'
const terrain = process.env.TERRAIN_ONLY === '1'
const settlement = process.env.SETTLEMENT_ONLY === '1'
const port = settlement
  ? '3190'
  : terrain
    ? '3189'
    : process.env.NAV_ONLY
      ? '3188'
      : '3187'
const url = 'http://127.0.0.1:' + port,
  id = String(Date.now())
let server, browser, page
const state = () => fetch(url + '/state').then((res) => res.json())
async function start() {
  server = spawn(process.execPath, ['server/play-v2.mjs'], {
    stdio: 'inherit',
    env: {
      PATH: process.env.PATH,
      [settlement ? 'V2_SETTLEMENT' : terrain ? 'V2_TERRAIN' : 'V2_TEST']: id,
      PORT: port,
    },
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
const panel = (name) => page.locator('header [data-page=' + name + ']').click()
async function route(t) {
  const market = settlement && ['集市', '牧场'].includes(t)
  await panel(market ? 'town' : 'map')
  await page
    .locator(market ? '#places button' : '#routes button')
    .filter({ hasText: t })
    .first()
    .click()
}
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
async function plot(k, x, y, turns = 0) {
  await panel('build')
  await page.locator('#parts button').filter({ hasText: k }).first().click()
  for (let i = 0; i < turns; i++) await page.keyboard.press('r')
  const b = await page.locator('canvas').boundingBox()
  await page.mouse.click(
    b.x + b.width / 2 + (x - y) * 32,
    b.y + b.height / 2 + (x + y) * 16,
  )
  await page.mouse.move(1, 1)
  return terrain || settlement
    ? doAct(() => page.click('#submit'))
    : press('Enter')
}
async function snap(name) {
  await page.screenshot({ path: '.work/v2-' + name + '.png' })
}
// Drive only visible controls. Observe the DOM and normal HTTP responses.
async function navigation() {
  const primary = page.locator('#primary')
  const click = () => doAct(() => primary.click())
  async function at(name) {
    await page.locator('#location').filter({ hasText: name }).waitFor()
    console.log(await page.locator('#location').innerText())
  }
  await at('暮钟庄园')
  assert.deepEqual((await go('走廊')).p, [15, 10])
  await snap('door-y')
  assert.equal((await click()).message, '开门')
  await snap('door-y-open')
  assert.deepEqual((await click()).p, [23, 14])
  await snap('junction')
  assert.deepEqual((await go('起居书房')).p, [9, 9])
  await press('s')
  await press('w')
  await press('3')
  const first = await go('庄园外围')
  assert.deepEqual(first.p, [9, 16])
  assert.match(await primary.innerText(), /开门.*9,17/)
  await page.keyboard.press('s')
  await snap('door')
  for (let n = 0; n < 5; n++) {
    const label = await primary.innerText()
    if (!label.includes('开门')) break
    const open = n % 2 ? await press('e') : await click()
    assert.equal(open.message, '开门')
    if (!n) await snap('door-open')
    assert.equal(open.bag.水, 3)
    assert.match(await primary.innerText(), /继续寻路/)
    if (n % 2) await click()
    else await press('e')
  }
  assert.match(await primary.innerText(), /离开.*庄园外围/)
  await snap('portal')
  await click()
  await at('庄园外围')
  async function cross(name, key = false) {
    await go(name)
    assert.ok((await primary.innerText()).includes(name))
    if (key) await press('e')
    else await click()
    await at(name)
  }
  await cross('边境聚落')
  await cross('酒馆')
  await snap('inn')
  await press('e')
  await at('边境聚落')
  await cross('庄园外围', true)
  await cross('暮钟庄园')
  await cross('庄园外围', true)
  await cross('边境森林')
  await cross('遗迹外围', true)
  await cross('遗迹内围')
  await cross('遗迹外围', true)
  await cross('边境森林')
  await cross('边境聚落', true)
  await cross('边境森林')
  await cross('庄园外围', true)
  await cross('暮钟庄园')
  console.log('PASS navigation round trips')
}
try {
  await start()
  browser = await chromium.launch({
    executablePath: process.env.CHROMIUM || '/usr/bin/chromium',
    args: ['--no-sandbox'],
  })
  page = await browser.newPage({ viewport: { width: 1280, height: 800 } })
  page.setDefaultTimeout(5000)
  const errors = []
  page.on('pageerror', (e) => errors.push(e.message))
  await page.goto(url)
  await page.waitForSelector('#location')
  assert.ok(await page.locator('#art-error').isHidden())
  const loaded = await page.evaluate(() =>
    performance
      .getEntriesByType('resource')
      .map((e) => new URL(e.name).pathname)
      .filter((p) => p.startsWith('/gpt/')),
  )
  assert.deepEqual(
    new Set(loaded),
    new Set(artNames.map((id) => '/gpt/' + id + '.png')),
  )
  if (settlement) {
    const click = () => doAct(() => page.locator('#primary').click())
    await snap('world')
    const atStart = await state()
    await page.keyboard.press('p')
    await page.waitForSelector('#settings')
    await page.keyboard.press('w')
    await page.keyboard.press('2')
    assert.equal((await state()).rev, atStart.rev)
    await page.check('#minimal')
    await page.uncheck('#grid')
    await page.selectOption('#zoom', '1.25')
    await snap('settings')
    await page.click('#back')
    assert.ok(
      await page
        .locator('canvas')
        .evaluate((el) => el === document.activeElement),
    )
    await page.reload()
    await page.waitForSelector('#location')
    assert.equal(await page.locator('canvas').getAttribute('width'), '1024')
    await panel('settings')
    assert.ok(await page.isChecked('#minimal'))
    assert.ok(!(await page.isChecked('#grid')))
    await page.click('#reset')
    await page.keyboard.press('Escape')
    await panel('pack')
    assert.match(await page.innerText('#bag'), /麦子/)
    await snap('inventory')
    await page.click('#back')
    await page.keyboard.press('m')
    await snap('map')
    await page.keyboard.press('Escape')
    await panel('build')
    await page.locator('#parts button').filter({ hasText: '仓库' }).click()
    await page.click('#rotate')
    assert.match(await page.innerText('#target'), /↘/)
    await page.keyboard.press('Escape')
    assert.ok(!(await page.isVisible('#edit')))
    assert.equal((await state()).rev, atStart.rev)
    await panel('town')
    assert.match(await page.locator('#society').innerText(), /农夫 安禾.*绵羊/)
    await snap('market')
    assert.equal(
      await page.evaluate(() => document.documentElement.scrollWidth),
      1280,
    )
    assert.equal(
      await page
        .locator('#menu')
        .evaluate((el) => el.scrollWidth <= el.clientWidth),
      true,
    )
    await page.keyboard.press('Escape')
    await page.keyboard.press('b')
    await snap('blueprints')
    await page.click('#back')
    const built = await plot('仓库', 0, -1)
    const room = built.m.items['73,48'].room
    assert.equal((await click()).map, room)
    await snap('warehouse')
    assert.equal((await plot('拆除', -1, -3)).m.items['7,12'], undefined)
    for (const y of [-3, -4, -5]) {
      const built = await plot('隔墙', 1, y, 1)
      assert.equal(built.m.items[[9, 15 + y]].r, 1)
    }
    await snap('warehouse-y')
    assert.equal((await click()).map, 'town')
    await go('牧场')
    await snap('pasture')
    const farmerX = (await state()).m.village.residents[0].p[0]
    await page.waitForFunction(
      async (x) => {
        const current = await fetch('/state').then((r) => r.json())
        return current.m.village.residents[0].p[0] !== x
      },
      farmerX,
      { polling: 300 },
    )
    await go('集市')
    await page
      .locator('#primary')
      .filter({ hasText: '换麦子' })
      .waitFor({ timeout: 15000 })
    const sold = await click()
    assert.equal(sold.bag.麦子, 1)
    assert.ok(sold.m.village.plots['78,53'].harvests > 0)
    assert.equal(sold.m.village.trades, 1)
    await snap('settlement')
    await stop()
    const db = new DatabaseSync('.work/world-v2/settlement-' + id + '.sqlite', {
      readOnly: true,
    })
    const saved = JSON.parse(db.prepare('SELECT body FROM world').get().body)
    db.close()
    await wait(2100)
    const restored = await start()
    assert.equal(restored.time, saved.time)
    assert.deepEqual(restored.m.village, saved.maps.town.village)
    assert.equal(restored.bag.麦子, 1)
    await page.reload()
    await page.waitForSelector('#location')
    await go('预留地')
    const again = await click()
    assert.equal(again.map, room)
    assert.equal(again.m.items['9,12'].k, '隔墙')
    for (const y of [10, 11, 12]) assert.equal(again.m.items[[9, y]].r, 1)
    assert.equal(again.m.items['7,12'], undefined)
    await page.route('**/state', (route) => route.abort())
    await page.waitForSelector('#network')
    await page.keyboard.press('s')
    assert.equal((await state()).rev, again.rev)
    await page.unroute('**/state')
    await page.click('#retry')
    await page.waitForSelector('#network', { state: 'hidden' })
    assert.equal((await state()).rev, again.rev)
    assert.deepEqual(errors, [])
    console.log(
      'PASS warehouse, partitions, actors, grazing, harvest, trade, offline freeze, restart',
    )
  } else if (terrain) {
    const bridge = (s) => s.m.items['68,64']?.k
    assert.equal((await state()).m.terrain['68,64'], '河流')
    await snap('river')
    assert.equal(bridge(await plot('木桥', 2, 1)), '木桥')
    await panel('build')
    assert.equal(bridge(await doAct(() => page.click('#undo'))), undefined)
    assert.equal(bridge(await plot('木桥', 2, 1)), '木桥')
    assert.equal((await plot('拆除', 2, 0)).m.items['68,63'], undefined)
    assert.deepEqual((await go('东岸')).p, [70, 63])
    await page.reload()
    await page.waitForSelector('#location')
    assert.equal(bridge(await state()), '木桥')
    await stop()
    const restored = await start()
    assert.equal(bridge(restored), '木桥')
    assert.equal(restored.m.items['68,63'], undefined)
    assert.deepEqual(restored.p, [70, 63])
    await page.reload()
    await page.waitForSelector('#location')
    assert.deepEqual((await go('西岸')).p, [66, 63])
    await assert.rejects(plot('拆除', 2, 1), /通行受阻/)
    assert.equal(bridge(await state()), '木桥')
    assert.deepEqual(errors, [])
    console.log(
      'PASS terrain bridge build, remove, cross, reload, restart, protect last crossing',
    )
  } else if (process.env.NAV_ONLY) {
    await navigation()
    assert.deepEqual(errors, [])
    const broken = await browser.newPage()
    await broken.route('**/gpt/door-x-open.png', (r) => r.abort())
    await broken.goto(url)
    await broken.waitForSelector('#art-error', { timeout: 5000 })
    assert.match(await broken.locator('#art-error').innerText(), /door-x-open/)
    await broken.close()
    console.log('PASS missing door asset alert')
  } else {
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
    await panel('pack')
    await doAct(() => page.locator('#tools button').nth(1).click())
    assert.match(await page.locator('#fire').innerText(), /\[Q\] 点燃/)
    await wait(1100)
    assert.ok(!(await state()).m.items['48,46'].fire)
    const fire = await doAct(() => page.click('#fire'))
    await snap('fire')
    assert.equal(fire.m.items['48,46'].fire, 2)
    await stop()
    // Screenshot rendering can span live ticks. Compare the actual shutdown snapshot.
    const db = new DatabaseSync('.work/world-v2/test-' + id + '.sqlite', {
      readOnly: true,
    })
    const stopped = JSON.parse(
      db.prepare('SELECT body FROM world WHERE id=1').get().body,
    )
    db.close()
    await wait(2100)
    const restored = await start()
    assert.equal(restored.time, stopped.time)
    assert.deepEqual(
      restored.m.items['48,46'],
      stopped.maps.yard.items['48,46'],
    )
    await page.reload()
    await page.waitForSelector('#location')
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
  }
} finally {
  await browser?.close()
  await stop()
}
