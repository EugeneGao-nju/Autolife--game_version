import { apply, catalog, capacity, initial } from './world-v2.mjs'

export function experiment() {
  const s = initial()
  s.map = 'town'
  return enableCreative(s)
}

export function enableCreative(s) {
  s.tier = 5
  s.grant.creative = true
  s.grant.scope = ['town']
  s.grant.ops = ['edit', 'undo']
  return s
}

// The host lends its construction tools. The camera anchor remains reserved.
export function observe(s) {
  const m = s.maps[s.map]
  return structuredClone({
    map: s.map, rev: s.rev, time: s.time, tier: s.tier,
    creative: true, materials: s.bag, capacity: capacity(s),
    size: [m.w, m.h], reserved: [String(s.p), ...Object.keys(m.walls),
      ...Object.keys(m.ports), ...Object.keys(m.closed)],
    objects: Object.values(m.items).map(({ k, p, r }) => [k, p, r]),
    parts: Object.fromEntries(Object.entries(catalog).filter(
      ([k, d]) => d.tier <= s.tier && s.grant.types.includes(k))),
    canUndo: Boolean(s.undo),
    protocol: { mode: ['observe', 'wait', 'preview', 'commit'],
      action: { op: ['edit', 'undo'], rev: s.rev }, editFields: ['kind', 'cells', 'r'] },
    usage: '聚落实验区远程工具。可不操作。坐标从 0 开始。每次 edit 选一种部件或移动、拆除，cells 为 非空坐标列表，无建造配额，不消耗材料，r 为 0–3。移动另给 from 和单个目标。undo 尝试撤销。预览不会生效。',
  })
}

export function handle(s, line, commit) {
  try {
    const { mode, action } = JSON.parse(line)
    if (mode === 'observe') return observe(s)
    if (mode === 'wait') return { rev: s.rev, saved: false }
    if (!['preview', 'commit'].includes(mode) ||
        !['edit', 'undo'].includes(action?.op)) throw Error('仅开放建造和撤销')
    const result = apply(s, action)
    if (action.op === 'edit') result.s.camera = action.cells[0]
    if (mode === 'commit') commit(result.s, action)
    return {
      saved: mode === 'commit', rev: mode === 'commit' ? result.s.rev : s.rev,
      tier: result.s.tier, materials: result.s.bag, capacity: capacity(result.s),
    }
  } catch (e) {
    return { saved: false, rev: s.rev, error: e instanceof SyntaxError
      ? 'JSON 格式错误' : e.code ? '保存失败' : e.message }
  }
}
