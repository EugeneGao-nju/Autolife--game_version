type Feature = 'world' | 'archive' | 'records' | 'audio'
type Status = {status: 'unavailable'; detail: string}
const get = <T extends HTMLElement>(id: string) => document.getElementById(id) as T
const HUD_KEY = 'autolife-preview-hud-v1'

export function installShell(canvas:HTMLCanvasElement, cancelRoute:()=>void, retry:()=>Promise<void>) {
  const start = get<HTMLDialogElement>('launch')
  const menu = get<HTMLDialogElement>('front-menu')
  const shelf = get<HTMLDialogElement>('shelf')
  const shell = get('game-shell')
  const recovery = get('recovery')
  const connection = get('connection')
  const hud = get<HTMLSelectElement>('hud-setting')
  const menuButtons = Array.from(menu.querySelectorAll<HTMLButtonElement>('button[data-panel]'))
  let panelVersion = 0
  const focusCanvas = ()=>canvas.focus({preventScroll:true})
  try {hud.value=localStorage.getItem(HUD_KEY)==='immersive'?'immersive':'standard'} catch {}
  shell.dataset.hud=hud.value
  hud.addEventListener('change',()=>{
    shell.dataset.hud=hud.value
    try {localStorage.setItem(HUD_KEY,hud.value)} catch {}
  })

  async function showStatuses() {
    const version = ++panelVersion
    const entries = Array.from(menu.querySelectorAll<HTMLElement>('[data-panel-status]'))
    entries.forEach(el=>{el.textContent='读取功能状态中'})
    try {
      const response=await fetch('/play/panels',{cache:'no-store',signal:AbortSignal.timeout(3000)})
      if (!response.ok) throw Error('无法读取状态')
      const data=await response.json() as Record<Feature,Status>
      if (version!==panelVersion || !menu.open) return
      entries.forEach(el=>{
        const status=data[el.dataset.panelStatus as Feature]
        el.textContent=status?.status==='unavailable' && typeof status.detail==='string'
          ? status.detail : '服务未返回可用状态。'
      })
    } catch {
      if (version===panelVersion && menu.open) entries.forEach(el=>{el.textContent='无法读取功能状态。请关闭菜单后重试。'})
    }
  }
  function openMenu() {
    if (menu.open || shelf.open || start.open) return
    cancelRoute()
    menu.showModal()
    void showStatuses()
  }
  get('open-menu').addEventListener('click',openMenu)
  get('close-menu').addEventListener('click',()=>menu.close())
  menu.addEventListener('close',()=>{panelVersion++;focusCanvas()})
  menuButtons.forEach(button=>{
    button.addEventListener('click',()=>{
      menuButtons.forEach(item=>{
        const active = item===button
        item.setAttribute('aria-pressed',String(active))
        get(item.getAttribute('aria-controls')!).hidden = !active
      })
    })
  })
  document.addEventListener('keydown',event=>{
    if (event.defaultPrevented || event.repeat || event.altKey || event.ctrlKey || event.metaKey ||
        event.key.toLowerCase()!=='m' || start.open || shelf.open ||
        event.target instanceof HTMLElement && event.target.matches('select,input,textarea')) return
    event.preventDefault()
    if (menu.open) menu.close()
    else openMenu()
  })
  get('enter-game').addEventListener('click',()=>{
    const shouldRetry = !recovery.hidden
    start.close()
    focusCanvas()
    if (shouldRetry) void retry()
  })
  get('return-launch').addEventListener('click',()=>{
    cancelRoute()
    if (!start.open) start.showModal()
  })
  start.addEventListener('cancel',event=>event.preventDefault())
  start.showModal()
  return {
    modalOpen:()=>start.open || menu.open,
    connected(writable:boolean) {
      connection.textContent = writable?'已连接':'只读'
      recovery.hidden = true
    },
    failed(text:string) {
      cancelRoute()
      connection.textContent = '连接未确认'
      get('recovery-status').textContent=text
      recovery.hidden = false
    }
  }
}
