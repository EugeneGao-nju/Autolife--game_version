import {project} from '../scene-preview/model.ts'

const grass = ['#474d3b','#4d5340','#444b39','#505440']
export interface Chunk {left: number; top: number; image: HTMLCanvasElement}

export function paintChunk(x: number, y: number, size: number): Chunk {
  const [cx,cy] = project([x,y])
  const image = document.createElement('canvas')
  image.width = size*64
  image.height = size*32
  const ctx = image.getContext('2d')!
  // Paint the entire grass footprint first so antialiasing at adjacent tile seams cannot show voids.
  ctx.fillStyle = grass[0]
  ctx.beginPath()
  ctx.moveTo(image.width/2,0)
  ctx.lineTo(image.width,image.height/2)
  ctx.lineTo(image.width/2,image.height)
  ctx.lineTo(0,image.height/2)
  ctx.fill()
  for (let v=0;v<size;v++) {
    for (let u=0;u<size;u++) {
      const px = image.width/2 + 32*(u-v)
      const py = 16 + 16*(u+v)
      const seed = ((x+u)*29+(y+v)*17+(x+u)*(y+v)*3)%23
      ctx.fillStyle = grass[seed%grass.length]
      ctx.beginPath()
      ctx.moveTo(px,py-16)
      ctx.lineTo(px+32,py)
      ctx.lineTo(px,py+16)
      ctx.lineTo(px-32,py)
      ctx.fill()
      for (let dot=0;dot<10;dot++) {
        const a = ((seed+dot*11)%19)/24+.07
        const b = ((seed*3+dot*7)%19)/24+.07
        ctx.fillStyle = dot%2 ? '#68664b' : '#353d32'
        ctx.fillRect(Math.round(px+32*(a-b)),Math.round(py+16*(a+b-1)),2+dot%2,1+dot%3)
      }
    }
  }
  return {left:cx-image.width/2,top:cy-16,image}
}

export function visibleChunks(left: number, top: number, right: number, bottom: number,
  width: number, height: number, size: number) {
  const cells: Array<[number,number]> = []
  const minX = left/64+top/32
  const maxX = right/64+bottom/32
  const minY = -right/64+top/32
  const maxY = -left/64+bottom/32
  for (let y=0;y<height;y+=size) {
    for (let x=0;x<width;x+=size) {
      if (maxX<x-.5 || maxY<y-.5 || minX>x+size-.5 || minY>y+size-.5) continue
      const [cx,cy] = project([x,y])
      if (cx+size*32<left || cx-size*32>right || cy-16>bottom || cy+size*32-16<top) continue
      cells.push([x,y])
    }
  }
  return cells
}
