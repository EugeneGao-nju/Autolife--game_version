import type Phaser from 'phaser'
import {edgeKey, key, project, vertex, type MapPreview, type Point} from './model.ts'
import type {Component} from './depth.ts'
import bookshelf from '../../assets/scene-preview/furniture/bookshelf.png'
import desk from '../../assets/scene-preview/furniture/desk.png'
import lampOff from '../../assets/scene-preview/furniture/lamp-off.png'
import lampOn from '../../assets/scene-preview/furniture/lamp-on.png'

export const furnitureTextures = {bookshelf,desk,lampOff,lampOn}

type Ink = Phaser.GameObjects.Graphics
// Use the same opaque geometry for drawing and mouse occlusion.
const hitPaths = new WeakMap<DrawPart['model'],Path2D[]>()
export function hits(part: DrawPart, context: CanvasRenderingContext2D, [x,y]: Point, lampOnly=false) {
  if (!part.model.visible) return false
  if (part.spriteHit) return part.spriteHit(x,y,lampOnly)
  return !lampOnly && hitPaths.get(part.model)?.some(path=>context.isPointInPath(path,x,y))
}
export type Palette = Record<string,string>
const color = (hex: string) => Number.parseInt(hex.slice(1),16)
const ink = (g: Ink, points: Point[], hex: string, alpha=1) => {
  const paths = hitPaths.get(g)
  if (paths && alpha===1) {
    const path = new Path2D()
    points.forEach(([x,y],index)=>index ? path.lineTo(x,y) : path.moveTo(x,y))
    path.closePath()
    paths.push(path)
  }
  g.fillStyle(color(hex),alpha)
  g.fillPoints(points.map(([x,y])=>({x,y})),true)
}
const box = (g: Ink,x: number,y: number,w: number,h: number,hex: string,alpha=1) => {
  g.fillStyle(color(hex),alpha)
  const paths = hitPaths.get(g)
  if (paths && alpha===1) {
    const path = new Path2D()
    path.rect(x,y,w,h)
    paths.push(path)
  }
  g.fillRect(x,y,w,h)
}
const move = ([x,y]: Point,dx: number,dy: number) => [x+dx,y+dy]
const diamond = ([x,y]: Point,w: number,h: number) => [[x,y-h],[x+w,y],[x,y+h],[x-w,y]]
const seam = (g: Ink,a: Point,b: Point,hex: string) => {
  g.lineStyle(1,color(hex))
  g.lineBetween(a[0],a[1],b[0],b[1])
}
export interface DrawPart extends Component {
  model: Ink | Phaser.GameObjects.Container
  spriteHit?: (x: number,y: number,lampOnly: boolean) => boolean
  setLampOn?: (on: boolean) => void
  front?: boolean
  sprite?: string
}

const outdoorPaving: Record<string,string[]> = {
  S007:['#5c5e4e','#616352','#565a4c','#666756','#777964','#474b40'],
  S012:['#555e5c','#596360','#515956','#606966','#737c76','#424c4b'],
}
const isOutdoor = ({id,floor}: MapPreview['config']) =>
  id in outdoorPaving || ['grass','path','forest','ruin'].includes(floor)

