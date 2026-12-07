import { project, type Point } from './model.ts'

export interface Component {
  id: string
  component: string
  at: Point
  support: Point[]
  // Conservative non-transparent bounds in projected world pixels.
  bounds: [number,number,number,number]
  after?: string[]
}
const identity = (part: Component) => `${part.id}/${part.component}`
const encoder = new TextEncoder()
function bytes(a: string,b: string) {
  const x = encoder.encode(a)
  const y = encoder.encode(b)
  for (let i=0;i<Math.min(x.length,y.length);i++) if (x[i]!==y[i]) return x[i]-y[i]
  return x.length-y.length
}

export function order<T extends Component>(parts: T[], context: string): T[] {
  const indegree = parts.map(()=>0)
  const outgoing = parts.map(()=>new Set<number>())
  const anchors = parts.map(part=>project(part.at))
  const ids = parts.map(identity)
  if (new Set(ids).size!==ids.length) throw Error(`${context}: duplicate components`)
  function link(i: number,j: number) {
    if (outgoing[i].has(j)) return
    outgoing[i].add(j)
    indegree[j]++
  }
  const ranges = parts.map(({support})=>[0,1].map(axis=>{
    const coordinates = support.map(p=>p[axis])
    return [Math.min(...coordinates),Math.max(...coordinates)]
  }))
  const behind = (i: number,j: number) => ranges[i].some(([,max],axis)=>max<ranges[j][axis][0])
  for (const [i,a] of parts.entries()) {
    for (const prerequisite of a.after ?? []) {
      const j = ids.indexOf(`${a.id}/${prerequisite}`)
      if (j<0 || j===i) throw Error(`${context}: invalid dependency ${ids[i]} / ${prerequisite}`)
      link(j,i)
    }
    for (let j=i+1;j<parts.length;j++) {
      const b = parts[j]
      if (a.bounds[2]<=b.bounds[0] || b.bounds[2]<=a.bounds[0] ||
          a.bounds[3]<=b.bounds[1] || b.bounds[3]<=a.bounds[1]) continue
      const ab = behind(i,j)
      const ba = behind(j,i)
      if (ab!==ba) link(ab ? i : j,ab ? j : i)
      else if ((a.support.length!==1 || b.support.length!==1) &&
          !(a.id===b.id && (a.after?.includes(b.component) || b.after?.includes(a.component)))) {
        throw Error(`${context}: ambiguous depth for ${ids[i]} and ${ids[j]}`)
      }
    }
  }
  const stable = parts.map((_,i)=>i).sort((i,j)=>
    anchors[i][1]-anchors[j][1] || anchors[i][0]-anchors[j][0] ||
    bytes(parts[i].id,parts[j].id) || bytes(parts[i].component,parts[j].component))
  const result: T[] = []
  while (result.length<parts.length) {
    const index = stable.find(i=>indegree[i]===0)
    if (index===undefined) {
      const remaining = stable.filter(i=>indegree[i]>0)
      const details = remaining.map(i=>({
        component:ids[i],at:parts[i].at,
        before:[...outgoing[i]].filter(j=>indegree[j]>0).map(j=>ids[j])
      }))
      throw Error(`${context}: cyclic depth ${JSON.stringify(details)}`)
    }
    indegree[index] = -1
    result.push(parts[index])
    for (const j of outgoing[index]) indegree[j]--
  }
  return result
}
