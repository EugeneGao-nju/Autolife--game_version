export type Point = number[]
export interface Furniture {
  id: string
  object: string
  anchor: Point
  rotation: number
}
export interface Definition {
  footprint: Point[]
  blocked: Point[]
  parts: { at: Point; sprite: string }[]
}
export const outward = {'+X':[1,0],'-X':[-1,0],'+Y':[0,1],'-Y':[0,-1]} as const
export interface Portal {
  target: string
  threshold: Point
  outward: keyof typeof outward
  landing: Point
}
export interface Config {
  id: string
  title: string
  width: number
  height: number
  floor: string
  spawn: Point
  facing: string
  reservedSpawn?: Point
  threshold?: Point
  door?: Point[]
  portals?: Portal[]
  reserved?: {at: Point; label: string}[]
  obstacles?: {at: Point; kind: string}[]
  decor?: {at: Point; kind: string}[]
  futureEnd?: Point
  futureArrival?: {scene: string; position: Point}
  furniture?: Furniture[]
  wallLamps?: Point[][]
  reliefs?: Point[][]
  rug?: Point[]
}
export type RenderConfig = Omit<Config,'portals'> & {portals?: Pick<Portal,'threshold'|'outward'>[]}
const int = (v: number) => Number.isInteger(v) && v >= -2147483648 && v <= 2147483647
export const key = ([x,y]: Point) => `${x},${y}`
export const project = ([x,y,z=0]: Point) => [32*(x-y),16*(x+y)-32*z]
export const vertex = ([x,y]: Point) => project([x-.5,y-.5])
export const directions = [[1,0],[-1,0],[0,1],[0,-1]]
const pair = (p: Point) => p.length === 2 && p.every(int)
const cell = (p: Point) => p.length === 3 && p.every(int) && p[2] === 0
export type StudyProp = 'shelf' | 'lamp'
export const studyProp = (sprite: string): StudyProp | undefined =>
  sprite === 'books' ? 'shelf' : sprite === 'lampDesk' ? 'lamp' : undefined

const add = ([x,y]: Point,[dx,dy]: Point) => [x+dx,y+dy,0]
export function rotate([x,y]: Point, degrees: number): Point {
  switch (degrees) {
    case 0: return [x,y]
    case 90: return [-y,x]
    case 180: return [-x,-y]
    case 270: return [y,-x]
    default: throw Error('Unsupported rotation')
  }
}
export const edgeKey = ([a,b]: Point[]) =>
  (a[0]<b[0] || (a[0]===b[0] && a[1]<b[1]) ? [a,b] : [b,a]).map(key).join('|')