export function paintFloor(g: Ink,map: MapPreview,p: Palette) {
  const {config:c} = map
  const rugs = (c.decor ?? []).filter(item=>item.kind==='rug').map(item=>item.at)
  const rug = new Set([...(c.rug ?? []),...rugs].map(key))
  const accents = new Map((c.decor ?? []).map(item=>[key(item.at),item.kind]))
  const reserved = new Set(c.reserved?.map(item=>key(item.at)))
  const wood = c.floor==='wood'
  const natural: Record<string,string[]> = {
    grass:['#474d3b','#4d5340','#444b39','#505440','#68664b','#353d32'],
    path:['#585247','#62594a','#554f46','#5f584a','#756957','#464337'],
    forest:['#3a443c','#414b40','#3b463f','#454b3f','#58624c','#313a34'],
    ruin:['#50534d','#525852','#484f4c','#4c514c','#6f7161','#353e39'],
  }
  const ground = outdoorPaving[c.id] ?? natural[c.floor]
  const tones = ground ? ground.slice(0,4) : wood
    ? ['#5a4334','#604737','#654b3a','#584236']
    : ['#505862','#555d67','#4b535e','#535963']
  for (let y=0;y<c.height;y++) for (let x=0;x<c.width;x++) {
    const center = project([x,y])
    const [sx,sy] = center
    // Work in tile coordinates so every texture mark stays inside the diamond.
    const tile = (u: number,v: number): Point => [sx+32*(u-v),sy+16*(u+v-1)]
    const seed = (x*29+y*17+x*y*3)%23
    ink(g,diamond(center,32,16),tones[seed%tones.length])
    if (ground) {
      for (let i=0;i<12;i++) {
        const u = ((seed*3+i*11)%19)/24+.07
        const v = ((seed+i*7)%19)/24+.07
        const [px,py] = tile(u,v)
        box(g,Math.round(px),Math.round(py),2+i%2,1+i%3,ground[4+i%2])
      }
      seam(g,tile(0,1),tile(1,1),ground[5])
      seam(g,tile(1,0),tile(1,1),ground[5])
    } else if (wood) {
      for (const v of [.25,.5,.75]) {
        seam(g,tile(0,v),tile(1,v),'#3f3029')
        seam(g,tile(.04,v+.045),tile(.96,v+.045),'#775942')
      }
      for (let i=0;i<8;i++) {
        const u = ((seed*7+i*13)%18)/25+.06
        const v = ((seed+i*9)%22)/25+.06
        seam(g,tile(u,v),tile(u+.16,v),i%2 ? '#6f523e' : '#493629')
      }
    } else {
      const joint = seed%2 ? .375 : .625
      seam(g,tile(joint,0),tile(joint,1),'#363c44')
      seam(g,tile(joint+.035,.06),tile(joint+.035,.94),'#626a72')
      for (let i=0;i<9;i++) {
        const u = ((seed*3+i*11)%19)/24+.07
        const v = ((seed+i*7)%19)/24+.07
        const [px,py] = tile(u,v)
        box(g,Math.round(px),Math.round(py),2+i%2,1,i%2 ? '#626973' : '#454d56')
      }
    }
    if (!ground) {
      seam(g,tile(0,0),tile(1,0),wood ? '#785942' : '#6c747b')
      seam(g,tile(0,0),tile(0,1),wood ? '#71533d' : '#656d77')
      seam(g,tile(0,1),tile(1,1),wood ? '#3f3028' : '#383e46')
      seam(g,tile(1,0),tile(1,1),wood ? '#3f3028' : '#383e46')
    }
    if (rug.has(key([x,y]))) {
      const [a,b,d,e] = diamond(center,32,16)
      ink(g,[a,b,d,e], '#5a3c43')
      // Only outline the perimeter, so the six cells read as one woven rug.
      const edges: [number,number,Point,Point,Point,Point][] = [
        [0,-1,a,b,tile(.08,.10),tile(.92,.10)],
        [1,0,b,d,tile(.90,.08),tile(.90,.92)],
        [0,1,d,e,tile(.92,.90),tile(.08,.90)],
        [-1,0,e,a,tile(.10,.92),tile(.10,.08)]
      ]
      for (const [dx,dy,from,to,insetFrom,insetTo] of edges) {
        if (rug.has(key([x+dx,y+dy]))) continue
        seam(g,from,to,'#30242a')
        seam(g,insetFrom,insetTo,'#b18a60')
      }
      ink(g,diamond(center,13,6),'#77504d')
      ink(g,diamond(center,7,3),'#ab7d57')
      box(g,sx-1,sy-1,2,2,'#d0a576')
    }
    const id = key([x,y])
    const accent = accents.get(id)
    if (accent==='grass') {
      for (const [dx,dy] of [[-10,0],[2,-5],[9,4]]) {
        seam(g,[sx+dx,sy+dy],[sx+dx-2,sy+dy-5],'#868962')
        seam(g,[sx+dx,sy+dy],[sx+dx+3,sy+dy-4],'#646d51')
      }
    }
    if (accent==='gravel') {
      for (const [dx,dy] of [[-13,-1],[-4,4],[5,-5],[12,2]]) {
        ink(g,diamond([sx+dx,sy+dy],4,2),'#858177')
      }
    }
    if (accent==='light') {
      ink(g,diamond(center,24,11),'#c2a56b',.26)
      ink(g,diamond(center,12,6),'#d7ad67',.36)
      box(g,sx-2,sy-4,4,5,p.warm)
    }
    if (reserved.has(id)) {
      ink(g,diamond(center,24,11),'#37373b')
      seam(g,[sx-8,sy-3],[sx+8,sy+3],p.gold)
      seam(g,[sx-8,sy+3],[sx+8,sy-3],p.gold)
    }
    if (map.thresholds.has(id)) {
      ink(g,diamond(center,31,15),'#333940')
      ink(g,diamond([sx,sy-1],28,13),'#737982')
      ink(g,diamond([sx,sy-1],24,10),'#4b5159')
      seam(g,[sx-16,sy-1],[sx+16,sy-1],p.gold)
      ink(g,diamond([sx,sy-1],7,4),'#c0a471')
    }
  }
}

