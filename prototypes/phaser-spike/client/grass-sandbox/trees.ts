export type TreeKind = 'small' | 'large'
export interface Tree {x: number; y: number; kind: TreeKind}

function polygon(ctx: CanvasRenderingContext2D, color: string, points: number[][]) {
  ctx.fillStyle = color
  ctx.beginPath()
  points.forEach(([x,y],i)=>i ? ctx.lineTo(x,y) : ctx.moveTo(x,y))
  ctx.closePath()
  ctx.fill()
}

export function drawTree(ctx: CanvasRenderingContext2D, x: number, y: number, kind: TreeKind) {
  const large = kind === 'large'
  const height = large ? 83 : 49
  const radius = large ? 35 : 20
  ctx.save()
  ctx.translate(x,y)
  polygon(ctx,'#283128',[[-18,0],[0,-8],[25,0],[0,9]])
  polygon(ctx,'#46372a',[[-4,1],[-3,-height+24],[4,-height+24],[6,1],[1,5]])
  polygon(ctx,'#6c5139',[[0,1],[0,-height+26],[4,-height+24],[6,1]])
  polygon(ctx,'#334738',[[-radius,-height+31],[-radius+5,-height+17],[-10,-height+9],
    [-2,-height],[11,-height+6],[radius-5,-height+14],[radius,-height+31],[radius-9,-height+44],
    [1,-height+50],[-radius+8,-height+42]])
  polygon(ctx,'#56684b',[[-radius+5,-height+28],[-radius+7,-height+18],[-10,-height+9],
    [-2,-height],[11,-height+6],[radius-7,-height+17],[11,-height+30],[-7,-height+35]])
  polygon(ctx,'#6c7953',[[-12,-height+14],[-2,-height+5],[11,-height+10],[8,-height+18],[-6,-height+20]])
  polygon(ctx,'#40543f',[[10,-height+29],[radius-6,-height+20],[radius,-height+31],
    [radius-9,-height+44],[2,-height+48],[-5,-height+40]])
  ctx.restore()
}
