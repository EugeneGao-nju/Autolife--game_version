import assert from 'node:assert/strict'
import {mkdir, mkdtemp, rm} from 'node:fs/promises'
import {spawn, execFileSync} from 'node:child_process'
import {once} from 'node:events'
import {createServer} from 'node:net'
import {fileURLToPath} from 'node:url'
import {chromium} from '../../client/node_modules/playwright/index.mjs'
import data from '../../assets/scene-preview/scenes.json' with {type:'json'}
import {load,key as cellKey} from '../../client/scene-preview/model.ts'

const root = fileURLToPath(new URL('../../',import.meta.url))
const python = process.env.PYTHON ?? fileURLToPath(new URL('../../.venv/bin/python',import.meta.url))
const probe = createServer()
probe.listen(0, '127.0.0.1')
await once(probe, 'listening')
const {port} = probe.address()
await new Promise(resolve=>probe.close(resolve))
const base = 'http://127.0.0.1:'+port
const evidence = new URL('../../.work/scene-preview/',import.meta.url)
await mkdir(evidence,{recursive:true})
const temporary = await mkdtemp(fileURLToPath(new URL('e2e-',evidence)))
const database = temporary+'/play.sqlite3'
let server
async function startServer() {
  server = spawn(python,['-B','-m','uvicorn','server.scene_preview:app','--host','127.0.0.1',
    '--port',String(port),'--log-level','warning'],{
    cwd:root,env:{...process.env,AUTOLIFE_PLAY_DB:database},stdio:['ignore','ignore','inherit']
  })
  for (let attempt=0;attempt<100;attempt++) {
    if (server.exitCode !== null) throw Error('Playtest backend exited during startup')
    try {
      const response = await fetch(base+'/play/state')
      if (response.ok) return (await response.json()).generation
    } catch {
      // Wait for the new process to listen.
    }
    await new Promise(resolve=>setTimeout(resolve,50))
  }
  throw Error('Playtest backend did not start')
}
async function stopServer() {
  if (!server || server.exitCode !== null || server.signalCode !== null) return
  const closed = once(server,'exit')
  server.kill('SIGTERM')
  await closed
}

let browser
let page
let canvas
const errors = []
async function openPage(scene,x,y,route='/') {
  page = await browser.newPage({viewport:{width:1280,height:800},deviceScaleFactor:1})
  page.on('pageerror',error=>errors.push(error.message))
  page.on('console',message=>{
    if (message.type()==='warning') errors.push(message.text())
    // Chromium emits one generic console error per intentional 409/503.
    if (message.type()==='error' && !/^Failed to load resource:.*(?:409|503)/.test(message.text())) {
      errors.push(message.text())
    }
  })
  page.on('requestfailed',request=>errors.push(request.url()+' '+request.failure()?.errorText))
  page.on('response',response=>{
    if (response.status()>=400 &&
        !(response.url()===base+'/play/move' && [409,503].includes(response.status())) &&
        !([base+'/play/state',base+'/play/maps'].includes(response.url()) && response.status()===503)) {
      errors.push(response.url()+' '+response.status())
    }
  })
  canvas = page.locator('canvas')
  await page.goto(base+route)
  await page.locator('#enter-game').click()
  await page.waitForFunction(()=>document.querySelector('#result').textContent==='已读取确认位置')
  await samePosition(x,y)
  assert.equal(await canvas.getAttribute('data-scene'),scene)
}
const output = id => page.locator('#'+id).textContent()
const key = async (k,expected='移动成功',status=200) => {
  const response = page.waitForResponse(r=>r.url()===base+'/play/move')
  await page.keyboard.press(k)
  assert.equal((await response).status(),status)
  await page.waitForFunction(text=>document.querySelector('#result').textContent===text,expected)
}
const samePosition = async (x,y) => assert.match(await output('position'),new RegExp(`\\(${x}, ${y}, 0\\)`))
const screenshot = async name => {
  await page.evaluate(()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve))))
  await page.screenshot({path:fileURLToPath(new URL(name+'.png',evidence))})
}
async function keys(k,n) {
  for (let i=0;i<n;i++) await key(k)
}
async function controls(id,value) {
  await page.selectOption('#'+id,value)
  await page.locator('#'+id).evaluate(el=>el.blur())
}
async function assertRejected(direction,x,y,reason) {
  await key(direction,'移动拒绝 · '+reason,409)
  await samePosition(x,y)
  assert.equal(await output('result'),'移动拒绝 · '+reason)
}
// Count the player's unique coat-color pixels near the projected foot anchor.
async function coat(x,y) {
  return canvas.evaluate((el,[x,y])=>{
    const sx = 500+32*(x-y)-32
    const sy = 260+16*(x+y)-(16*(11+9)/2-28)
    const pixels = el.getContext('2d').getImageData(sx-9,sy-34,17,34).data
    let count = 0
    for (let i=0;i<pixels.length;i+=4) if (pixels[i]===104 && pixels[i+1]===114 && pixels[i+2]===121) count++
    return count
  },[x,y])
}
let registry = data.scenes
const walks = [['ArrowDown','ArrowUp',0,1],['ArrowUp','ArrowDown',0,-1],
  ['ArrowLeft','ArrowRight',-1,0],['ArrowRight','ArrowLeft',1,0]]