export function wallPart(g: Ink,edge: MapPreview['edges'][number],map: MapPreview,
  p: Palette,size: {height:number;cap:number;cut:number}): DrawPart {
  hitPaths.set(g,[])
  const {points,support,front,door} = edge
  const [a,b] = points.map(vertex)
  const [x,y] = [(a[0]+b[0])/2,(a[1]+b[1])/2]
  const openAir = isOutdoor(map.config)
  const height = openAir ? (front ? 5 : door ? 16 : 10) : front ? size.cut : size.height
  const inward = Math.sign(b[0]-a[0])*(front ? -1 : 1)
  const capX = -2*size.cap*inward
  const capY = front ? -size.cap : size.cap
  const face = (from: Point,to: Point,h: number,shade: string) =>
    ink(g,[from,to,move(to,0,-h),move(from,0,-h)],shade)
  const along = (t: number,dy=0) => [a[0]+(b[0]-a[0])*t,a[1]+(b[1]-a[1])*t+dy]
  const top = (q: Point) => move(q,0,-height)
  const cap = (from: Point,to: Point) => ink(g,[top(from),top(to),move(top(to),capX,capY),move(top(from),capX,capY)],p.stoneLight)
  if (door) {
    face(a,along(.125),height,p.stoneLight)
    face(along(.875),b,height,p.stone)
    cap(a,along(.125))
    cap(along(.875),b)
    seam(g,along(.125,-height),along(.125),p.gold)
    seam(g,along(.875,-height),along(.875),p.gold)
    seam(g,along(0,-3),along(.125,-3),'#a28155')
    seam(g,along(.875,-3),along(1,-3),'#a28155')
    seam(g,a,b,p.gold)
    if (!front && !openAir) {
      const arch = [along(0,-29),along(.125,-39),along(.25,-48),along(.5,-55),
        along(.75,-48),along(.875,-39),along(1,-29)]
      ink(g,[top(a),top(b),...arch.reverse()],p.stone)
      for (let i=1;i<arch.length;i++) {
        seam(g,arch[i-1],arch[i],p.gold)
        seam(g,move(arch[i-1],0,-3),move(arch[i],0,-3),'#707782')
      }
      box(g,x-1,y-60,2,2,'#c0a471',.95)
      cap(a,b)
    }
  } else {
    const lit = b[0]>a[0]
    face(a,b,height,lit ? '#4c535d' : '#404751')
    for (let row=0;row<height;row+=10) {
      seam(g,along(0,-row),along(1,-row),'#2c3239')
      if (row+5<height) {
        seam(g,along(.04,-row-2),along(.96,-row-2),lit ? '#606870' : '#525b65')
        seam(g,along(.18,-row-5),along(.32,-row-5),'#464d55')
        seam(g,along(.65,-row-7),along(.79,-row-7),'#353c45')
      }
      const at = row%20 ? .28 : .68
      seam(g,along(at,-row),along(at,-Math.min(row+10,height)),'#313840')
    }
    seam(g,along(0,-6),along(1,-6),'#64686b')
    cap(a,b)
    seam(g,top(a),top(b),'#7b7d7d')
    if (!front) {
      seam(g,along(0,3-height),along(1,3-height),'#707378')
      seam(g,along(0,6-height),along(1,6-height),'#343a42')
    }
    const edgeId = edgeKey(points)
    if (!front && map.config.reliefs?.some(e=>edgeKey(e)===edgeId)) {
      ink(g,diamond([x,y-34],9,14),'#4a4b4d')
      ink(g,diamond([x,y-34],6,10),'#37393e')
      ink(g,diamond([x,y-34],2,5),p.gold)
    }
    if (!front && map.config.wallLamps?.some(e=>edgeKey(e)===edgeId)) {
      ink(g,diamond([x,y-35],12,16),'#a18c61',.11)
      ink(g,diamond([x,y-35],8,12),'#b29762',.17)
      box(g,x-1,y-32,2,12,'#131517')
      box(g,x-5,y-32,10,2,'#141619')
      box(g,x-4,y-42,8,10,'#161719')
      box(g,x-2,y-40,4,6,p.gold)
      box(g,x-1,y-38,2,3,p.warm)
      ink(g,[[x-5,y-41],[x,y-46],[x+5,y-41]],'#161719')
    }
  }
  return {
    id:`wall-${edgeKey(points)}`,component:'face',at:support,support:[support],model:g,front,
    bounds:[Math.min(a[0],b[0])+Math.min(0,capX),a[1]-height+Math.min(0,capY),
      Math.max(a[0],b[0])+Math.max(0,capX),b[1]]
  }
}

