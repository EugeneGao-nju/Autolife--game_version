import { drawTree } from './trees.js'
const sprites = {}
await Promise.all(
  ['bookshelf', 'desk', 'lamp-off', 'lamp-on'].map(async (name) => {
    const img = new Image()
    img.src = '/' + name + '.png'
    await img.decode()
    sprites[name] = img
  }),
)
const $ = (id) => document.getElementById(id),
  canvas = document.querySelector('canvas'),
  ctx = canvas.getContext('2d')
const tools = ['斧', '火把', '水桶', '放木'],
  colors = ['#f05869', '#fa96ca', '#fff5d9', '#bf98ff', '#709fff', '#ffbb48']
let world,
  catalog,
  kind = '',
  cells = [],
  hover,
  from,
  r = 0,
  busy = false,
  valid = false,
  token = 0,
  reason = '',
  selected
const eq = (a, b) => String(a) === String(b)
const post = (path, data) =>
  fetch(path, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(data),
  }).then((res) => res.json())
const plan = (pts) => ({
  op: 'edit',
  rev: world.rev,
  kind,
  cells: pts,
  r,
  from,
})
function targets() {
  return hover && !cells.some((p) => eq(p, hover)) ? [...cells, hover] : cells
}
async function preview() {
  const n = ++token
  valid = false
  reason = ''
  if (kind && targets().length && !(kind === '移动' && !from)) {
    const result = await post('/preview', plan(targets())).catch(() => ({
      error: '预览连接中断',
    }))
    if (n !== token) return
    valid = result.ok
    reason = result.error || '可放置'
  }
  paint()
}
function clear() {
  r = 0
  kind = ''
  cells = []
  from = hover = selected = undefined
  reason = ''
  token++
}
// Keep the interrupted walk in this tab only. Every step goes back through go/e.
let journey
function primary() {
  if (kind || !world) return
  if (journey && !selected) {
    const { door, goal } = journey
    if (world.m.items[door]?.open)
      return {
        op: 'go',
        target: goal,
        label: '继续寻路 · ' + destination(goal),
      }
    const open = world.actions.find((a) => a.op === 'e' && eq(a.target, door))
    if (open) return open
  }
  const a = action('e')
  if (!a) return
  const gate = world.m.ports[a.target]
  if (!gate) return a
  return {
    ...a,
    label:
      (world.m.inside
        ? '离开 · 前往 '
        : a.label.startsWith('进入')
          ? '进入 '
          : '前往 ') + gate.name,
  }
}
function destination(p) {
  return (
    world.m.ports[p]?.name ||
    Object.entries(world.m.spots).find(([, q]) => eq(p, q))?.[0] ||
    String(p)
  )
}
function executePrimary() {
  const a = primary()
  if (a) act(a.op, { p: a.target })
}
$('primary').onclick = executePrimary
function action(op) {
  const priority = (a) =>
    world.m.ports[a.target]
      ? 6
      : a.label === '开门'
        ? 5
        : a.label.startsWith('灭火')
          ? 4
          : a.label === '补满水桶'
            ? 3
            : world.m.items[a.target] || world.m.ports[a.target]
              ? 2
              : 0
  const options = world.actions
    .filter((a) => a.op === op)
    .sort((a, b) => priority(b) - priority(a))
  return (
    options.find((a) => eq(a.target, selected)) ||
    (op === 'q' && options.find((a) => eq(a.target, hover))) ||
    options[0]
  )
}
async function act(op, data = {}) {
  if (busy) return
  busy = true
  $('status').textContent =
    op === 'go' ? '寻路中 · ' + destination(data.p) : '正在确认…'
  $('primary').disabled = true
  try {
    const next = await post('/act', { rev: world.rev, op, ...data })
    const changedMap = next.map !== world.map
    world = next
    if (next.error || changedMap) journey = undefined
    else if (op === 'go')
      journey = next.blockedDoor
        ? { door: next.blockedDoor, goal: data.p }
        : undefined
    else if (
      op !== 'tool' &&
      !(op === 'e' && journey && eq(data.p, journey.door))
    )
      journey = undefined
    if (!next.error) {
      clear()
    }
    $('status').textContent =
      next.error ||
      (journey
        ? (world.m.items[journey.door]?.open
            ? '门已开启'
            : '门 (' + journey.door + ') 已关闭') +
          ' · 目的地 ' +
          destination(journey.goal)
        : op === 'go' && world.m.ports[world.p]
          ? '已到门口 · 确认后切换地图'
          : changedMap
            ? '已抵达 ' + world.m.name
            : next.message)
    render()
  } catch {
    $('status').textContent = '连接中断 · 请刷新确认存档'
  } finally {
    busy = false
    $('primary').disabled = false
  }
}
function button(parent, label, fn, cls = '') {
  const b = document.createElement('button')
  b.textContent = label
  b.className = cls
  b.onclick = () => {
    b.blur()
    fn()
  }
  $(parent).append(b)
  return b
}
function render() {
  const {
    m,
    p,
    tier,
    bag,
    tool,
    capacity: [u, max, w, total],
  } = world
  $('location').textContent =
    m.name + '　' + p.join(' , ') + '　 / ' + m.w + '×' + m.h
  $('bag').textContent = Object.entries(bag)
    .slice(0, 5)
    .map(([k, n]) => k + ' ' + n)
    .join('　')
  $('seeds').textContent = Object.entries(bag)
    .slice(5)
    .map(([k, n]) => k + ' ' + n)
    .join(' · ')
  $('guide').textContent =
    world.map === 'hall'
      ? '点「庄园外围」寻路。按画面下方按钮或 E 依次开门、继续寻路、切换地图。'
      : world.map === 'yard'
        ? '点击「庭院」后选小树，点身旁空格并回车。装备火把后仍需按 Q。用水桶按两次 E 灭火。'
        : '点地点寻路，金色门口按 E 进出。选中相邻目标后按提示键。'
  $('grant').textContent = 'T' + tier + '　' + world.goal
  $('meter').innerHTML =
    '本地 ' +
    u +
    ' / ' +
    max +
    ' CCU<meter value="' +
    u +
    '" max="' +
    max +
    '"></meter>世界 ' +
    w +
    ' / ' +
    total +
    ' CCU<meter value="' +
    w +
    '" max="' +
    total +
    '"></meter>'
  if (m.terrain)
    $('guide').textContent = '河流、湖泊和山岩挡路。木桥耗木 2，仅架在河流。试在 68,64 架桥，再拆 68,63 的旧桥。必须保留通往出口的路径。'
  for (const id of ['routes', 'parts', 'tools']) $(id).replaceChildren()
  function route(name, q, portal) {
    const b = button('routes', (portal ? '◇ ' : '') + name, () =>
      act('go', { p: q }),
    )
    const small = document.createElement('small')
    small.textContent = portal ? '寻路 ›' : q.join(',')
    b.title = '寻路到 ' + name + ' (' + q + ')'
    b.append(small)
  }
  for (const [key, g] of Object.entries(m.ports))
    route(g.name, key.split(',').map(Number), true)
  for (const [name, q] of Object.entries(m.spots)) route(name, q)
  for (const [key, name] of Object.entries(m.closed))
    $('routes').append(document.createTextNode('× ' + name + ' 封闭 '))
  tools.forEach((t, i) =>
    button(
      'tools',
      i + 1 + ' ' + t,
      () => act('tool', { tool: t }),
      tool === t ? 'chosen' : '',
    ),
  )
  for (const k of [...Object.keys(catalog), '移动', '拆除']) {
    const d = catalog[k]
    button(
      'parts',
      (d?.tier > tier ? 'T' + d.tier + ' ' : '') + k,
      () => {
        clear()
        kind = k
        render()
      },
      kind === k ? 'chosen' : d?.tier > tier ? 'lock' : '',
    )
  }
  const d = catalog[kind]
  $('price').textContent = d
    ? kind +
      ' · ' +
      d.cost +
      ' CCU　' +
      Object.entries(d.recipe)
        .map(([k, v]) => k + ' ×' + v)
        .join(' ')
    : '选择部件查看配方'
  paint()
}
function submit() {
  if (kind && cells.length) act('edit', plan(cells))
  else $('status').textContent = '请先点击地块加入预览'
}
$('submit').onclick = submit
$('cancel').onclick = () => {
  clear()
  journey = undefined
  $('status').textContent = ''
  render()
}
$('undo').onclick = () => act('undo')
function pick(e) {
  const b = canvas.getBoundingClientRect(),
    x = (e.clientX - b.left - b.width / 2) / 64,
    y = (e.clientY - b.top - b.height / 2) / 32
  return [Math.round(world.p[0] + x + y), Math.round(world.p[1] + y - x)]
}
canvas.onmousemove = (e) => {
  if (world && !eq(hover, pick(e))) {
    hover = pick(e)
    preview()
  }
}
canvas.onmouseleave = () => {
  hover = undefined
  preview()
}
canvas.onclick = (e) => {
  if (!world || busy) return
  const p = pick(e)
  if (kind) {
    if (kind === '移动' && !from) {
      from = p
      hover = undefined
    } else if (cells.some((q) => eq(p, q)))
      cells = cells.filter((q) => !eq(p, q))
    else cells.push(p)
    preview()
  } else if (world.actions.some((a) => eq(a.target, p))) {
    selected = p
    $('status').textContent = '已选目标 · ' + p
    paint()
  } else act('go', { p })
}
window.onkeydown = (e) => {
  if (!world || e.altKey || e.metaKey) return
  if (e.key === 'Enter' && e.target instanceof HTMLButtonElement) return
  const k = e.code === 'KeyE' ? 'e' : e.key.toLowerCase()
  const delta = { w: [0, -1], s: [0, 1], a: [-1, 0], d: [1, 0] }[
    { arrowup: 'w', arrowdown: 's', arrowleft: 'a', arrowright: 'd' }[k] || k
  ]
  if (delta) {
    e.preventDefault()
    const p = world.p.map((n, i) => n + delta[i])
    if (
      world.m.items[p] &&
      !world.m.items[p].open &&
      !catalog[world.m.items[p].k]?.pass
    ) {
      selected = p
      $('status').textContent =
        world.m.items[p].k === '门'
          ? '门 (' + p + ') 已关闭'
          : '前方有' + world.m.items[p].k
      paint()
      return
    }
    return act('go', { p })
  }
  if (e.repeat) return
  if (k === 'escape') $('cancel').click()
  if (e.ctrlKey && k === 'z') {
    e.preventDefault()
    $('undo').click()
  }
  if (k === 'enter') {
    e.preventDefault()
    submit()
  }
  if (k === 'r') {
    r = (r + 1) % 4
    preview()
  }
  if (tools[+k - 1]) act('tool', { tool: tools[+k - 1] })
  if (k === 'e') executePrimary()
  if (!kind && k === 'q' && action(k)) act(k, { p: action(k).target })
}
function poly(fill, ...pts) {
  ctx.beginPath()
  pts.forEach(([x, y], i) => (i ? ctx.lineTo(x, y) : ctx.moveTo(x, y)))
  ctx.closePath()
  ctx.fillStyle = fill
  ctx.fill()
}
function tile(fill) {
  poly(fill, [0, -16], [32, 0], [0, 16], [-32, 0])
}
function block(h, top, left, right, w = 32) {
  const a = w / 2
  poly(left, [-w, 0], [0, a], [0, a - h], [-w, -h])
  poly(right, [0, a], [w, 0], [w, -h], [0, a - h])
  poly(top, [-w, -h], [0, -a - h], [w, -h], [0, a - h])
}
function label(t, y) {
  ctx.font = 'bold 13px sans-serif'
  ctx.textAlign = 'center'
  ctx.lineWidth = 4
  ctx.strokeStyle = '#101518'
  ctx.strokeText(t, 0, y)
  ctx.fillStyle = '#ffe5ac'
  ctx.fillText(t, 0, y)
}
function glow() {
  const g = ctx.createRadialGradient(0, -25, 1, 0, -25, 70)
  g.addColorStop(0, '#ffbe5ca8')
  g.addColorStop(1, '#ffb34400')
  ctx.fillStyle = g
  ctx.fillRect(-70, -95, 140, 140)
}
function item(o) {
  const k = o.k,
    d = catalog[k]
  if (o.lit || o.fire) glow()
  if (k === '集市摊位') {
    block(18, '#bd9259', '#8d5939', '#543e32', 25)
    poly('#974739', [-29,-36], [0,-52], [29,-36], [0,-20])
    label('集市', -60)
  } else if (k === '隔墙') {
    block(32, '#a6a293', '#68645f', '#45423e', 26)
  } else if (k === '木桥') {
    for (let i = -2; i <= 2; i++) {
      const x = 11 * i, y = x / 2
      poly(i % 2 ? '#b18351' : '#c99b65', [x - 20,y + 5],[x + 10,y - 10],
        [x + 20,y - 5],[x - 10,y + 10])
    }
    for (const x of [-28, 0, 28]) {
      ctx.fillStyle = '#624027'
      ctx.fillRect(x - 2, -11, 4, 11)
    }
  } else if (k === '书架' || k === '桌' || k === '灯') {
    ctx.save()
    if (o.r % 2) ctx.scale(-1, 1)
    if (k === '灯')
      ctx.drawImage(sprites[o.lit ? 'lamp-on' : 'lamp-off'], -13, -37)
    else if (k === '书架') ctx.drawImage(sprites.bookshelf, -32, -73)
    else ctx.drawImage(sprites.desk, -36, -48)
    ctx.restore()
  } else if (d?.tree) drawTree(ctx, 0, 0, k === '小树' ? 'small' : 'large')
  else if (d?.building || ['庄园', '遗迹', '马厩'].includes(k)) {
    block(54, '#715f50', '#947757', '#554434')
    poly('#743f36', [-32, -54], [0, -100], [32, -54], [0, -38])
    poly('#4a2d32', [0, -100], [32, -54], [0, -38])
    ctx.fillStyle = '#ffd184'
    ctx.fillRect(-17, -32, 7, 12)
    ctx.fillRect(10, -32, 7, 12)
    label(k, -103)
  } else if (d?.grow) {
    const n = Object.keys(catalog).indexOf(k) - 2
    ctx.fillStyle = '#80ab61'
    ctx.fillRect(-2, -15, 4, 17)
    if (o.age >= d.grow)
      for (let i = 0; i < 6; i++) {
        ctx.beginPath()
        ctx.arc(Math.sin(i * 1.047) * 6, -17 + Math.cos(i * 1.047) * 6, 5, 0, 7)
        ctx.fillStyle = colors[n] || '#789944'
        ctx.fill()
      }
    else label(o.age >= d.grow / 2 ? '芽' : '•', -12)
  } else if (['石路', '地毯', '焦痕'].includes(k))
    tile(k === '石路' ? '#787873' : k === '地毯' ? '#873c3a' : '#262121')
  else if (k === '井') {
    block(14, '#aaa696', '#77726b', '#535358', 25)
    ctx.translate(0, -14)
    block(0, '#324e59', '', '', 17)
    ctx.translate(0, 14)
    ctx.fillStyle = '#57402e'
    ctx.fillRect(-18, -48, 4, 42)
    ctx.fillRect(14, -48, 4, 42)
    poly('#8e4d37', [-26, -40], [0, -60], [26, -40], [0, -28])
    label(k, -68)
  } else if (k === '储物箱') {
    block(20, '#ac794c', '#81512e', '#573c2e', 23)
    ctx.fillStyle = '#ecbc69'
    ctx.fillRect(-4, -8, 7, 9)
  } else if (k === '围栏') {
    ctx.save()
    if (o.r % 2) ctx.scale(-1, 1)
    for (const x of [-20, 0, 20]) {
      ctx.fillStyle = '#966b41'
      ctx.fillRect(x - 3, x / 2 - 31, 6, 30)
    }
    poly('#b99160', [-24, -32], [24, -8], [24, -3], [-24, -27])
    ctx.restore()
  } else if (k === '门') {
    block(o.open ? 3 : 37, '#bc9866', '#75482f', '#533427')
    label(o.open ? '开启' : '门', o.open ? -8 : -42)
  } else {
    const h = k === '书架' ? 45 : k === '树桩' ? 8 : 21
    block(h, '#aa865f', '#795840', '#49382e', 22)
    label(o.drop ? '木 ×' + o.drop : k, -h - 13)
  }
  if (o.fire) label('🔥 ' + o.fire, -55)
}
const terrainColors = { 河流: '#286983', 湖泊: '#225871', 山岩: '#555658', 沙地: '#b59a6d', 泥土: '#795941' }
function paint() {
  if (!world) return
  const { p, m, time } = world
  const village = m.village
  if (village) {
    const a = village.residents[0], b = village.animals[0]
    $('guide').textContent = [
      '预留地北一格建仓库。点牧场观察生产。',
      a.job + a.name + '（住宅 70,52）' + a.activity + ' 体力 ' + a.energy,
      b.name + ' ' + b.activity + ' 饥饿 ' + b.hunger,
      '集市库存 ' + village.grain + '，已换 ' + village.trades + '，持麦 ' + world.bag.麦子,
      ...Object.values(village.plots).map(f => f.kind + ' ' + f.growth + '/' + f.mature),
    ].join(' · ')
  }
  const W = (canvas.width = canvas.clientWidth),
    H = (canvas.height = canvas.clientHeight)
  const night = time % 600 >= 400
  $('clock').textContent =
    (night ? '☾ 夜' : '☼ 昼') + '　世界 ' + time + ' s · ×3'
  const focus =
      selected || hover || action('e')?.target || action('q')?.target || p,
    o = m.items[focus]
  $('target').textContent = kind
    ? kind +
      '　' +
      cells.length +
      '/16　' +
      ['↙', '↘', '↗', '↖'][r] +
      '　' +
      (kind === '移动' && !from ? '选择原件' : reason) +
      (m.terrain && hover ? ' · ' + hover + ' ' + (m.terrain[hover] || '草地') : '')
    : [
        focus,
        o?.k ||
          m.ports[focus]?.name ||
          village?.plots[focus]?.kind || m.terrain?.[focus] ||
          (m.walls[focus] ? '固定墙' : m.inside ? '木地板' : '草地'),
        o?.fire ? '燃烧中' : o?.hp ? '耐久 ' + o.hp : '',
        o?.stock != null ? '木材 ' + o.stock : '',
        m.wet[focus] ? '湿润 ' + m.wet[focus] + 's' : '',
        catalog[o?.k]?.grow
          ? o.age >= catalog[o.k].grow
            ? '成熟'
            : '生长 ' + o.age + '/' + catalog[o.k].grow
          : '',
      ]
        .filter(Boolean)
        .join('　')
  const next = primary()
  $('primary').hidden = !next
  const text = next ? '[E] ' + next.label + ' (' + next.target + ')' : ''
  if ($('primary').textContent !== text) $('primary').textContent = text
  const fire = action('q')
  $('hint').textContent = fire
    ? '[Q] 点燃 ' + fire.target
    : m.inside
      ? '室内禁火 · 四向相邻互动'
      : '金色入口 · 靠近后确认通行'
  if (kind)
    $('hint').textContent =
      '已选 ' + cells.length + ' 格　·　点击增减　R 转向　↵ 提交　Esc 取消'
  else if (
    Object.values(m.items).some(
      (o) =>
        o.k === '篝火' &&
        o.fire &&
        Math.hypot(o.p[0] - p[0], o.p[1] - p[1]) <= 2,
    )
  )
    $('hint').textContent += '　♨ 暖意'
  const visible = []
  for (let sum = -Math.ceil(H / 32) - 2; sum < H / 32 + 8; sum++)
    for (
      let dx = Math.floor(sum / 2 - W / 128) - 1;
      dx <= sum / 2 + W / 128 + 1;
      dx++
    ) {
      const dy = sum - dx,
        x = p[0] + dx,
        y = p[1] + dy,
        q = [x, y]
      if (x < 0 || y < 0 || x >= m.w || y >= m.h) continue
      const X = W / 2 + (dx - dy) * 32,
        Y = H / 2 + sum * 16
      ctx.setTransform(1, 0, 0, 1, X, Y)
      const i = Math.abs(x * 17 + y * 31 + x * y) % 4
      const land = m.terrain?.[q]
      const water = land === '河流' || land === '湖泊'
      tile(
        terrainColors[land] || (
        m.wet[q]
          ? '#34616b'
          : m.inside
            ? ['#614f42', '#685645', '#625144', '#695849'][i]
            : ['#474d3b', '#4d5340', '#444b39', '#505440'][i]),
      )
      if (water) {
        const offset = (i - 2) * 4
        poly('#80bdc6', [offset - 8,2],[offset + 4,-4],[offset + 8,-4],[offset - 4,2])
      }
      if (!land && !m.inside && i % 2) {
        poly('#89926b55', [-7, 5], [-11, -2], [-6, 3], [-3, -4], [-4, 4])
      }
      ctx.strokeStyle = '#0c14152a'
      ctx.lineWidth = 1
      ctx.stroke()
      const plot = village?.plots[q]
      if (plot) {
        tile(plot.kind === '麦田' ? '#795839' : '#54713b')
        ctx.fillStyle = plot.kind === '麦田' ? '#e9bc62' : '#add469'
        for (let i = -2; i <= 2; i++)
          ctx.fillRect(i * 7, 3 - Math.abs(i), 3, -3 * plot.growth)
      }
      if (m.ports[q]) tile('#aa8648')
      visible.push({ X, Y, q, dx, dy })
    }
  if (night) {
    ctx.resetTransform()
    ctx.fillStyle = '#07163666'
    ctx.fillRect(0, 0, W, H)
  }
  for (const { X, Y, q, dx, dy } of visible) {
    ctx.setTransform(1, 0, 0, 1, X, Y)
    if (m.terrain?.[q] === '山岩') {
      block(18, '#898782', '#585859', '#393e45', 29)
      ctx.save()
      ctx.translate(0, -18)
      block(14, '#a9a6a0', '#747371', '#4e5152', 17)
      ctx.restore()
    }
    if (m.walls[q])
      block(dx + dy > 0 ? 13 : 38, '#898277', '#4e5050', '#353c40')
    if (m.items[q]) {
      ctx.save()
      if (dx + dy > 0 && Math.abs(dx - dy) <= 1 && dy + dx <= 6)
        ctx.globalAlpha = 0.62
      item(m.items[q])
      ctx.restore()
    }
    if (village) {
      for (const actor of [...village.residents, ...village.animals]) {
        if (!eq(actor.p, q)) continue
        ctx.save()
        if (actor.id === 'ram') {
          block(12, '#e5ddca', '#b9af98', '#827c78', 16)
          ctx.fillStyle = '#403630'
          ctx.fillRect(8, -16, 10, 10)
        } else {
          poly('#426777', [-10,3], [0,-31], [10,3])
          ctx.fillStyle = '#dfb487'
          ctx.fillRect(-6, -37, 12, 12)
        }
        label(actor.name, eq(q,p) ? -76 : -43)
        ctx.restore()
      }
    }
    if (m.ports[q] && !eq(q, p)) label('◇ ' + m.ports[q].name, -16)
    if (eq(q, p)) {
      tile('#f6dba354')
      poly('#812e38', [-14, 2], [0, -37], [14, 2], [0, 8])
      poly('#ddaf74', [0, -32], [4, -5], [0, 4], [-4, -5])
      block(0, '#16181b55', '#000', '#000', 12)
      ctx.fillStyle = '#efd1a2'
      ctx.beginPath()
      ctx.arc(0, -35, 8, 0, 7)
      ctx.fill()
      poly('#20212a', [-10, -35], [-5, -46], [6, -45], [10, -34], [1, -40])
      label('◆', -55)
    }
    if (kind && targets().some((t) => eq(t, q))) {
      if (catalog[kind]) {
        ctx.globalAlpha = 0.58
        item({ k: kind, r, age: 100 })
        ctx.globalAlpha = 1
      }
      tile(valid ? '#6cee9baa' : '#ff675baa')
      label(kind, -20)
    } else if (eq(hover, q) || eq(selected, q)) tile('#ffe3ac66')
  }
}
window.onresize = paint
async function refresh() {
  if (busy) return
  const rev = world?.rev
  try {
    const next = await fetch('/state').then((r) => r.json())
    if (busy || world?.rev !== rev) return
    if (next.navigation !== 2) {
      $('status').textContent = '服务端版本不匹配 · 请重启 V2 服务并刷新'
      return
    }
    if (next.rev !== rev) {
      journey = undefined
      clear()
    }
    catalog = next.catalog
    world = next
    if (next.rev !== rev) render()
    else paint()
  } catch {
    $('status').textContent = '暂时离线'
  }
}
await refresh()
setInterval(refresh, 1000)
