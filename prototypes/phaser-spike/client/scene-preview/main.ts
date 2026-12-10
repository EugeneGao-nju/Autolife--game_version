import Phaser from 'phaser'
import data from '../../assets/scene-preview/scenes.json'
import {key,load,pick,project,studyProp,worldPointer,type Config,type MapPreview,type Point,type StudyProp} from './model.ts'
import {order} from './depth.ts'
import {actorPart,furniturePart,furnitureTextures,hits,paintFloor,wallPart,type DrawPart} from './art.ts'

const viewport = [1000,520]
const anchor = viewport.map(n=>n/2)
const refreshButton = document.querySelector<HTMLButtonElement>('#refresh')!
const wallSelect = document.querySelector<HTMLSelectElement>('#wall')!
const cameraSelect = document.querySelector<HTMLSelectElement>('#camera')!
const title = document.querySelector('#title')!
const position = document.querySelector('#position')!
const picked = document.querySelector('#picked')!
const result = document.querySelector('#result')!
const hint = document.querySelector('#interaction')!
const feedback = document.querySelector('#interaction-result')!
const shelf = document.querySelector<HTMLDialogElement>('#shelf')!
const closeShelf = document.querySelector<HTMLButtonElement>('#close-shelf')!
const propNames: Record<StudyProp,string> = {shelf:'查看书架',lamp:'切换台灯（临时灯效）'}
const exits = document.querySelector('#exits')!
const arrows = {'+X':'→','-X':'←','+Y':'↓','-Y':'↑'}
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
  private maps = new Map<string,MapPreview>()
  private map!: MapPreview
  private state?: Snapshot
  private pending = false
  private needsRefresh = true
  private staticParts: DrawPart[] = []
  private frontToBack: DrawPart[] = []
  private lampOn = true
  private actor!: Phaser.GameObjects.Graphics
  private marker!: Phaser.GameObjects.Graphics
  private shadow!: Phaser.GameObjects.Graphics
  private center: Point = [0,0]
  private zoom = 1

  preload() {
    for (const [key,url] of Object.entries(furnitureTextures)) this.load.image(key,url)
  }

  create() {
    this.game.canvas.tabIndex = 0
    refreshButton.addEventListener('click',()=>{
      this.game.canvas.focus({preventScroll:true})
      void this.refresh()
    })
    wallSelect.addEventListener('change',()=>{ if (this.state) this.drawActor() })
    cameraSelect.addEventListener('change',()=>{ if (this.state) this.applyCamera() })
    closeShelf.addEventListener('click',()=>shelf.close())
    shelf.addEventListener('close',()=>this.game.canvas.focus({preventScroll:true}))
    this.game.canvas.addEventListener('click',event=>{
      if (this.state && !shelf.open) this.selectCell(event)
    })
    window.addEventListener('keydown',event=>{
      if (shelf.open || event.defaultPrevented || event.altKey || event.ctrlKey || event.metaKey) return
      if (event.target instanceof HTMLElement && event.target.closest('button,select,input')) return
      const pressed = event.key.length===1 ? event.key.toLowerCase() : event.key
      if (pressed==='e') {
        event.preventDefault()
        if (!event.repeat) this.interact()
        return
      }
      const delta = keys[pressed]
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
      if (!this.maps.size) {
        const response = await fetch('/play/maps', {cache:'no-store', signal:AbortSignal.timeout(5000)})
        if (!response.ok) throw Error('无法读取场景')
        const {scenes}: {scenes: Config[]} = await response.json()
        this.maps = new Map(scenes.map(config=>[config.id,load(config,data.objects)]))
      }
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
    if (sceneChanged) this.loadScene(snapshot.scene)
    this.state = snapshot
    this.needsRefresh = false
    if (sceneChanged && !this.map.config.door) this.applyCamera()
    feedback.textContent = ''
    this.drawActor()
    this.updateHint()
  }

  private reachableProps() {
    return this.state && !this.needsRefresh ? this.map.propsInReach(this.state.position) : []
  }

  private updateHint() {
    const props = new Set(this.reachableProps().map(part=>studyProp(part.sprite)!))
    const [prop] = props
    hint.textContent = props.size > 1 ? '点击要互动的物件' : prop ? `E · ${propNames[prop]}` : ''
  }

  private interact(clicked?: DrawPart) {
    if (this.pending || this.needsRefresh || shelf.open || this.map.config.id!=='S001') return
    const near = this.reachableProps()
    const props = new Set(near.map(part=>studyProp(part.sprite)!))
    const prop = clicked ? studyProp(clicked.sprite ?? '') : props.values().next().value
    if (clicked && !near.some(part=>part.id===clicked.id && part.component===clicked.component) ||
        !clicked && !prop) {
      feedback.textContent = '请走到物件相邻的一格'
      return
    }
    if (!clicked && props.size > 1) {
      feedback.textContent = '附近有多个物件，请点击选择'
      return
    }
    if (prop==='shelf') {
      feedback.textContent = ''
      shelf.showModal()
      return
    }
    if (prop==='lamp') {
      this.lampOn = !this.lampOn
      this.staticParts.find(part=>part.sprite==='lampDesk')?.setLampOn?.(this.lampOn)
      feedback.textContent = `临时灯效 · ${this.lampOn ? '已点亮' : '已熄灭'}`
    }
  }

  private loadScene(scene: string) {
    const map = this.maps.get(scene)
    if (!map) throw Error('未登记场景')
    this.children.removeAll(true)
    this.map = map
    const {config} = this.map
    title.textContent = config.id+' · '+config.title
    picked.textContent = ''
    exits.replaceChildren()
    for (const portal of config.portals ?? []) {
      const line = document.createElement('li')
      line.textContent = `${this.maps.get(portal.target)?.config.title ?? portal.target} · (${portal.threshold.slice(0,2).join(', ')}) ${arrows[portal.outward]}`
      exits.append(line)
    }
    for (const marker of config.reserved ?? []) {
      const line = document.createElement('li')
      line.textContent = `${marker.label} · 封闭`
      line.className = 'sealed'
      exits.append(line)
    }
    wallSelect.value = 'cut'
    cameraSelect.value = 'default'
    this.game.canvas.dataset.scene = config.id
    this.game.canvas.setAttribute('aria-label',config.title+'等距试玩')
    paintFloor(this.add.graphics().setDepth(-3),this.map,data.palette)
    this.marker = this.add.graphics().setDepth(-2)
    this.shadow = this.add.graphics().setDepth(-1)
    this.staticParts = this.map.edges.map(edge=>wallPart(this.add.graphics(),edge,this.map,data.palette,data.wall))
    this.staticParts.push(...this.map.parts.map(part=>furniturePart(this,part,data.palette,this.lampOn)))
    this.actor = this.add.graphics()
    this.applyCamera()
  }

  private applyCamera() {
    const {width,height} = this.map.config
    const [x,y] = project([(width-1)/2,(height-1)/2])
    const expanded = !this.map.config.door
    const fit = expanded ? Math.min(1, 900/(32*(width+height)), 445/(16*(width+height)+64)) : 1
    this.zoom = cameraSelect.value==='zoom' ? 2 : fit
    this.center = this.zoom===2
      ? expanded && this.state ? project(this.state.position) : [x+24,y+18]
      : [x,y-28]
    this.cameras.main.setZoom(this.zoom).centerOn(this.center[0],this.center[1])
  }

  private drawActor() {
    const {position:at,facing} = this.state!
    if (!this.map.config.door && this.zoom===2) this.applyCamera()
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
    this.frontToBack = [...sorted].reverse()
    this.game.canvas.dataset.objects = String(this.children.length)
    this.game.canvas.dataset.depth = sorted.map(part=>part.id+'/'+part.component).join(' ')
  }

  private selectCell(event: MouseEvent) {
    const pointer = [event.clientX,event.clientY]
    const rect = this.game.canvas.getBoundingClientRect()
    const world = worldPointer(pointer,rect,viewport,anchor,this.center,this.zoom)
    if (world && event instanceof PointerEvent && event.pointerType==='mouse') {
      const context = this.game.canvas.getContext('2d')!
      const front = this.frontToBack.find(part=>hits(part,context,world))
      if (front?.sprite && studyProp(front.sprite) &&
          (front.sprite!=='lampDesk' || hits(front,context,world,true))) {
        this.interact(front)
        return
      }
    }
    const p = pick(this.map,pointer,rect,viewport,anchor,this.center,this.zoom)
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