export function sharedEdge([x,y]: Point,[nx,ny]: Point) {
  if (x !== nx) {
    const i = Math.max(x,nx)
    return edgeKey([[i,y],[i,y+1]])
  }
  const j = Math.max(y,ny)
  return edgeKey([[x,j],[x+1,j]])
}
export function load(config: RenderConfig, definitions: Record<string,Definition>) {
  const {width:w,height:h} = config
  if (!int(w) || !int(h) || w<1 || h<1 || w*h>4096) throw Error('Invalid preview dimensions')
  const inside = (p: Point) => cell(p) && p[0]>=0 && p[0]<w && p[1]>=0 && p[1]<h
  const edges: {points: Point[]; support: Point; front: boolean; door: boolean}[] = []
  const doorIds = new Set<string>()
  const thresholds = new Set<string>()
  if (config.door && config.threshold && !config.portals) {
    doorIds.add(edgeKey(config.door))
    thresholds.add(key(config.threshold))
  }
  for (const {threshold,outward: direction} of config.portals ?? []) {
    const [dx,dy] = outward[direction]
    const next = add(threshold,[dx,dy])
    if (!inside(threshold) || inside(next)) throw Error('Invalid threshold or door')
    doorIds.add(sharedEdge(threshold,next))
    thresholds.add(key(threshold))
  }
  function boundary(points: Point[], support: Point, front: boolean) {
    edges.push({points,support,front,door:doorIds.has(edgeKey(points))})
  }
  for (let x=0;x<w;x++) {
    boundary([[x,0],[x+1,0]],[x,-1],false)
    boundary([[x,h],[x+1,h]],[x,h],true)
  }
  for (let y=0;y<h;y++) {
    boundary([[0,y],[0,y+1]],[-1,y],false)
    boundary([[w,y],[w,y+1]],[w,y],true)
  }
  if (config.door && config.threshold && !config.portals) {
    const threshold = config.threshold
    const door = edges.find(edge=>edge.door)
    if (!inside(threshold) || !door || sharedEdge(threshold,door.support)!==edgeKey(door.points) ||
        Math.abs(threshold[0]-door.support[0])+Math.abs(threshold[1]-door.support[1])!==1) {
      throw Error('Invalid threshold or door')
    }
  }
  const blockedEdges = new Set(edges.filter(edge=>!edge.door).map(edge=>edgeKey(edge.points)))
  const occupied = new Set<string>()
  const blocked = new Set<string>()
  const ids = new Set<string>()
  const parts = (config.furniture ?? []).flatMap(item=>{
    const def = definitions[item.object]
    if (!def || ids.has(item.id) || !pair(item.anchor) || item.rotation!==0) throw Error('Invalid furniture definition or artwork angle')
    ids.add(item.id)
    const world = (p: Point) => add(item.anchor,rotate(p,item.rotation))
    const local = new Set(def.footprint.map(key))
    if (!local.has('0,0') || def.footprint.length!==local.size ||
        !def.footprint.every(pair) || !def.blocked.every(p=>pair(p)&&local.has(key(p)))) {
      throw Error('Invalid footprint or blocked cells')
    }
    for (const offset of def.footprint) {
      const p = world(offset)
      if (!inside(p) || occupied.has(key(p)) || thresholds.has(key(p))) {
        throw Error('Invalid or overlapping furniture footprint')
      }
      occupied.add(key(p))
    }
    for (const p of def.blocked) blocked.add(key(world(p)))
    return def.parts.map((part,index)=>{
      if (!pair(part.at) || !local.has(key(part.at))) throw Error('Invalid render support cell')
      return {id:item.id, component:String(index), at:world(part.at), sprite:part.sprite}
    })
  })
  for (const {at,kind} of config.obstacles ?? []) {
    if (!inside(at) || occupied.has(key(at)) || thresholds.has(key(at))) throw Error('Invalid obstacle')
    occupied.add(key(at))
    blocked.add(key(at))
    parts.push({id:'obstacle-'+key(at),component:'0',at,sprite:kind})
  }
  const spawns = [config.spawn,...(config.reservedSpawn ? [config.reservedSpawn] : [])]
  if (new Set(spawns.map(key)).size !== spawns.length ||
      spawns.some(p=>!inside(p)||occupied.has(key(p))||thresholds.has(key(p))) ||
      !['+X','-X','+Y','-Y'].includes(config.facing)) throw Error('Invalid spawn')
  function rejection(from: Point,to: Point) {
    if (!cell(from) || !cell(to) || Math.abs(from[0]-to[0])+Math.abs(from[1]-to[1])!==1) return '只允许四向整数单步'
    if (!inside(from) || !inside(to)) return '场景边界'
    if (blocked.has(key(from)) || blocked.has(key(to))) return '家具阻挡'
    if (blockedEdges.has(sharedEdge(from,to))) return '墙体阻挡'
    return null
  }
  function propsInReach(from: Point) {
    if (config.id !== 'S001' || !inside(from) || blocked.has(key(from))) return []
    const adjacent = new Set(directions.map(d=>add(from,d))
      .filter(to=>inside(to) && !blockedEdges.has(sharedEdge(from,to))).map(key))
    return parts.filter(part=>studyProp(part.sprite) && adjacent.has(key(part.at)))
  }
  return {config, inside, edges, occupied, parts, rejection, propsInReach, thresholds}
}
export type MapPreview = ReturnType<typeof load>
export function reachable(map: MapPreview, spawn: Point) {
  const queue = [spawn]
  const seen = new Set([key(spawn)])
  for (const p of queue) {
    for (const d of directions) {
      const next = add(p,d)
      if (!seen.has(key(next)) && !map.rejection(p,next)) {
        queue.push(next)
        seen.add(key(next))
      }
    }
  }
  return seen
}
export function start(map: MapPreview) {
  let position = [...map.config.spawn]
  let facing = map.config.facing
  return {
    get position() { return [...position] },
    get facing() { return facing },
    step(to: Point) {
      const reason = map.rejection(position,to)
      if (reason) return reason
      const dx = to[0]-position[0]
      const dy = to[1]-position[1]
      facing = dx ? (dx>0 ? '+X' : '-X') : (dy>0 ? '+Y' : '-Y')
      position = to.map(n=>n===0 ? 0 : n)
      return null
    }
  }
}

export function roundedAxis(t: number) {
  if (!Number.isFinite(t) || t< -2147483648.5 || t>=2147483647.5) return NaN
  const floor = Math.floor(t)
  return t>=floor+.5 ? floor+1 : floor
}
export function worldPointer(pointer: Point, rect: {left:number;top:number;width:number;height:number},
  viewport: Point, anchor: Point, center: Point, zoom: number) {
  const [dx,dy] = [pointer[0]-rect.left,pointer[1]-rect.top]
  if (![rect.width,rect.height,...viewport,zoom].every(n=>Number.isFinite(n)&&n>0) ||
      !(dx>=0 && dy>=0 && dx<rect.width && dy<rect.height)) return null
  return [
    center[0]+(dx*viewport[0]/rect.width-anchor[0])/zoom,
    center[1]+(dy*viewport[1]/rect.height-anchor[1])/zoom
  ]
}
export function pick(map: MapPreview, pointer: Point, rect: {left:number;top:number;width:number;height:number},
  viewport: Point, anchor: Point, center: Point, zoom: number) {
  const world = worldPointer(pointer,rect,viewport,anchor,center,zoom)
  if (!world) return null
  const [sx,sy] = world
  const u = sx/32
  const v = sy/16
  const p = [roundedAxis((u+v)/2),roundedAxis((v-u)/2),0]
  return map.inside(p) ? p : null
}
