import {test} from 'node:test'
import assert from 'node:assert/strict'
import data from '../../assets/scene-preview/scenes.json' with {type:'json'}
import {edgeKey,key,load,pick,project,reachable,rotate,roundedAxis,sharedEdge,start} from '../../client/scene-preview/model.ts'
import {order,type Component} from '../../client/scene-preview/depth.ts'

const [study,corridor] = data.scenes.map(config=>load(config,data.objects))
test('A01: sizes, spawn legality, distinct logical occupancy and unit door edges',()=>{
  assert.deepEqual(data.scenes.map(m=>[m.width,m.height,m.spawn,m.facing]),[
    [12,10,[6,8,0],'-Y'],[5,14,[2,1,0],'+Y']
  ])
  assert.deepEqual([...study.occupied].sort(),['1,0','2,0','3,0','4,0','5,0','6,0','2,3','3,3','4,3','8,1','9,1','8,2','9,2'].sort())
  assert.equal(study.parts.length,study.occupied.size)
  assert.equal(corridor.occupied.size,0)
  assert.deepEqual(study.config.reservedSpawn,[5,7,0])
  assert.deepEqual(study.config.door,[[6,10],[7,10]])
  assert.deepEqual(corridor.config.door,[[2,0],[3,0]])
  assert.equal(edgeKey([[7,10],[6,10]]),sharedEdge([6,9],[6,10]))
})
test('A02–A07: only a valid cardinal move changes confirmed preview position',()=>{
  const player = start(study)
  assert.equal(player.step([6,9,0]),null)
  for (const [to,reason] of [
    [[6,10,0],'场景边界'],[[7,8,0],'只允许四向整数单步'],
    [[6,8.5,0],'只允许四向整数单步'],[[6,8,1],'只允许四向整数单步'],
    [[6,8,NaN],'只允许四向整数单步'],[[6,Infinity,0],'只允许四向整数单步'],
    [[6,2147483648,0],'只允许四向整数单步']
  ] as const) {
    assert.equal(player.step([...to]),reason)
    assert.deepEqual(player.position,[6,9,0])
    assert.equal(player.facing,'+Y')
  }
  for (const [from,to] of [[[2,4,0],[2,3,0]],[[1,1,0],[1,0,0]],[[8,3,0],[8,2,0]]]) {
    const moved = start(load({...study.config,spawn:from},data.objects))
    assert.equal(moved.step(to),'家具阻挡')
    assert.deepEqual(moved.position,from)
  }
})
test('A08/A11: full candidate reachability and sealed corridor end',()=>{
  const studySeen = reachable(study,study.config.spawn)
  const candidates = [[6,9],[5,7],[8,3],[9,3],...[1,2,3,4,5,6].map(x=>[x,1]),...[2,3,4].map(x=>[x,4])]
  for (const p of candidates) assert(studySeen.has(key(p)),key(p))
  const corridorSeen = reachable(corridor,corridor.config.spawn)
  for (let y=0;y<14;y++) for (let x=1;x<=3;x++) assert(corridorSeen.has(key([x,y])))
  assert.equal(corridor.rejection([2,13,0],[2,14,0]),'场景边界')
  assert(corridor.edges.some(e=>edgeKey(e.points)==='2,14|3,14' && !e.door))
})
test('A12: invalid map input is rejected without disturbing another loaded state',()=>{
  const candidate = ()=>structuredClone(study.config)
  const good = start(study)
  const cases = [
    (c: ReturnType<typeof candidate>)=>{c.furniture[1].anchor=[2,0]},
    (c: ReturnType<typeof candidate>)=>{c.furniture[1].anchor=[11,0]},
    (c: ReturnType<typeof candidate>)=>{c.spawn=[2,3,0]},
    (c: ReturnType<typeof candidate>)=>{c.spawn=[6,10,0]},
    (c: ReturnType<typeof candidate>)=>{c.spawn=[6,8,1]},
    (c: ReturnType<typeof candidate>)=>{c.spawn=[6,8.5,0]},
    (c: ReturnType<typeof candidate>)=>{c.spawn=[...c.threshold]},
    (c: ReturnType<typeof candidate>)=>{c.reservedSpawn=[...c.threshold]},
    (c: ReturnType<typeof candidate>)=>{c.door=[[5,10],[6,10]]}
  ]
  for (const mutate of cases) {
    const c = candidate()
    mutate(c)
    assert.throws(()=>load(c,data.objects))
    assert.deepEqual(good.position,[6,8,0])
  }
})
test('A13: half-open ownership, canvas exclusion and scaled offset inversion',()=>{
  assert.equal(roundedAxis(.5-Number.EPSILON/4),0)
  assert.equal(roundedAxis(.5),1)
  assert.equal(roundedAxis(-.5-Number.EPSILON/2),-1)
  assert.equal(roundedAxis(-.5),0)
  assert(Number.isNaN(roundedAxis(2147483647.5)))
  const rect = {left:20,top:80,width:500,height:260}
  const camera = [24,80]
  const [x,y] = project([4,3,0])
  const pointer = [rect.left+(500+(x-camera[0])*2)/2,rect.top+(260+(y-camera[1])*2)/2]
  assert.deepEqual(pick(study,pointer,rect,[1000,520],[500,260],camera,2),[4,3,0])
  assert.equal(pick(study,[19,100],rect,[1000,520],[500,260],camera,2),null)
  assert.equal(pick(study,pointer,rect,[1000,520],[500,260],camera,0),null)
  assert.deepEqual([0,90,180,270].map(deg=>rotate([2,1],deg)),[[2,1],[-1,2],[-2,-1],[1,-2]])
})
test('Depth graph preserves dependencies over anchor keys and reports cycles',()=>{
  const part = (id: string,at: number[],support: number[][]): Component =>
    ({id,component:'0',at,support,bounds:[0,0,10,10]})
  const back = part('back',[21,0],[[0,0],[0,2]])
  const front = part('front',[1,0],[[1,0]])
  assert.deepEqual(order([front,back],'test').map(p=>p.id),['back','front'])
  assert.deepEqual(order([part('é',[0,0],[[0,0]]),part('z',[0,0],[[0,0]])],'test').map(p=>p.id),['z','é'])
  const a = {...part('desk',[0,0],[[0,0]]),component:'a',after:['b']}
  const b = {...a,component:'b',after:['a']}
  assert.throws(()=>order([a,b],'S001 45° procedural-v1'),/cyclic depth.*desk\/a/)
  assert.throws(()=>order([back,{...front,support:[[0,0],[0,1]]}],'test'),/ambiguous depth/)
})

test('Props require cardinal adjacency to the existing artwork support in S001',()=>{
  const supports = (x: number,y: number)=>study.propsInReach([x,y,0]).map(part=>part.at)
  for (const [x,y] of [[3,3],[5,3],[4,2],[4,4]]) {
    // The western face of the lamp adjoins a blocked desk cell.
    assert.deepEqual(supports(x,y),x===3 ? [] : [[4,3,0]])
  }
  assert.deepEqual(supports(1,1),[[1,0,0]])
  assert.deepEqual(supports(1,2),[])
  assert.deepEqual(supports(5,4),[])
  assert.deepEqual(supports(1,-1),[])
  assert.deepEqual(study.propsInReach([1,1,1]),[])
  assert.deepEqual(corridor.propsInReach([1,1,0]),[])
})
