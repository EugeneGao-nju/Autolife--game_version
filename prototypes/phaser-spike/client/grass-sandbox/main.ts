import {key,project,roundedAxis,worldPointer,type Point} from '../scene-preview/model.ts'
import {paintChunk,visibleChunks,type Chunk} from './ground.ts'
import {drawTree,type Tree,type TreeKind} from './trees.ts'

interface Snapshot {
  width: number; height: number; chunk: number
  x: number; y: number; revision: number; trees: Tree[]
}
type Tool = TreeKind | 'remove'
const canvas = document.querySelector('canvas')!
const ctx = canvas.getContext('2d')!
const position = document.querySelector('#position')!
const chunkCount = document.querySelector('#chunks')!
const result = document.querySelector('#result')!
const buttons = document.querySelectorAll<HTMLButtonElement>('[data-tool]')
const viewport = [canvas.width,canvas.height]
const anchor = [canvas.width/2,canvas.height/2]
const steps = new Map<string,Point>([
  ['arrowup',[0,-1]],['w',[0,-1]],['arrowdown',[0,1]],['s',[0,1]],
  ['arrowleft',[-1,0]],['a',[-1,0]],['arrowright',[1,0]],['d',[1,0]],
])
const chunks = new Map<string,Chunk>()
let state: Snapshot | undefined
let tool: Tool = 'small'
let hover: Point | undefined
let busy = false
let held: string | undefined
let repeat: number | undefined

function paint() {
  if (!state) return
  const {width,height,chunk,x,y,trees} = state
  const [cx,cy] = project([x,y])
  const left = cx-anchor[0], top = cy-anchor[1]
  const right = left + viewport[0], bottom = top + viewport[1]
  const visible = visibleChunks(left,top,right,bottom,width,height,chunk)
  const keys = new Set(visible.map(key))
  for (const id of chunks.keys()) if (!keys.has(id)) chunks.delete(id)
  ctx.fillStyle = '#202620'
  ctx.fillRect(0,0,canvas.width,canvas.height)
  for (const at of visible) {
    const id = key(at)
    let grass = chunks.get(id)
    if (!grass) {
      grass = paintChunk(at[0],at[1],chunk)
      chunks.set(id,grass)
    }
    ctx.drawImage(grass.image,grass.left-left,grass.top-top)
  }
  if (hover && hover[0]>=0 && hover[0]<width && hover[1]>=0 && hover[1]<height) {
    const [px,py] = project(hover)
    ctx.strokeStyle = '#d6b17d'
    ctx.beginPath()
    ctx.moveTo(px-left,py-top-15)
    ctx.lineTo(px-left+30,py-top)
    ctx.lineTo(px-left,py-top+15)
    ctx.lineTo(px-left-30,py-top)
    ctx.closePath()
    ctx.stroke()
  }

  // The trunk is the only support cell. Sort by projected foot position so nearer crowns occlude.
  const actors = [{x,y,kind:null},...trees].sort((a,b)=>a.x+a.y-b.x-b.y || a.x-b.x)
  for (const actor of actors) {
    const [px,py] = project([actor.x,actor.y])
    if (px+36<left || px-36>right || py+9<top || py-83>bottom) continue
    if (actor.kind) drawTree(ctx,px-left,py-top,actor.kind)
    else {
      ctx.fillStyle = '#262921'
      ctx.fillRect(anchor[0]-8,anchor[1]-2,16,5)
      ctx.fillStyle = '#34312e'
      ctx.fillRect(anchor[0]-5,anchor[1]-16,10,16)
      ctx.fillStyle = '#ad895e'
      ctx.fillRect(anchor[0]-4,anchor[1]-22,8,8)
      ctx.fillStyle = '#d2b17d'
      ctx.fillRect(anchor[0],anchor[1]-21,3,5)
    }
  }
  position.textContent = `${width} × ${height} · 位置 (${x}, ${y}, 0) · ${trees.length} 棵树`
  chunkCount.textContent = `绘制分块 ${chunks.size} / ${width*height/(chunk*chunk)}`
  canvas.dataset.chunks = String(chunks.size)
  canvas.dataset.chunkOrigins = [...chunks.keys()].join(' ')
}

