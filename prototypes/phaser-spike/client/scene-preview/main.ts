import Phaser from 'phaser'
import data from '../../assets/scene-preview/scenes.json'
import {key,load,pick,project,start,type Point} from './model.ts'
import {order} from './depth.ts'
import {actorPart,furniturePart,paintFloor,wallPart,type DrawPart} from './art.ts'

const viewport = [1000,520]
const anchor = viewport.map(n=>n/2)
const sceneSelect = document.querySelector<HTMLSelectElement>('#scene')!
const wallSelect = document.querySelector<HTMLSelectElement>('#wall')!
const cameraSelect = document.querySelector<HTMLSelectElement>('#camera')!
const title = document.querySelector('#title')!
const position = document.querySelector('#position')!
const picked = document.querySelector('#picked')!
const result = document.querySelector('#result')!
const maps = data.scenes.map(config=>load(config,data.objects))
const requested = new URL(location.href).searchParams.get('scene')
for (const {config} of maps) sceneSelect.add(new Option(config.id+' · '+config.title,config.id))
sceneSelect.value = maps.find(m=>m.config.id===requested)?.config.id ?? maps[0].config.id

const keys: Record<string,Point> = {
  ArrowUp:[0,-1], w:[0,-1], ArrowDown:[0,1], s:[0,1],
  ArrowLeft:[-1,0], a:[-1,0], ArrowRight:[1,0], d:[1,0]
}
class Preview extends Phaser.Scene {
  private map = maps[0]
  private state = start(this.map)
  private staticParts: DrawPart[] = []
  private actor!: Phaser.GameObjects.Graphics
  private marker!: Phaser.GameObjects.Graphics
  private shadow!: Phaser.GameObjects.Graphics
  private center: Point = [0,0]
  private zoom = 1

  create() {
    this.loadSelected()
    this.game.canvas.tabIndex = 0
    const reload = () => {
      this.loadSelected()
      this.game.canvas.focus({preventScroll:true})
    }
    sceneSelect.addEventListener('change',reload)
    document.querySelector('#reset')!.addEventListener('click',reload)
    wallSelect.addEventListener('change',()=>this.drawActor())
    cameraSelect.addEventListener('change',()=>this.applyCamera())
    this.game.canvas.addEventListener('click',event=>this.selectCell(event))
    window.addEventListener('keydown',event=>{
      if (event.target instanceof HTMLElement && event.target.closest('button,select,input')) return
      const delta = keys[event.key.length===1 ? event.key.toLowerCase() : event.key]
      if (!delta) return
      event.preventDefault()
      const [x,y] = this.state.position
      const reason = this.state.step([x+delta[0],y+delta[1],0])
      result.textContent = reason ? '移动拒绝 · '+reason : '移动成功'
      if (!reason) this.drawActor()
    })
  }

  private loadSelected() {
    this.children.removeAll(true)
    this.map = maps.find(m=>m.config.id===sceneSelect.value)!
    this.state = start(this.map)
    const {config} = this.map
    const url = new URL(location.href)
    url.searchParams.set('scene',config.id)
    history.replaceState(null,'',url)
    title.textContent = config.id+' · '+config.title
    result.textContent = '合成状态已重置'
    picked.textContent = ''
    wallSelect.value = 'cut'
    cameraSelect.value = 'default'
    this.game.canvas.dataset.scene = config.id
    this.game.canvas.setAttribute('aria-label',config.title+'等距预览')
    paintFloor(this.add.graphics().setDepth(-3),this.map,data.palette)
    this.marker = this.add.graphics().setDepth(-2)
    this.shadow = this.add.graphics().setDepth(-1)
    this.staticParts = this.map.edges.map(edge=>wallPart(this.add.graphics(),edge,this.map,data.palette,data.wall))
    this.staticParts.push(...this.map.parts.map(part=>furniturePart(this.add.graphics(),part,data.palette)))
    this.actor = this.add.graphics()
    this.applyCamera()
    this.drawActor()
  }

  private applyCamera() {
    const {width,height} = this.map.config
    const [x,y] = project([(width-1)/2,(height-1)/2])
    this.zoom = cameraSelect.value==='zoom' ? 2 : 1
    this.center = this.zoom===2 ? [x+24,y+18] : [x,y-28]
    this.cameras.main.setZoom(this.zoom).centerOn(this.center[0],this.center[1])
  }

  private drawActor() {
    const at = this.state.position
    position.textContent = `位置 (${at.join(', ')}) · ${this.state.facing}`
    this.actor.clear()
    const actor = actorPart(this.actor,at,this.state.facing,data.palette)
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
