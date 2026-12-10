import type Phaser from 'phaser'
import {edgeKey, key, project, vertex, type MapPreview, type Point} from './model.ts'
import type {Component} from './depth.ts'

type Ink = Phaser.GameObjects.Graphics
// Use the same opaque geometry for drawing and mouse occlusion.
const hitPaths = new WeakMap<Ink,Path2D[]>()
const lampPaths = new WeakMap<Ink,Path2D[]>()
export function hits(part: DrawPart, context: CanvasRenderingContext2D, [x,y]: Point, lampOnly=false) {
  const paths = lampOnly ? lampPaths : hitPaths
  return part.model.visible && paths.get(part.model)?.some(path=>context.isPointInPath(path,x,y))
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
  model: Ink
  front?: boolean
  sprite?: string
}

export function paintFloor(g: Ink,map: MapPreview,p: Palette) {
  const {config:c} = map
  const rug = new Set(c.rug.map(key))
  const wood = c.floor==='wood'
  const tones = wood
    ? ['#5a4334','#604737','#654b3a','#584236']
    : ['#505862','#555d67','#4b535e','#535963']
  for (let y=0;y<c.height;y++) for (let x=0;x<c.width;x++) {
    const center = project([x,y])
    const [sx,sy] = center
    // Work in tile coordinates so every texture mark stays inside the diamond.
    const tile = (u: number,v: number): Point => [sx+32*(u-v),sy+16*(u+v-1)]
    const seed = (x*29+y*17+x*y*3)%23
    ink(g,diamond(center,32,16),tones[seed%tones.length])
    if (wood) {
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
    seam(g,tile(0,0),tile(1,0),wood ? '#785942' : '#6c747b')
    seam(g,tile(0,0),tile(0,1),wood ? '#71533d' : '#656d77')
    seam(g,tile(0,1),tile(1,1),wood ? '#3f3028' : '#383e46')
    seam(g,tile(1,0),tile(1,1),wood ? '#3f3028' : '#383e46')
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
    if (key([x,y])===key(c.threshold)) {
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
  const height = front ? size.cut : size.height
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
    if (!front) {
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
    if (!front && map.config.reliefs.some(e=>edgeKey(e)===edgeId)) {
      ink(g,diamond([x,y-34],9,14),'#4a4b4d')
      ink(g,diamond([x,y-34],6,10),'#37393e')
      ink(g,diamond([x,y-34],2,5),p.gold)
    }
    if (!front && map.config.wallLamps.some(e=>edgeKey(e)===edgeId)) {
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

export function furniturePart(g: Ink,part: MapPreview['parts'][number],p: Palette, lampOn=true): DrawPart {
  g.clear()
  hitPaths.set(g,[])
  const [x,y] = project(part.at)
  let height: number
  let halfWidth: number
  let bottom: number
  switch (part.sprite) {
    case 'books': {
      halfWidth = 28
      height = 68
      bottom = 10
      slab(g,x,y-50,28,12,53,[p.woodLight,'#3b2c26','#352925'])
      // Vertical books run along the shelf's projected front face.
      for (let row=0;row<3;row++) {
        const base = y-44+row*16
        for (let col=0;col<7;col++) {
          const bx = x-25+col*4
          const by = base+col*1.7
          const tone = ['#746351','#5e413c','#535b55','#8b704b','#473c46'][(col+row*2)%5]
          box(g,bx,Math.round(by),3,10+(col%3),tone)
          box(g,bx,Math.round(by)+6,2,1,p.gold)
        }
        seam(g,[x-27,base+12],[x,base+24],p.woodLight)
      }
      seam(g,[x-27,y-49],[x,y-37],p.gold)
      box(g,x-28,y-50,2,50,'#544033')
      box(g,x-1,y-38,2,48,'#654b37')
      break
    }
    case 'desk':
    case 'lampDesk': {
      halfWidth = 31
      height = 67
      bottom = 9
      box(g,x-25,y-22,4,24,p.wood)
      box(g,x+21,y-20,4,21,'#342721')
      box(g,x-2,y-13,5,21,p.woodLight)
      slab(g,x,y-25,31,14,7,[p.woodLight,p.wood,'#3e2d25'])
      seam(g,[x-29,y-25],[x,y-12],p.gold)
      if (part.sprite==='lampDesk') {
        if (lampOn) {
          ink(g,diamond([x+3,y-25],23,10),p.warm,.25)
          ink(g,diamond([x+5,y-25],14,6),p.warm,.25)
        }
        const paths = hitPaths.get(g)!
        const lampStart = paths.length
        box(g,x+2,y-47,3,20,p.gold)
        ink(g,diamond([x+3,y-26],7,4),p.gold)
        ink(g,[[x-10,y-45],[x-4,y-57],[x+8,y-57],[x+15,y-45]],'#a47446')
        box(g,x-8,y-45,21,2,lampOn ? p.warm : p.wood)
        box(g,x-4,y-56,11,2,lampOn ? '#d4ab6f' : p.gold)
        lampPaths.set(g,paths.slice(lampStart))
      } else {
        ink(g,[[x-11,y-26],[x-1,y-31],[x+11,y-26],[x+1,y-21]],'#a89b7b')
        seam(g,[x-7,y-26],[x+1,y-23],'#625449')
      }
      break
    }
    case 'quilt':
    case 'pillow': {
      halfWidth = 31
      height = 34
      bottom = 9
      slab(g,x,y-12,31,15,6,[p.woodLight,p.wood,'#332721'])
      slab(g,x,y-19,30,14,8,['#77747a','#504852','#423b46'])
      if (part.sprite==='pillow') {
        slab(g,x-3,y-21,17,8,3,['#aca28b','#73695e','#5c5550'])
      } else {
        ink(g,diamond([x,y-18],23,10),'#5f555f')
        ink(g,diamond([x,y-18],12,6),'#81705b')
        ink(g,diamond([x,y-18],8,4),'#59505b')
      }
      break
    }
    default: throw Error(`Unknown preview artwork ${part.sprite}`)
  }
  return {...part,model:g,support:[part.at],bounds:[x-halfWidth,y-height,x+halfWidth,y+bottom]}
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
