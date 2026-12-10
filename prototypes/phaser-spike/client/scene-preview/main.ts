import Phaser from 'phaser'
import data from '../../assets/scene-preview/scenes.json'
import {key,load,pick,project,type Point} from './model.ts'
import {order} from './depth.ts'
import {actorPart,furniturePart,paintFloor,wallPart,type DrawPart} from './art.ts'

const viewport = [1000,520]
const anchor = viewport.map(n=>n/2)
const refreshButton = document.querySelector<HTMLButtonElement>('#refresh')!
const wallSelect = document.querySelector<HTMLSelectElement>('#wall')!
const cameraSelect = document.querySelector<HTMLSelectElement>('#camera')!
const title = document.querySelector('#title')!
const position = document.querySelector('#position')!
const picked = document.querySelector('#picked')!
const result = document.querySelector('#result')!
const maps = data.scenes.map(config=>load(config,data.objects))
interface Snapshot {
  scene: string
  position: Point
  facing: string
  generation: string
  revision: number
  writable: boolean
}

async function readState(): Promise<Snapshot> {
  const response = await fetch('/play/state', {cache:'no-store', signal:AbortSignal.timeout(5000)})
  if (!response.ok) throw Error('无法读取试玩存档')
  return response.json()
}

const keys: Record<string,Point> = {
  ArrowUp:[0,-1], w:[0,-1], ArrowDown:[0,1], s:[0,1],
  ArrowLeft:[-1,0], a:[-1,0], ArrowRight:[1,0], d:[1,0]
}
class Preview extends Phaser.Scene {
  private map = maps[0]
  private state?: Snapshot
  private pending = false
  private needsRefresh = true
  private staticParts: DrawPart[] = []
  private actor!: Phaser.GameObjects.Graphics
  private marker!: Phaser.GameObjects.Graphics
  private shadow!: Phaser.GameObjects.Graphics
  private center: Point = [0,0]
  private zoom = 1

  create() {
    this.game.canvas.tabIndex = 0
    refreshButton.addEventListener('click',()=>{
      this.game.canvas.focus({preventScroll:true})
      void this.refresh()
    })
    wallSelect.addEventListener('change',()=>{ if (this.state) this.drawActor() })
    cameraSelect.addEventListener('change',()=>{ if (this.state) this.applyCamera() })
    this.game.canvas.addEventListener('click',event=>{ if (this.state) this.selectCell(event) })
    window.addEventListener('keydown',event=>{
      if (event.target instanceof HTMLElement && event.target.closest('button,select,input')) return
      const delta = keys[event.key.length===1 ? event.key.toLowerCase() : event.key]
      if (!delta) return
      event.preventDefault()
      if (!event.repeat) void this.move(delta)
    })
    void this.refresh()
  }

  private async refresh() {
    if (this.pending) return
    this.pending = true
    try {
      const snapshot = await readState()
      this.render(snapshot)
      result.textContent = snapshot.writable ? '已读取确认位置' : '试玩存档不可用 · 只读起点'
    } catch {
      this.needsRefresh = true
      result.textContent = '无法读取试玩存档 · 请重新同步'
    } finally {
      this.pending = false
    }
  }

  private async move([dx,dy]: Point) {
    const previous = this.state
    if (!previous?.writable || this.pending || this.needsRefresh) return
    this.pending = true
    result.textContent = '正在保存'
    try {
      let reason = ''
      try {
        const response = await fetch('/play/move', {
          method:'POST', headers:{'Content-Type':'application/json'}, signal:AbortSignal.timeout(5000),
          body:JSON.stringify({dx,dy,generation:previous.generation,revision:previous.revision})
        })
        if (response.ok) {
          const snapshot: Snapshot = await response.json()
          this.render(snapshot)
          result.textContent = snapshot.scene === previous.scene ? '移动成功' : '已通过门'
          return
        }
        const failure = await response.json()
        if (response.status === 409 && ['场景边界','家具阻挡'].includes(failure.detail)) {
          result.textContent = '移动拒绝 · '+failure.detail
          return
        }
        if (response.status === 503 && failure.detail === '保存失败') reason = '保存失败 · '
      } catch {
        // A lost response can still represent a committed move. Read before accepting more input.
      }
      try {
        this.render(await readState())
        result.textContent = reason+'已同步确认位置'
      } catch {
        this.needsRefresh = true
        result.textContent = reason+'无法确认位置 · 请重新同步'
      }
    } finally {
      this.pending = false
    }
  }