function setTool(selected: Tool) {
  tool = selected
  buttons.forEach(button=>button.setAttribute('aria-pressed',String(button.dataset.tool===tool)))
}

async function sync() {
  const response = await fetch('/sandbox-state',{cache:'no-store',signal:AbortSignal.timeout(5000)})
  if (!response.ok) throw Error('无法读取实验存档')
  state = await response.json()
  paint()
}

async function reload() {
  if (busy) return
  busy = true
  try {
    await sync()
    result.textContent = '已读取实验存档'
  } catch {
    result.textContent = '无法读取实验存档，请重新同步'
  } finally {
    busy = false
  }
}

async function edit(action: Tool | 'move',x: number,y: number) {
  if (busy || !state) return false
  busy = true
  try {
    const response = await fetch('/sandbox-edit',{
      method:'POST',headers:{'Content-Type':'application/json'},signal:AbortSignal.timeout(5000),
      body:JSON.stringify({tool:action,x,y,revision:state.revision}),
    })
    const body = await response.json()
    if (!response.ok) {
      if (response.status===409 && body.detail==='存档已有变动，请重试') await sync()
      result.textContent = typeof body.detail==='string' ? body.detail : '编辑未保存'
      return false
    }
    state = body
    paint()
    result.textContent = {move:'已移动',small:'已放置小树',large:'已放置大树',remove:'已移除树木'}[action]
    return true
  } catch {
    state = undefined
    result.textContent = '连接中断，请重新同步'
    return false
  } finally {
    busy = false
  }
}

async function walk(pressed: string) {
  const delta = steps.get(pressed)
  if (!state || !delta || pressed!==held) return
  if (busy) {
    repeat = window.setTimeout(()=>void walk(pressed),55)
    return
  }
  const moved = await edit('move',state.x+delta[0],state.y+delta[1])
  if (moved && pressed===held) repeat = window.setTimeout(()=>void walk(pressed),55)
}

function stopWalking() {
  held = undefined
  window.clearTimeout(repeat)
}

function pointAt(event: MouseEvent) {
  if (!state) return
  const point = worldPointer([event.clientX,event.clientY],canvas.getBoundingClientRect(),
    viewport,anchor,project([state.x,state.y]),1)
  if (!point) return
  return [roundedAxis(point[0]/64+point[1]/32),roundedAxis(-point[0]/64+point[1]/32)]
}

buttons.forEach(button=>button.addEventListener('click',()=>{
  setTool(button.dataset.tool as Tool)
  canvas.focus()
}))
document.querySelector('#reload')!.addEventListener('click',()=>{
  canvas.focus()
  void reload()
})
canvas.addEventListener('pointermove',event=>{
  hover = pointAt(event)
  paint()
})
canvas.addEventListener('pointerleave',()=>{
  hover = undefined
  paint()
})
canvas.addEventListener('click',event=>{
  canvas.focus()
  const point = pointAt(event)
  if (point) void edit(tool,point[0],point[1])
})
window.addEventListener('keydown',event=>{
  if (event.altKey || event.ctrlKey || event.metaKey || event.target instanceof HTMLButtonElement) return
  const pressed = event.key.toLowerCase()
  const selected = ({'1':'small','2':'large','3':'remove'} as Record<string,Tool>)[pressed]
  if (selected) setTool(selected)
  if (!steps.has(pressed)) return
  event.preventDefault()
  if (event.repeat) return
  stopWalking()
  held = pressed
  void walk(pressed)
})
window.addEventListener('keyup',event=>{
  if (event.key.toLowerCase()===held) stopWalking()
})
window.addEventListener('blur',stopWalking)
void reload()
