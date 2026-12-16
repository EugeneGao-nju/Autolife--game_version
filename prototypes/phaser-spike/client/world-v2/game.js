import { artNames, props, inventoryArt, wallParts } from './art.js'
const art = new Map()
function reportArtError(name) {
  const alert = document.getElementById('art-error')
  alert.hidden = false
  alert.textContent = '贴图缺失或无法解码 · ' + name + ' · 请刷新或检查资源目录'
}
const failed = []
await Promise.all(
  artNames.map(async (name) => {
    const img = new Image()
    img.src = '/gpt/' + name + '.png'
    try {
      await img.decode()
      art.set(name, img)
    } catch {
      failed.push(name)
    }
  }),
)
if (failed.length) {
  reportArtError(failed.join('、'))
  throw Error('Failed to load V2 art: ' + failed.join(', '))
}
const $ = (id) => document.getElementById(id),
  canvas = document.querySelector('canvas')
let ctx = canvas.getContext('2d')
const tools = ['斧', '火把', '水桶', '放木']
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
const menu = $('menu')
const pages = {
  map: '地图与寻路',
  build: '建造',
  pack: '背包与工具',
  town: '聚落与交易',
  settings: '系统设置',
  choices: '选择动作',
}
const shortcuts = { m: 'map', b: 'build', i: 'pack', g: 'town', p: 'settings' }
function closeMenu() {
  if (menu.open) menu.close()
  canvas.focus({ preventScroll: true })
}
function showPage(name) {
  if (!world || busy || !$('network').hidden) return
  for (const id of Object.keys(pages)) $(id).hidden = id !== name
  for (const tab of menu.querySelectorAll('[data-page]'))
    tab.setAttribute('aria-current', String(tab.dataset.page === name))
  if (name === 'town') settlementInfo()
  $('heading').textContent = pages[name]
  $('context').textContent = $('location').textContent
  if (name === 'choices') {
    $('options').dataset.version = JSON.stringify(world.actions)
    $('options').replaceChildren()
    for (const a of world.actions)
      button('options', a.label + ' · ' + a.target, () =>
        act(a.op, { p: a.target }),
      )
  }
  if (!menu.open) menu.showModal()
  menu.querySelector('article').scrollTop = 0
  const active =
    menu.querySelector('[aria-current=true]') ||
    $('options').firstChild ||
    $('back')
  active.focus()
}
for (const tab of document.querySelectorAll('[data-page]'))
  tab.onclick = () => showPage(tab.dataset.page)