  private render(snapshot: Snapshot) {
    const sceneChanged = this.state?.scene !== snapshot.scene
    this.state = snapshot
    this.needsRefresh = false
    if (sceneChanged) this.loadScene(snapshot.scene)
    this.drawActor()
  }

  private loadScene(scene: string) {
    this.children.removeAll(true)
    this.map = maps.find(m=>m.config.id===scene)!
    const {config} = this.map
    title.textContent = config.id+' · '+config.title
    picked.textContent = ''
    wallSelect.value = 'cut'
    cameraSelect.value = 'default'
    this.game.canvas.dataset.scene = config.id
    this.game.canvas.setAttribute('aria-label',config.title+'等距试玩')
    paintFloor(this.add.graphics().setDepth(-3),this.map,data.palette)
    this.marker = this.add.graphics().setDepth(-2)
    this.shadow = this.add.graphics().setDepth(-1)
    this.staticParts = this.map.edges.map(edge=>wallPart(this.add.graphics(),edge,this.map,data.palette,data.wall))
    this.staticParts.push(...this.map.parts.map(part=>furniturePart(this.add.graphics(),part,data.palette)))
    this.actor = this.add.graphics()
    this.applyCamera()
  }

  private applyCamera() {
    const {width,height} = this.map.config
    const [x,y] = project([(width-1)/2,(height-1)/2])
    this.zoom = cameraSelect.value==='zoom' ? 2 : 1
    this.center = this.zoom===2 ? [x+24,y+18] : [x,y-28]
    this.cameras.main.setZoom(this.zoom).centerOn(this.center[0],this.center[1])
  }

  private drawActor() {
    const {position:at,facing} = this.state!
    position.textContent = `位置 (${at.join(', ')}) · ${facing}`
    this.actor.clear()
    const actor = actorPart(this.actor,at,facing,data.palette)
    const [x,y] = project(at)
    this.shadow.clear().fillStyle(0x101013,.5).fillEllipse(x,y,21,9)
    const sorted = order([...this.staticParts,actor],`${this.map.config.id} 45° procedural-v1`)
    sorted.forEach((part,index)=>{
      part.model.setDepth(index)
      part.model.setVisible(!part.front || wallSelect.value!=='hidden')
      part.model.setAlpha(part.front && wallSelect.value==='transparent' ? .28 : 1)
    })
    this.game.canvas.dataset.objects = String(this.children.length)
    this.game.canvas.dataset.depth = sorted.map(part=>part.id+'/'+part.component).join(' ')
  }

  private selectCell(event: MouseEvent) {
    const p = pick(this.map,[event.clientX,event.clientY],this.game.canvas.getBoundingClientRect(),
      viewport,anchor,this.center,this.zoom)
    picked.textContent = p ? `选择 (${key(p)},0)` : '未选中地块'
    this.marker.clear()
    if (!p) return
    const [x,y] = project(p)
    this.marker.lineStyle(2,0xe1b66d,.9).strokePoints([
      {x,y:y-15},{x:x+30,y},{x,y:y+15},{x:x-30,y}
    ],true)
  }
}

new Phaser.Game({
  type: Phaser.CANVAS, parent:'view', width:viewport[0], height:viewport[1],
  backgroundColor:data.palette.background, pixelArt:true, roundPixels:true,
  audio:{noAudio:true}, scene:[Preview]
})
