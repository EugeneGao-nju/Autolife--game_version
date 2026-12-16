import assert from 'node:assert/strict'
import {spawn} from 'node:child_process'
import {mkdir,mkdtemp} from 'node:fs/promises'
import {setTimeout as sleep} from 'node:timers/promises'
import {chromium} from '../../client/node_modules/playwright/index.mjs'

const work = '.work/grass-sandbox'
const port = process.env.GRASS_TEST_PORT ?? '4183'
const url = `http://127.0.0.1:${port}`
await mkdir(work,{recursive:true})
const save = await mkdtemp(work+'/browser-')
let server
let browser

async function start() {
  server = spawn('.venv/bin/python',['-B','-m','uvicorn','server.grass_sandbox:app',
    '--host','127.0.0.1','--port',port,'--no-access-log'],{
    env:{...process.env,AUTOLIFE_GRASS_SAVE_DIR:save},stdio:'inherit',
  })
  for (let i=0;i<100;i++) {
    if (server.exitCode!==null) throw Error(`Server exited with ${server.exitCode}`)
    try {
      if ((await fetch(url+'/sandbox-state')).ok) return
    } catch {}
    await sleep(50)
  }
  throw Error('Sandbox server did not start')
}

async function stop() {
  if (server && server.exitCode===null && server.signalCode===null) {
    const exited = new Promise(resolve=>server.once('exit',resolve))
    server.kill('SIGTERM')
    await exited
  }
}

try {
  await start()
  browser = await chromium.launch({executablePath:process.env.CHROMIUM ?? '/usr/bin/chromium'})
  const page = await browser.newPage({viewport:{width:1120,height:760}})
  const pageErrors = []
  page.on('pageerror',error=>pageErrors.push(error))
  const status = page.locator('#result')
  const canvas = page.locator('canvas')
  const waitText = (id,text)=>page.waitForFunction(([id,text])=>
    document.querySelector(id).textContent.includes(text),[id,text])
  const at = (x,y)=>waitText('#position',`位置 (${x}, ${y}, 0)`)
  async function click(dx,dy,expected) {
    const box = await canvas.boundingBox()
    await page.mouse.click(box.x+(.5+32*(dx-dy)/1000)*box.width,
      box.y+(.5+16*(dx+dy)/560)*box.height)
    await waitText('#result',expected)
  }
  async function step(key,expected='已移动') {
    const response = page.waitForResponse(r=>r.url().endsWith('/sandbox-edit'))
    await page.keyboard.press(key)
    await response
    await waitText('#result',expected)
  }
  async function hold(key,x,y) {
    await page.keyboard.down(key)
    await at(x,y)
    await page.keyboard.up(key)
  }
  const getState = async ()=>(await fetch(url+'/sandbox-state')).json()

  await page.goto(url)
  await at(0,0)
  const initial = await getState()
  assert.deepEqual(initial,{width:128,height:128,chunk:16,x:0,y:0,revision:0,trees:[]})
  const startChunks = await canvas.getAttribute('data-chunk-origins')
  assert.ok(Number(await canvas.getAttribute('data-chunks'))<64)
  await page.screenshot({path:save+'/empty.png'})

  await click(0,0,'不能在玩家脚下种树')
  await click(-1,0,'已到草地边界')
  await click(1,0,'已放置小树')
  await click(1,0,'此格已有树')
  await page.keyboard.press('2')
  await click(0,2,'已放置大树')
  await step('ArrowRight','树干阻挡')
  await at(0,0)
  await step('ArrowDown')
  await at(0,1)
  await step('ArrowDown','树干阻挡')
  await at(0,1)
  await page.mouse.move(5,5)
  await page.screenshot({path:save+'/trees.png'})
  const planted = await getState()
  assert.deepEqual(planted.trees,[{x:0,y:2,kind:'large'},{x:1,y:0,kind:'small'}])

  await page.reload()
  await at(0,1)
  await waitText('#position','2 棵树')
  await stop()
  await start()
  assert.deepEqual(await getState(),planted)
  await page.reload()
  await at(0,1)
  await waitText('#position','2 棵树')
  await page.locator('[data-tool=remove]').click()
  await click(0,1,'已移除树木')
  await click(1,-1,'已移除树木')
  await waitText('#position','0 棵树')
  await step('ArrowUp')
  await at(0,0)

  await page.evaluate(()=>{
    const canvas = document.querySelector('canvas')
    window.sandboxPeakChunks = Number(canvas.dataset.chunks)
    new MutationObserver(()=>{
      window.sandboxPeakChunks = Math.max(window.sandboxPeakChunks,Number(canvas.dataset.chunks))
    }).observe(canvas,{attributes:true,attributeFilter:['data-chunks']})
  })
  const began = performance.now()
  await hold('d',127,0)
  await hold('s',127,127)
  const elapsed = (performance.now()-began)/1000
  const endChunks = await canvas.getAttribute('data-chunk-origins')
  const peakChunks = await page.evaluate(()=>window.sandboxPeakChunks)
  assert.notEqual(startChunks,endChunks)
  assert.ok(peakChunks>0 && peakChunks<64)
  assert.equal((await getState()).revision,planted.revision+257)
  await step('ArrowRight','已到草地边界')
  await page.reload()
  await at(127,127)
  await waitText('#position','0 棵树')
  await page.screenshot({path:save+'/opposite-corner.png'})
  assert.deepEqual(pageErrors,[])
  console.log(`254 browser steps in ${elapsed.toFixed(2)}s; peak ${peakChunks}/64 rendered chunks`)
  console.log(`Chunk origins: start ${startChunks}; end ${endChunks}`)
  console.log(`Screenshots: ${save}/{empty,trees,opposite-corner}.png`)
} finally {
  await browser?.close()
  await stop()
}