menu.oncancel = (e) => {
  e.preventDefault()
  closeMenu()
}
$('back').onclick = closeMenu
$('more').onclick = () => showPage('choices')
$('retry').onclick = refresh
$('stop').onclick = () => $('cancel').click()
$('rotate').onclick = () => {
  r = (r + 1) % 4
  preview()
  canvas.focus()
}
$('fire').onclick = () => {
  const a = action('q')
  if (!kind && a) act('q', { p: a.target })
}
const displayKey = 'autolife.v2.display'
function display(reset = false) {
  if (reset) {
    $('minimal').checked = false
    $('grid').checked = true
    $('zoom').value = '1'
  }
  const prefs = {
    minimal: $('minimal').checked,
    grid: $('grid').checked,
    zoom: $('zoom').value,
  }
  document.body.classList.toggle('minimal', prefs.minimal)
  try {
    localStorage.setItem(displayKey, JSON.stringify(prefs))
    $('saved').textContent = '已保存到此浏览器'
  } catch {
    $('saved').textContent = '仅本次生效'
  }
  paint()
}
try {
  const prefs = JSON.parse(localStorage.getItem(displayKey))
  if (prefs) {
    $('minimal').checked = !!prefs.minimal
    $('grid').checked = prefs.grid !== false
    if (['1', '1.25', '1.5'].includes(prefs.zoom)) $('zoom').value = prefs.zoom
  }
} catch {}
for (const id of ['minimal', 'grid', 'zoom']) $(id).onchange = () => display()
$('reset').onclick = () => display(true)
display()
function settlementInfo() {
  const v = world.m.village
  if (!v) {
    $('society').textContent =
      '此场景没有聚落生产数据。聚落实验档可在边境聚落查看。'
    return
  }
  const a = v.residents[0],
    b = v.animals[0]
  const message = !v.grain
    ? '暂无粮食，等待农夫交粮'
    : !world.bag.石
      ? '缺少石材'
      : '到集市后点击「石材 ×1 换麦子 ×1」'
  $('society').innerHTML = `<div class="stats">
    <div>摊位库存<b>${v.grain}</b></div><div>持有石材<b>${world.bag.石}</b></div>
    <div>持有麦子<b>${world.bag.麦子}</b></div><div>已交换<b>${v.trades} 次</b></div>
    </div><p>${message}</p><h2>居民与牧场</h2>`
  const details = document.createElement('p')
  details.textContent = [
    a.job +
      ' ' +
      a.name +
      ' · ' +
      a.activity +
      ' · 体力 ' +
      a.energy +
      ' · 携粮 ' +
      a.carry,
    b.name + ' · ' + b.activity + ' · 饥饿 ' + b.hunger,
    ...Object.values(v.plots).map(
      (f) =>
        f.kind + ' ' + f.growth + '/' + f.mature + ' · 已采收 ' + f.harvests,
    ),
  ].join('　／　')
  $('society').append(details)
}
// Reuse the actual scene renderer at a smaller scale. No artwork download.
const icons = new Map()
function thumbnail(k, d) {
  if (!icons.has(k)) {
    const icon = document.createElement('canvas')
    icon.width = icon.height = 92
    const scene = ctx
    try {
      ctx = icon.getContext('2d')
      ctx.translate(46, d.building ? 75 : 65)
      if (d.building || d.tree || k === '书架') ctx.scale(0.62, 0.62)
      item({ k, r: 0, age: 999 })
      icons.set(k, icon.toDataURL())
    } finally {
      ctx = scene
    }
  }
  const img = new Image()
  img.alt = ''
  img.src = icons.get(k)
  return img
}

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
let facing = 'sw'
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
  if (busy || !world || !$('network').hidden) return
  closeMenu()
  busy = true
  $('status').textContent =
    op === 'go' ? '寻路中 · ' + destination(data.p) : '正在确认…'
  $('primary').disabled = true
  try {
    const next = await post('/act', { rev: world.rev, op, ...data })
    const changedMap = next.map !== world.map
    if (!changedMap && !next.error && op === 'go') {
      const x = next.p[0] - world.p[0],
        y = next.p[1] - world.p[1]
      if (x || y)
        facing =
          Math.abs(x) > Math.abs(y)
            ? x > 0
              ? 'se'
              : 'nw'
            : y > 0
              ? 'sw'
              : 'ne'
    }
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
    if (next.message?.includes('换麦子') && !next.error)
      $('status').textContent = '交换完成 · 持有麦子 ' + next.bag.麦子
    render()
  } catch {
    $('network').hidden = false
    $('status').textContent = '请求结果待核对，恢复时不会重复提交'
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
  $('bag').replaceChildren()
  for (const [name, count] of Object.entries(bag)) {
    const slot = document.createElement('div'),
      qty = document.createElement('b')
    qty.textContent = count
    const symbol = iconImage(name)
    slot.append(symbol, name, qty)
    $('bag').append(slot)
  }
  $('places').replaceChildren()
  if (m.village) {
    for (const place of ['集市', '牧场', '预留地'])
      button('places', '前往' + place + '　›', () =>
        act('go', { p: m.spots[place] }),
      )
  }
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
    $('guide').textContent =
      '河流、湖泊和山岩挡路。木桥耗木 2，仅架在河流。试在 68,64 架桥，再拆 68,63 的旧桥。必须保留通往出口的路径。'
  if (m.village)
    $('guide').textContent =
      '预留地北一格 (73,48) 可建仓库。聚落菜单可查看农牧和交换情况。'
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
  for (const [key, name] of Object.entries(m.closed)) {
    const blocked = button('routes', name + ' · ' + key + '（封闭）', () => {})
    blocked.disabled = true
  }
  tools.forEach((t, i) =>
    button(
      'tools',
      i + 1 + ' ' + t,
      () => act('tool', { tool: t }),
      tool === t ? 'chosen' : '',
    ),
  )
  Array.from($('tools').children).forEach((b, i) =>
    b.prepend(iconImage(tools[i])),
  )
  for (const k of [...Object.keys(catalog), '移动', '拆除']) {
    const d = catalog[k]
    const part = button(
      'parts',
      (d?.tier > tier ? 'T' + d.tier + ' ' : '') + k,
      () => {
        clear()
        closeMenu()
        journey = undefined
        $('status').textContent = ''
        kind = k
        render()
      },
      kind === k ? 'chosen' : d?.tier > tier ? 'lock' : '',
    )
    if (d) {
      part.disabled = d.tier > tier
      const desc = document.createElement('div')
      const cost = document.createElement('span')
      cost.textContent = part.disabled
        ? '需 T' + d.tier + ' 许可'
        : Object.entries(d.recipe)
            .map(([key, n]) => key + '×' + n + (bag[key] < n ? ' 不足' : ''))
            .join(' ') || '无需材料'
      desc.append(k, cost)
      part.replaceChildren(thumbnail(k, d), desc)
    }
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
    : kind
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
  canvas.focus()
  render()
}
$('undo').onclick = () => act('undo')
function pick(e) {
  const b = canvas.getBoundingClientRect(),
    x = ((e.clientX - b.left - b.width / 2) * canvas.width) / b.width / 64,
    y = ((e.clientY - b.top - b.height / 2) * canvas.height) / b.height / 32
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
  if (!world || busy || !$('network').hidden) return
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
  if (menu.open) {
    if (
      shortcuts[k] &&
      !e.ctrlKey &&
      !e.repeat &&
      e.target.tagName !== 'SELECT'
    ) {
      e.preventDefault()
      showPage(shortcuts[k])
    }
    return
  }
  if (!$('network').hidden || busy) return
  if (shortcuts[k] && !e.ctrlKey && !e.repeat) return showPage(shortcuts[k])
  const delta = { w: [0, -1], s: [0, 1], a: [-1, 0], d: [1, 0] }[
    { arrowup: 'w', arrowdown: 's', arrowleft: 'a', arrowright: 'd' }[k] || k
  ]
  if (delta) {
    if (kind) return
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
  if (k === 'enter' && kind) {
    e.preventDefault()
    submit()
  }
  if (k === 'r' && kind) $('rotate').click()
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
// Pixel sizes in the existing 64×32 grid. Anchor at the foot of the sprite,
// not its visual centre. The host retains all hit-testing and collision rules.
function iconImage(name) {
  const id =
    name === '水桶' && !world.bag.水 ? 'bucket-empty' : inventoryArt[name]
  const img = sprite('icon-' + id).cloneNode()
  img.alt = ''
  return img
}
function sprite(name) {
  const image = art.get(name)
  if (!image) {
    reportArtError(name)
    throw Error('Unmapped sprite ' + name)
  }
  return image
}
function stamp(name, w, h, bottom, mirror = false) {
  ctx.save()
  if (mirror) ctx.scale(-1, 1)
  ctx.drawImage(sprite(name), -w / 2, bottom - h, w, h)
  ctx.restore()
}
// Project the full square GPT texture onto the two screen-space tile axes.
// The one-pixel overlap avoids alpha seams when the viewport is odd-sized.
function surface(name) {
  ctx.save()
  ctx.transform(1, 0.5, -1, 0.5, 0, 0)
  ctx.drawImage(sprite(name), -16.5, -16.5, 33, 33)
  ctx.restore()
}
function masonry(m, [x, y], door) {
  const { axis, whole, arms } = wallParts(m, x, y)
  if (door) {
    const h = axis === 'x' && door.open ? 68 : 64
    stamp(
      'door-' + axis + (door.open ? '-open' : '-closed'),
      46,
      h,
      12 + h - 64,
    )
  } else if (whole) {
    if (whole === 'wall-cross') stamp(whole, 50, 59, 12)
    else stamp(whole, 39, 51, 11)
  } else {
    for (const arm of arms) {
      const img = sprite('wall-' + arm[1])
      const east = arm === '+x' || arm === '-y'
      const half = img.width / 2
      ctx.drawImage(
        img,
        east ? half : 0,
        0,
        half,
        img.height,
        east ? 0 : -19.5,
        -40,
        19.5,
        51,
      )
    }
    // A single exposed end gets a post toward its missing neighbour.
    ctx.save()
    if (arms.length === 1) {
      const [sign, dir] = arms[0]
      const step = sign === '+' ? -1 : 1
      ctx.translate((dir === 'x' ? 1 : -1) * step * 3, step * 1.5)
    }
    stamp('pillar', 14, 46, 6)
    ctx.restore()
  }
}
function item(o) {
  const k = o.k,
    d = catalog[k]
  if (k === '石路') return surface('paving')
  if (o.lit || o.fire) glow()
  let spec = props[k]
  if (d?.grow && o.age < d.grow) {
    const early = o.age < d.grow / 2
    const name =
      k === '灌木'
        ? early
          ? 'bush-young'
          : 'bush-half'
        : early
          ? 'sprout'
          : 'buds'
    spec = [name, early ? 17 : 25, early ? 17 : 26, 5]
  }
  if (k === '灯' && o.lit) spec = ['lamp-on', 25, 53, 7]
  if (k === '储物箱' && o.stock) spec = ['chest-wood', 42, 40, 10]
  if (k === '篝火' && o.fire) spec = ['campfire-on', 46, 46, 10]
  if (!spec) return reportArtError(k)
  const [name, w, h, bottom, caption] = spec
  const mirror =
    // The two GPT board posts are 114 × 45 source pixels apart.
    // At 49 × 63 they land one projected grid step (32,16) apart.
    (k === '隔墙' && !(o.r % 2)) ||
    k === '木桥' ||
    (o.r % 2 && ['围栏', '椅', '桌', '书架', '工作台'].includes(k))
  stamp(name, w, h, bottom, mirror)
  if (o.drop) label('木 ×' + o.drop, bottom - h - 6)
  else if (caption) label(caption, bottom - h - 6)
  if (o.fire && k !== '篝火') stamp('flame-' + o.fire, 32, 44, 3)
}
function ground(m, q, i, plot) {
  const land = m.terrain?.[q]
  const water = land === '河流' || land === '湖泊'
  const type = plot
    ? plot.kind === '麦田'
      ? 'field'
      : 'grass-2'
    : m.wet[q]
      ? 'wet'
      : m.items[q]?.k === '石路'
        ? 'paving'
        : land === '沙地'
          ? 'sand'
          : land === '山岩'
            ? 'rock-base'
            : land === '泥土' || water
              ? 'soil'
              : m.inside
                ? world.map === 'vault'
                  ? 'slate'
                  : 'floor-oak-' + (i + 1)
                : world.map === 'wood'
                  ? 'forest-floor'
                  : world.map === 'ruin'
                    ? 'slate'
                    : 'grass-' + (i + 1)
  surface(type)
  if (water || land === '沙地') {
    ctx.save()
    tile('transparent')
    ctx.clip()
    const east = m.terrain[[q[0] + 1, q[1]]] === '河流'
    const texture = water
      ? land === '河流'
        ? 'water-flow'
        : 'water-calm'
      : east
        ? 'bank-straight'
        : 'shallows'
    stamp(
      texture,
      water ? 82 : 68,
      water ? 42 : 36,
      water ? 21 : 18,
      !east && !water,
    )
    ctx.restore()
  }
  if ($('grid').checked) {
    tile('transparent')
    ctx.strokeStyle = '#0c14152a'
    ctx.lineWidth = 1
    ctx.stroke()
  }
  if (plot) {
    if (plot.kind === '麦田') {
      const stage =
        plot.growth >= plot.mature
          ? 'wheat'
          : plot.growth
            ? 'wheat-young'
            : 'stubble'
      stamp(stage, stage === 'wheat-young' ? 30 : 56, 24 + plot.growth * 4, 12)
    } else stamp('pasture-' + plot.growth, 47, 14 + plot.growth * 9, 10)
  }
}
function paint() {
  if (!world) return
  const { p, m, time } = world
  const village = m.village
  if (
    menu.open &&
    !$('town').hidden &&
    $('society').dataset.tick !== String(time)
  ) {
    settlementInfo()
    $('society').dataset.tick = time
  }
  const scale = Number($('zoom').value)
  const W = (canvas.width = Math.round(canvas.clientWidth / scale)),
    H = (canvas.height = Math.round(canvas.clientHeight / scale))
  const night = time % 600 >= 400
  $('clock').textContent =
    (night ? '☾ 夜' : '☼ 昼') + '　世界 ' + time + ' s · ×3'
  $('live').textContent = $('network').hidden
    ? $('clock').textContent
    : '暂时离线'
  $('edit').hidden = !kind
  $('target').classList.toggle('editing', Boolean(kind))
  $('target').hidden = !kind && !hover && !selected
  $('stop').hidden = kind || !(journey || selected)
  $('more').hidden = kind || world.actions.length < 2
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
      (m.terrain && hover
        ? ' · ' + hover + ' ' + (m.terrain[hover] || '草地')
        : '')
    : [
        focus,
        o?.k ||
          m.ports[focus]?.name ||
          village?.plots[focus]?.kind ||
          m.terrain?.[focus] ||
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
  $('fire').hidden = kind || !fire
  if (fire) $('fire').textContent = '[Q] ' + fire.label + ' · ' + fire.target
  $('hint').textContent = fire
    ? ''
    : village && eq(p, m.spots.集市) && !village.grain
      ? '集市暂无粮食 · 等待农夫交粮'
      : village && eq(p, m.spots.集市) && !world.bag.石
        ? '换麦子需要石材 ×1'
        : world.tool === '水桶' && !world.bag.水 && !next
          ? '水桶已空 · 到井边补水'
          : world.tool === '火把'
            ? m.inside
              ? '室内禁火'
              : '身旁没有可点燃的干燥物件'
            : ''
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
      ground(m, q, i, village?.plots[q])
      if (!kind && (eq(hover, q) || eq(selected, q))) tile('#ffe3ac66')
      if (m.ports[q]) tile('#e3bc6044')
      visible.push({ X, Y, q, dx, dy })
    }
  if (night) {
    ctx.resetTransform()
    ctx.fillStyle = '#07163666'
    ctx.fillRect(0, 0, W, H)
  }
  for (const { X, Y, q, dx, dy } of visible) {
    ctx.setTransform(1, 0, 0, 1, X, Y)
    if (m.terrain?.[q] === '山岩') stamp('stone', 63, 45, 13)
    const object = m.items[q]
    if (m.walls[q] || (object && object.k !== '石路')) {
      ctx.save()
      if (dx + dy > 0 && dx === dy && dx + dy <= 5) ctx.globalAlpha = 0.42
      if (m.walls[q] || object.k === '门') masonry(m, q, object)
      else item(object)
      ctx.restore()
    }
    if (village) {
      for (const actor of [...village.residents, ...village.animals]) {
        if (!eq(actor.p, q)) continue
        ctx.save()
        if (eq(q, p)) ctx.translate(-20, 0)
        if (actor.id === 'ram')
          stamp(actor.activity === '觅食' ? 'sheep-se' : 'sheep-nw', 33, 32, 7)
        else
          stamp(
            actor.activity === '回家' ? 'farmer-nw' : 'farmer-se',
            24,
            55,
            6,
          )
        label(actor.name, eq(q, p) ? -76 : -57)
        ctx.restore()
      }
    }
    if (m.ports[q] && !eq(q, p)) label('◇ ' + m.ports[q].name, -16)
    if (eq(q, p)) {
      tile('#f6dba354')
      stamp('player-' + facing, 26, 58, 6)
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
    }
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
      $('network').hidden = false
      $('status').textContent = '服务端版本不匹配 · 请重启 V2 服务并刷新'
      return
    }
    if (!$('network').hidden || !world) {
      $('network').hidden = true
      $('status').textContent = ''
    }
    if (next.rev !== rev) {
      if (menu.open) closeMenu()
      journey = undefined
      clear()
    }
    catalog = next.catalog
    world = next
    if (
      menu.open &&
      !$('choices').hidden &&
      $('options').dataset.version !== JSON.stringify(world.actions)
    ) {
      closeMenu()
      $('status').textContent = '可用动作已变化，请重新选择'
    }
    if (next.rev !== rev) render()
    else paint()
  } catch {
    $('network').hidden = false
    $('live').textContent = '暂时离线'
    if (menu.open) closeMenu()
  }
}
await refresh()
setInterval(refresh, 1000)