async function walkTo(x,y) {
  const config = registry.find(room=>room.id===currentScene)
  const map = load(config,data.objects)
  const from = (await output('position')).match(/-?\d+/g).slice(0,3).map(Number)
  const queue = [[from,[]]]
  const seen = new Set([cellKey(from)])
  for (const [at,path] of queue) {
    if (at[0]===x && at[1]===y) {
      for (const step of path) await key(step)
      return
    }
    for (const [step,,dx,dy] of walks) {
      const to = [at[0]+dx,at[1]+dy,0]
      if (seen.has(cellKey(to)) || map.rejection(at,to)) continue
      seen.add(cellKey(to))
      queue.push([to,[...path,step]])
    }
  }
  throw Error('Unreachable test coordinate')
}
let currentScene = 'S001'
async function clickStudy(x,y) {
  const rect = await canvas.boundingBox()
  await page.mouse.click(rect.x+(500+x-32)*rect.width/1000,rect.y+(260+y-132)*rect.height/520)
}

async function lampPixel() {
  await page.evaluate(()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve))))
  return canvas.evaluate(el=>Array.from(el.getContext('2d').getImageData(500,196,1,1).data))
}

async function verifyProps() {
  const confirmed = async ()=>(await (await fetch(base+'/play/state')).json())
  const initial = await confirmed()
  await clickStudy(12,-34)
  assert.match(await output('interaction-result'),/相邻/)
  await page.keyboard.press('e')
  assert.equal(await page.locator('#shelf').isVisible(),false)
  assert.deepEqual(await confirmed(),initial)

  await walkTo(1,1)
  assert.match(await output('interaction'),/E.*书架/)
  // A different shelf remains out of reach even when one is available on E.
  await clickStudy(76,-2)
  assert.match(await output('interaction-result'),/相邻/)
  assert.equal(await page.locator('#shelf').isVisible(),false)
  const besideShelf = await confirmed()
  await page.keyboard.press('e')
  await page.locator('#shelf[open]').waitFor()
  assert.match(await page.locator('#shelf').textContent(),/雨夜守灯记/)
  await screenshot('S001-shelf')
  await page.keyboard.press('ArrowDown')
  await page.keyboard.press('w')
  await page.keyboard.press('Escape')
  await page.waitForFunction(()=>document.activeElement===document.querySelector('canvas'))
  assert.equal(await page.locator('#shelf').isVisible(),false)
  await clickStudy(12,-34)
  await page.locator('#shelf[open]').waitFor()
  await page.locator('#close-shelf').click()
  await page.waitForFunction(()=>document.activeElement===document.querySelector('canvas'))
  assert.deepEqual(await confirmed(),besideShelf)

  await walkTo(4,4)
  assert.match(await output('interaction'),/E.*台灯.*临时灯效/)
  const besideLamp = await confirmed()
  const lit = await lampPixel()
  await screenshot('S001-lamp-on')
  await clickStudy(32,68)
  assert.match(await output('interaction-result'),/已熄灭/)
  const unlit = await lampPixel()
  assert.equal(lit[3],255)
  assert.equal(unlit[3],255)
  assert(lit[0]>unlit[0] && lit[1]>unlit[1],
    `Expected a brighter shade at the same pixel, got ${lit} vs ${unlit}`)
  await screenshot('S001-lamp-off')
  await page.keyboard.press('e')
  assert.match(await output('interaction-result'),/已点亮/)
  assert.deepEqual(await lampPixel(),lit)
  await page.keyboard.press('e')
  assert.deepEqual(await confirmed(),besideLamp)

  await walkTo(6,9)
  await key('ArrowDown','已通过门')
  assert.equal(await output('interaction'),'')
  await page.keyboard.press('e')
  await clickStudy(32,68)
  assert.equal(await output('interaction-result'),'')
  assert.equal(await page.locator('#shelf').isVisible(),false)
  await samePosition(2,1)
  await key('ArrowUp')
  await key('ArrowUp','已通过门')
  assert.deepEqual(await lampPixel(),unlit)
  await page.close()
  await openPage('S001',6,8)
  assert.deepEqual(await lampPixel(),lit)
  console.log('PASS. Mouse and E share prop reach. Modal restores focus without movement. Lamp pixels change, and only position persists.')
}

