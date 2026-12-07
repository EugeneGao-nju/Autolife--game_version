import assert from 'node:assert/strict'
import {mkdir} from 'node:fs/promises'
import {fileURLToPath} from 'node:url'
import {chromium} from '../../client/node_modules/playwright/index.mjs'
import data from '../../assets/scene-preview/scenes.json' with {type:'json'}
import {load,key as cellKey} from '../../client/scene-preview/model.ts'

const base = process.env.PREVIEW_URL ?? 'http://127.0.0.1:4173'
const evidence = new URL('../../.work/scene-preview/',import.meta.url)
await mkdir(evidence,{recursive:true})
const browser = await chromium.launch({
  executablePath:process.env.CHROMIUM ?? '/usr/bin/chromium',
  args:['--no-sandbox']
})
const page = await browser.newPage({viewport:{width:1280,height:800},deviceScaleFactor:1})
const errors = []
page.on('pageerror',error=>errors.push(error.message))
page.on('console',message=>{
  if (['error','warning'].includes(message.type())) errors.push(message.text())
})
page.on('requestfailed',request=>errors.push(request.url()+' '+request.failure()?.errorText))
page.on('response',response=>{if (response.status()>=400) errors.push(response.url()+' '+response.status())})

const canvas = page.locator('canvas')
const output = id => page.locator('#'+id).textContent()
const key = k => page.keyboard.press(k)
const samePosition = async (x,y) => assert.match(await output('position'),new RegExp(`\\(${x}, ${y}, 0\\)`))
const screenshot = async name => {
  await page.evaluate(()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve))))
  await page.screenshot({path:fileURLToPath(new URL(name+'.png',evidence))})
}
async function go(scene,x,y) {
  await page.goto(base+'/?scene='+scene)
  await canvas.waitFor()
  await samePosition(x,y)
  await canvas.click({position:{x:4,y:4}})
}
async function keys(k,n) {
  for (let i=0;i<n;i++) await key(k)
}
async function controls(id,value) {
  await page.selectOption('#'+id,value)
  await page.locator('#'+id).evaluate(el=>el.blur())
}
async function assertRejected(direction,x,y,reason) {
  await key(direction)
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
try {
  await go('S001',6,8)
  const studyObjects = await canvas.getAttribute('data-objects')
  await page.locator('#reset').click()
  await screenshot('S001-study')
  await go('S001',6,8)
  await key('ArrowDown')
  await samePosition(6,9)
  await assertRejected('ArrowDown',6,9,'场景边界')
  await screenshot('S001-boundary-cut')
  await controls('wall','transparent')
  await assertRejected('ArrowDown',6,9,'场景边界')
  await screenshot('S001-boundary-transparent')
  await controls('wall','hidden')
  await assertRejected('ArrowDown',6,9,'场景边界')
  await screenshot('S001-boundary-hidden')
  console.log('PASS A02/A03/A10. Foreground cut, transparent and hidden all preserve the boundary.')

  await go('S001',6,8)
  await keys('ArrowLeft',4)
  await keys('ArrowUp',4)
  await assertRejected('ArrowUp',2,4,'家具阻挡')
  await screenshot('S001-desk-rejected')
  await key('ArrowLeft')
  await keys('ArrowUp',3)
  await assertRejected('ArrowUp',1,1,'家具阻挡')
  await go('S001',6,8)
  await keys('ArrowRight',2)
  await keys('ArrowUp',5)
  await assertRejected('ArrowUp',8,3,'家具阻挡')
  console.log('PASS A04–A06. Desk, bookshelf and rest furniture reject keyboard moves.')

  await go('S001',6,8)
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

  await go('S002',2,1)
  const corridorObjects = await canvas.getAttribute('data-objects')
  assert.equal(await canvas.getAttribute('data-scene'),'S002')
  await page.locator('#reset').click()
  await screenshot('S002-corridor')
  await go('S002',2,1)
  await key('ArrowUp')
  await samePosition(2,0)
  await assertRejected('ArrowUp',2,0,'场景边界')
  await keys('ArrowDown',13)
  await assertRejected('ArrowDown',2,13,'场景边界')
  await screenshot('S002-sealed-end')
  console.log('PASS A11. Direct URL, near threshold and sealed far end.')

  for (let i=0;i<3;i++) {
    await controls('scene','S001')
    await samePosition(6,8)
    assert.equal(await canvas.getAttribute('data-objects'),studyObjects)
    await key('ArrowDown')
    await samePosition(6,9)
    await page.locator('#reset').click()
    await samePosition(6,8)
    assert.equal(await canvas.getAttribute('data-objects'),studyObjects)
    await controls('scene','S002')
    await samePosition(2,1)
    assert.equal(await canvas.getAttribute('data-objects'),corridorObjects)
    assert.equal(await canvas.count(),1)
  }
  const walks = [['ArrowDown','ArrowUp',0,1],['ArrowUp','ArrowDown',0,-1],
    ['ArrowLeft','ArrowRight',-1,0],['ArrowRight','ArrowLeft',1,0]]
  for (const config of data.scenes) {
    await go(config.id,...config.spawn)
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
  assert.deepEqual(errors,[])
  console.log(`PASS A14/A15. ${await browser.version()}, 1280×800 DPR 1, object counts ${studyObjects}/${corridorObjects}, zero console or resource errors.`)
} finally {
  await browser.close()
}