function slab(g: Ink,x: number,y: number,w: number,h: number,thickness: number,colors: string[]) {
  const [a,b,c,d] = diamond([x,y],w,h)
  ink(g,[d,c,move(c,0,thickness),move(d,0,thickness)],colors[1])
  ink(g,[c,b,move(b,0,thickness),move(c,0,thickness)],colors[2])
  ink(g,[a,b,c,d],colors[0])
}

export function furniturePart(scene: Phaser.Scene,part: MapPreview['parts'][number],p: Palette,lampOn: boolean): DrawPart {
  const [x,y] = project(part.at)
  if (part.sprite==='quilt' || part.sprite==='pillow') {
    const g = scene.add.graphics()
    hitPaths.set(g,[])
    slab(g,x,y-12,31,15,6,[p.woodLight,p.wood,'#332721'])
    slab(g,x,y-19,30,14,8,['#77747a','#504852','#423b46'])
    if (part.sprite==='pillow') {
      slab(g,x-3,y-21,17,8,3,['#aca28b','#73695e','#5c5550'])
    } else {
      ink(g,diamond([x,y-18],23,10),'#5f555f')
      ink(g,diamond([x,y-18],12,6),'#81705b')
      ink(g,diamond([x,y-18],8,4),'#59505b')
    }
    return {...part,model:g,support:[part.at],bounds:[x-31,y-34,x+31,y+9]}
  }

  if (['wood','stone','plant','pillar'].includes(part.sprite)) {
    const g = scene.add.graphics()
    hitPaths.set(g,[])
    const [top,front,side] = part.sprite==='wood' ? ['#70533c','#46352b','#372a24']
      : part.sprite==='plant' ? ['#68734e','#424e38','#353d2f']
      : ['#797b74','#4e5354','#3b4144']
    const tall = part.sprite==='pillar' || part.sprite==='plant'
    slab(g,x,y-7,19,9,6,[front,side,'#25292b'])
    if (part.sprite==='plant') {
      box(g,x-3,y-26,6,20,'#46382b')
      for (const [dx,dy] of [[-8,-22],[7,-21],[0,-34]]) {
        slab(g,x+dx,y+dy,13,8,7,[top,front,side])
        ink(g,diamond([x+dx-1,y+dy-1],5,3),'#838464')
      }
    } else {
      const lift = tall ? 40 : 18
      slab(g,x,y-lift,tall ? 12 : 17,tall ? 6 : 8,lift-6,[top,front,side])
      if (tall) slab(g,x,y-lift-4,16,8,5,[top,front,side])
      seam(g,[x-8,y-lift+2],[x,y-lift+6],part.sprite==='wood' ? p.gold : '#929083')
    }
    return {...part,model:g,support:[part.at],bounds:[x-23,y-(tall ? 53 : 28),x+23,y+5]}
  }

  const isShelf = part.sprite==='books'
  const isLampDesk = part.sprite==='lampDesk'
  if (!isShelf && !isLampDesk && part.sprite!=='desk') throw Error(`Unknown preview artwork ${part.sprite}`)
  const model = scene.add.container(x,y)
  const image = scene.add.image(isShelf ? -32 : -36,isShelf ? -73 : -48,isShelf ? 'bookshelf' : 'desk')
    .setOrigin(0)
  model.add(image)

  const opaqueAt = (sprite: Phaser.GameObjects.Image,wx: number,wy: number) =>
    scene.textures.getPixelAlpha(Math.floor(wx-x-sprite.x),Math.floor(wy-y-sprite.y),sprite.texture.key)>0

  let lamp: Phaser.GameObjects.Image | undefined
  let setLampOn: DrawPart['setLampOn']
  if (isLampDesk) {
    const glow = scene.add.graphics()
    const lampImage = scene.add.image(-13,-62,'lampOff').setOrigin(0)
    lamp = lampImage
    model.add([glow,lampImage])
    setLampOn = on=>{
      lampImage.setTexture(on ? 'lampOn' : 'lampOff')
      glow.clear()
      if (on) {
        ink(glow,diamond([3,-25],23,10),p.warm,.25)
        ink(glow,diamond([5,-25],14,6),p.warm,.25)
      }
    }
    setLampOn(lampOn)
  } else if (!isShelf) {
    const paper = scene.add.graphics()
    ink(paper,[[-11,-26],[-1,-31],[11,-26],[1,-21]],'#a89b7b')
    seam(paper,[-7,-26],[1,-23],'#625449')
    model.add(paper)
  }

  return {
    ...part,model,support:[part.at],setLampOn,
    bounds:isShelf ? [x-28,y-68,x+28,y+10] : [x-31,y-67,x+31,y+9],
    spriteHit:(wx,wy,lampOnly)=>Boolean(lamp && opaqueAt(lamp,wx,wy)) || (!lampOnly && opaqueAt(image,wx,wy))
  }
}

export function actorPart(g: Ink,at: Point,facing: string,p: Palette): DrawPart {
  hitPaths.set(g,[])
  const [x,y] = project(at)
  box(g,x-5,y-8,4,8,'#25232a')
  box(g,x+2,y-8,4,8,'#25232a')
  ink(g,[[x-7,y-23],[x+5,y-24],[x+8,y-8],[x-9,y-8]],'#687279')
  box(g,x-7,y-21,3,11,'#89908a')
  box(g,x-4,y-32,9,10,'#bd9b7c')
  box(g,x-5,y-34,10,5,'#4a3b3d')
  const eye = ['+X','-Y'].includes(facing) ? x+3 : x-4
  box(g,eye,y-28,2,2,'#252229')
  box(g,x-5,y-18,11,2,p.gold)
  return {id:'player',component:'body',at,support:[at],model:g,bounds:[x-9,y-34,x+8,y]}
}