const arrow = {'+X':'ArrowRight','-X':'ArrowLeft','+Y':'ArrowDown','-Y':'ArrowUp'}
async function crossTo(target) {
  const room = registry.find(room=>room.id===currentScene)
  const door = room.portals.find(portal=>portal.target===target)
  await walkTo(...door.threshold)
  await key(arrow[door.outward],'已通过门')
  currentScene = target
  const paired = registry.find(room=>room.id===target).portals.find(portal=>portal.target===room.id)
  assert.equal(await canvas.getAttribute('data-scene'),target)
  const visible = (await (await fetch(base+'/play/maps?scene=S001')).json()).scenes
  assert.deepEqual(visible.map(room=>room.id),[target])
  assert(visible[0].portals.every(portal=>Object.keys(portal).sort().join(',')==='outward,threshold'))
  await samePosition(...paired.landing)
  return paired.landing
}

async function verifyWorld() {
  // Internal fixture, intentionally not obtained from a public endpoint.
  registry = JSON.parse(execFileSync(python,['-B','-c',
    'import json; from server.scene_preview import ROOT; from server.preview_maps import load_maps; print(json.dumps(load_maps(ROOT / "assets/scene-preview")[1]))'
  ],{cwd:root,encoding:'utf8'}))
  assert.equal(registry.length,19)
  const route = ['S002','S003','S007','S010','S011','S010','S015','S016','S018','S019']
  let landing
  for (const scene of route) {
    landing = await crossTo(scene)
    await screenshot(scene+'-world')
  }
  const ruin = registry.find(room=>room.id==='S019')
  const [x,y] = ruin.reserved[0].at
  await walkTo(x,y)
  const outward = x===0 ? 'ArrowLeft' : x===ruin.width-1 ? 'ArrowRight'
    : y===0 ? 'ArrowUp' : 'ArrowDown'
  await assertRejected(outward,x,y,'场景边界')
  assert.match(await output('exits'),/遗迹地下.*封闭/)
  await screenshot('S019-sealed')
  await walkTo(...landing)
  const before = (await (await fetch(base+'/play/state')).json()).generation
  await page.close()
  await stopServer()
  assert.notEqual(await startServer(),before)
  await openPage('S019',...landing.slice(0,2))
  const home = ['S018','S016','S015','S010','S007','S003','S002','S001']
  for (const scene of home) await crossTo(scene)
  await samePosition(6,8)
  await screenshot('S001-world-return')
  console.log('PASS. Chromium walked from S001 through the settlement and forest to S019, rejected the sealed exit, restored S019 after restart, and returned to S001.')
}

