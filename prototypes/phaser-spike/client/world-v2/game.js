import { drawTree } from './trees.js'
import { artNames } from './art.js'
const sprites = {}
await Promise.all(
  ['bookshelf', 'desk', 'lamp-off', 'lamp-on'].map(async (name) => {
    const img = new Image()
    img.src = '/' + name + '.png'
    await img.decode()
    sprites[name] = img
  }),
)
// These PNGs are optional. A missing cut must not block controls or save loading.
const art = new Map()
Promise.allSettled(artNames.map(async (name) => {
  const img = new Image()
  img.src = '/gpt/' + name + '.png'
  await img.decode()
  art.set(name, img)
})).then(() => {
  icons.clear()
  if (world) {
    render()
    paint()
  }
})
const $ = (id) => document.getElementById(id),
  canvas = document.querySelector('canvas')
let ctx = canvas.getContext('2d')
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
    const symbol = document.createElement('i')
    symbol.setAttribute('aria-hidden', 'true')
    symbol.textContent =
      { 木: '♧', 石: '◆', 水: '◊', 板: '▤', 纤维: '≋', 麦子: '♨' }[name] || '✿'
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
// Pixel sizes in the existing 64×32 grid. Anchor at the foot of the sprite,
// not its visual centre. The host retains all hit-testing and collision rules.
const props = {
  集市摊位: ['market', 66, 56, 12, '集市'],
  隔墙: ['partition', 53, 49, 12],
  仓库: ['warehouse', 75, 72, 15, '仓库'],
  住宅: ['cottage', 70, 64, 14, '住宅'],
  木桥: ['bridge-straight', 86, 53, 23],
  围栏: ['wood-fence', 55, 36, 12],
  小树: ['oak-small', 54, 67, 8],
  大树: ['oak-large', 93, 94, 10],
  树桩: ['stump', 37, 24, 8],
  木堆: ['wood', 41, 31, 9],
  石堆: ['stone', 45, 33, 9, '石堆'],
  玫瑰: ['rose', 45, 34, 10],
}
function stamp(name, w, h, bottom, mirror = false) {
  const image = art.get(name)
  if (!image) return false
  ctx.save()
  if (mirror) ctx.scale(-1, 1)
  ctx.drawImage(image, -Math.round(w / 2), bottom - h, w, h)
  ctx.restore()
  return true
}
function drawProp(o, d) {
  const spec = props[o.k]
  if (!spec || (d?.grow && o.age < d.grow)) return false
  const [name, w, h, bottom, caption] = spec
  // The river runs along Y. A bridge crosses along X, independent of tool rotation.
  const mirror = o.k === '木桥' || (o.r % 2 && ['围栏', '隔墙'].includes(o.k))
  if (!stamp(name, w, h, bottom, mirror)) return false
  if (o.drop) label('木 ×' + o.drop, bottom - h - 6)
  else if (caption) label(caption, bottom - h - 6)
  return true
}
function item(o) {
  const k = o.k,
    d = catalog[k]
  if (o.lit || o.fire) glow()
  if (drawProp(o, d)) {
    if (o.fire) label('🔥 ' + o.fire, -55)
    return
  }
  if (k === '集市摊位') {
    block(18, '#bd9259', '#8d5939', '#543e32', 25)
    poly('#974739', [-29, -36], [0, -52], [29, -36], [0, -20])
    label('集市', -60)
  } else if (k === '隔墙') {
    block(32, '#a6a293', '#68645f', '#45423e', 26)
  } else if (k === '木桥') {
    for (let i = -2; i <= 2; i++) {
      const x = 11 * i,
        y = x / 2
      poly(
        i % 2 ? '#b18351' : '#c99b65',
        [x - 20, y + 5],
        [x + 10, y - 10],
        [x + 20, y - 5],
        [x - 10, y + 10],
      )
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
const terrainColors = {
  河流: '#286983',
  湖泊: '#225871',
  山岩: '#555658',
  沙地: '#b59a6d',
  泥土: '#795941',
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
      const land = m.terrain?.[q]
      const water = land === '河流' || land === '湖泊'
      tile(
        terrainColors[land] ||
          (m.wet[q]
            ? '#34616b'
            : m.inside
              ? ['#614f42', '#685645', '#625144', '#695849'][i]
              : ['#474d3b', '#4d5340', '#444b39', '#505440'][i]),
      )
      // Clip to the current diamond so water never bleeds onto a walkable cell.
      const texture = land === '河流' ? 'water-flow'
        : land === '湖泊' ? 'water-calm'
          : land === '沙地' ? (m.terrain[[x + 1, y]] === '河流' ? 'bank-straight' : 'shallows')
            : land === '泥土' && [[1, 0], [-1, 0], [0, 1], [0, -1]].some(
              ([ox, oy]) => m.terrain[[x + ox, y + oy]] === '湖泊',
            ) ? 'bank-straight' : null
      if (art.has(texture)) {
        ctx.save()
        ctx.clip()
        stamp(texture, 68, 36, 18, texture === 'shallows')
        ctx.restore()
      } else if (water) {
        const offset = (i - 2) * 4
        poly(
          '#80bdc6',
          [offset - 8, 2],
          [offset + 4, -4],
          [offset + 8, -4],
          [offset - 4, 2],
        )
      }
      if (!land && !m.inside && i % 2) {
        poly('#89926b55', [-7, 5], [-11, -2], [-6, 3], [-3, -4], [-4, 4])
      }
      ctx.strokeStyle = '#0c14152a'
      ctx.lineWidth = 1
      if ($('grid').checked) ctx.stroke()
      const plot = village?.plots[q]
      if (plot) {
        tile(plot.kind === '麦田' ? '#795839' : '#54713b')
        const ripe = plot.growth >= plot.mature
        if (plot.kind !== '麦田' || !stamp(ripe ? 'wheat' : 'stubble', 59, ripe ? 43 : 30, 14)) {
          ctx.fillStyle = plot.kind === '麦田' ? '#e9bc62' : '#add469'
          for (let i = -2; i <= 2; i++)
            ctx.fillRect(i * 7, 3 - Math.abs(i), 3, -3 * plot.growth)
        }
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
    if (m.terrain?.[q] === '山岩' && !stamp('stone', 63, 45, 13)) {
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
          poly('#426777', [-10, 3], [0, -31], [10, 3])
          ctx.fillStyle = '#dfb487'
          ctx.fillRect(-6, -37, 12, 12)
        }
        label(actor.name, eq(q, p) ? -76 : -43)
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