function inject(sql) {
  execFileSync(python,['-B','-c',
    'import sqlite3,sys; db=sqlite3.connect(sys.argv[1]); db.executescript(sys.argv[2]); db.close()',
    database,sql])
}
async function verifyShell() {
  const startState = async ()=>(await (await fetch(base+'/play/state')).json())
  const before = await startState()
  await page.keyboard.press('m')
  await page.locator('#front-menu[open]').waitFor()
  await page.getByRole('button',{name:'03 记录'}).click()
  await page.locator('#panel-records').getByText(/没有玩家可读/).waitFor()
  await screenshot('frontend-records')
  await page.keyboard.press('ArrowDown')
  assert.deepEqual(await startState(),before)
  await page.getByRole('button',{name:'04 系统'}).click()
  await page.selectOption('#hud-setting','immersive')
  await page.keyboard.press('Escape')
  await page.waitForFunction(()=>document.activeElement===document.querySelector('canvas'))
  assert.equal(await page.locator('footer').isVisible(),false)
  await page.reload()
  await page.locator('#enter-game').click()
  await page.waitForFunction(()=>document.documentElement.querySelector('#result').textContent==='已读取确认位置')
  assert.equal(await page.locator('footer').isVisible(),false)
  await page.locator('#open-menu').click()
  await page.getByRole('button',{name:'04 系统'}).click()
  await page.selectOption('#hud-setting','standard')
  await page.locator('#close-menu').click()
  assert.equal(await page.locator('footer').isVisible(),true)

  await controls('click-mode','route')
  await clickStudy(32,16*13)
  await page.waitForFunction(()=>document.querySelector('#position').textContent.includes('(7, 6, 0)'))
  await controls('click-mode','inspect')
  await walkTo(6,8)

  // Inject a lost write response and one failed reconciliation read. The
  // app must recover from authoritative state without sending another move.
  const beforeDisconnect = await startState()
  let moves=0
  await page.route('**/play/move',async route=>{
    moves++
    await route.fulfill({status:503,contentType:'application/json',body:JSON.stringify({detail:'保存失败'})})
  })
  await page.route('**/play/state',route=>route.fulfill({status:503,contentType:'application/json',body:'{}'}))
  await page.keyboard.press('ArrowUp')
  await page.locator('#recovery').getByText(/无法确认位置/).waitFor()
  await page.keyboard.press('ArrowUp')
  assert.equal(moves,1)
  await page.unroute('**/play/state')
  await page.locator('#refresh').click()
  await page.waitForFunction(()=>document.querySelector('#result').textContent==='已读取确认位置')
  assert.deepEqual(await startState(),beforeDisconnect)
  await page.unroute('**/play/move')
  assert.equal(await page.locator('#recovery').isVisible(),false)

  await page.route('**/play/maps',route=>route.fulfill({status:503,contentType:'application/json',body:'{}'}))
  await page.reload()
  await page.locator('#enter-game').click()
  await page.locator('#recovery').getByText(/无法加载世界/).waitFor()
  await page.locator('#return-launch').click()
  await page.locator('#launch[open]').waitFor()
  await page.unroute('**/play/maps')
  await page.locator('#enter-game').click()
  await page.waitForFunction(()=>document.querySelector('#result').textContent==='已读取确认位置')
  assert.deepEqual(await startState(),beforeDisconnect)
  console.log('PASS. Launch, menu input isolation, honest panel states, persistent HUD, mouse route, failed load recovery and no replay after connectivity loss.')
}
try {
  const generation = await startServer()
  browser = await chromium.launch({
    executablePath:process.env.CHROMIUM ?? '/usr/bin/chromium',args:['--no-sandbox']
  })
  await openPage('S001',6,8,'/?scene=S002')
  const studyObjects = await canvas.getAttribute('data-objects')
  await screenshot('S001-study')
  await verifyShell()
  await verifyProps()
  await walkTo(5,9)
  for (const wall of ['cut','transparent','hidden']) {
    await controls('wall',wall)
    await assertRejected('ArrowDown',5,9,'场景边界')
    await screenshot('S001-wall-'+wall)
  }
  await controls('wall','cut')
  await walkTo(6,8)
  await keys('ArrowLeft',4)
  await keys('ArrowUp',4)
  await assertRejected('ArrowUp',2,4,'家具阻挡')
  await screenshot('S001-desk-rejected')
  await key('ArrowLeft')
  await keys('ArrowUp',3)
  await assertRejected('ArrowUp',1,1,'家具阻挡')
  await walkTo(6,8)
  await keys('ArrowRight',2)
  await keys('ArrowUp',5)
  await assertRejected('ArrowUp',8,3,'家具阻挡')
  console.log('PASS A04–A06. Desk, bookshelf and rest furniture reject keyboard moves.')

  await walkTo(6,8)
  await keys('ArrowLeft',5)
  await keys('ArrowUp',6)
  await keys('ArrowRight',2)
  await samePosition(3,2)
  const rear = (await canvas.getAttribute('data-depth')).split(' ')
  assert(rear.indexOf('player/body')<rear.indexOf('desk/2'))
  await screenshot('S001-occlusion-behind')
  const rearCoat = await coat(3,2)
  await keys('ArrowRight',2)
  await keys('ArrowDown',2)
  await samePosition(5,4)
  const front = (await canvas.getAttribute('data-depth')).split(' ')
  assert(front.indexOf('player/body')>front.indexOf('desk/2'))
  await screenshot('S001-occlusion-front')
  const frontCoat = await coat(5,4)
  assert(rearCoat<frontCoat,`Expected partially occluded coat, got ${rearCoat} vs ${frontCoat}`)
  console.log(`PASS A09. Desk depth reverses and exposed coat pixels change from ${rearCoat} to ${frontCoat}.`)

  await walkTo(0,0)
  const behindShelf = (await canvas.getAttribute('data-depth')).split(' ')
  assert(behindShelf.indexOf('player/body')<behindShelf.indexOf('shelf-a/0'))
  await screenshot('S001-shelf-behind')
  const shelfRearCoat = await coat(0,0)
  await walkTo(7,0)
  const beforeShelf = (await canvas.getAttribute('data-depth')).split(' ')
  assert(beforeShelf.indexOf('player/body')>beforeShelf.indexOf('shelf-c/1'))
  await screenshot('S001-shelf-front')
  const shelfFrontCoat = await coat(7,0)
  assert(shelfRearCoat<shelfFrontCoat,
    `Expected shelf occlusion to reduce coat pixels, got ${shelfRearCoat} vs ${shelfFrontCoat}`)
  console.log(`PASS. Shelf depth reverses and exposed coat pixels change from ${shelfRearCoat} to ${shelfFrontCoat}.`)

  await controls('camera','zoom')
  const rect = await canvas.boundingBox()
  // Study frame center is [32,160], offset zoom center is [56,178].
  const hit = async (x,y)=>{
    const px = rect.x+(500+2*(32*(x-y)-56))*rect.width/1000
    const py = rect.y+(260+2*(16*(x+y)-178))*rect.height/520
    await page.mouse.click(px,py)
    assert.equal(await output('picked'),`选择 (${x},${y},0)`)
  }
  await hit(6,5)
  await hit(8,4)
  await screenshot('S001-camera-picking')
  console.log('PASS A13. Real CSS pointer hits at offset ×2.')

  await walkTo(6,9)
  inject(`CREATE TRIGGER fail_write AFTER UPDATE ON preview_player
    BEGIN SELECT RAISE(ABORT, 'synthetic write fault'); END`)
  await key('ArrowDown','保存失败 · 已同步确认位置',503)
  await samePosition(6,9)
  assert.equal(await canvas.getAttribute('data-scene'),'S001')
  inject('DROP TRIGGER fail_write')
  await key('ArrowDown','已通过门')
  await samePosition(2,1)
  assert.equal(await canvas.getAttribute('data-scene'),'S002')
  currentScene = 'S002'
  const corridorObjects = await canvas.getAttribute('data-objects')
  await screenshot('S002-corridor')

  // The same outward key continues into the corridor, clear of the return threshold.
  await key('ArrowDown')
  await samePosition(2,2)
  await key('ArrowRight')
  await page.close()
  await openPage('S002',3,2,'/?scene=S001')
  await page.close()
  await stopServer()
  assert.notEqual(await startServer(), generation)
  await openPage('S002',3,2)

  await walkTo(2,13)
  await assertRejected('ArrowDown',2,13,'场景边界')
  await screenshot('S002-sealed-end')
  await walkTo(2,0)
  await key('ArrowUp','已通过门')
  currentScene = 'S001'
  await samePosition(6,8)
  assert.equal(await canvas.getAttribute('data-scene'),'S001')
  assert.equal(await canvas.getAttribute('data-objects'),studyObjects)
  await key('ArrowUp')
  await samePosition(6,7)
  await page.close()
  await openPage('S001',6,7)
  console.log('PASS. Chromium crossed both doors, rejected wall and write faults, and reopened both positions across browser and backend restarts.')

  await verifyWorld()

  for (const config of data.scenes) {
    if (config.id==='S002') {
      await walkTo(6,9)
      await key('ArrowDown','已通过门')
      currentScene = 'S002'
      assert.equal(await canvas.getAttribute('data-objects'),corridorObjects)
    }
    await walkTo(...config.spawn)
    const map = load(config,data.objects)
    const visited = new Set()
    async function visit(at) {
      visited.add(cellKey(at))
      for (const [step,back,dx,dy] of walks) {
        const to = [at[0]+dx,at[1]+dy,0]
        if (visited.has(cellKey(to)) || map.rejection(at,to)) continue
        await key(step)
        await samePosition(...to)
        await visit(to)
        await key(back)
      }
    }
    await visit(config.spawn)
    assert.equal(visited.size,config.width*config.height-map.occupied.size)
    console.log(`Rendered ${config.id} at all ${visited.size} reachable cells.`)
  }
  assert.equal(await canvas.count(),1)
  assert.deepEqual(errors,[])
  console.log(`PASS. ${await browser.version()}, 1280×800 DPR 1, object counts ${studyObjects}/${corridorObjects}.`)
} finally {
  await browser?.close()
  await stopServer()
  await rm(temporary,{recursive:true,force:true})
}
