/**
 * 全局控件行为（原型逐字移植）：提示气泡（data-tip）、自绘下拉（.z-select）。
 * 这些行为以文档级监听器挂在根组件上，作用于 Vue 渲染的同一 DOM，
 * class/位置计算与原型完全一致，不改变任何视觉规则。
 */
import { onMounted, onBeforeUnmount } from 'vue'
import { closeFontPanel } from '../stores/ui'
import { createForm } from '../stores/catalog'
import { toast } from '../stores/ui'

const zxSelectBtn = (sel: Element) => sel.querySelector('.z-select-btn') as HTMLElement | null
const zxIsOpen = (sel: Element) => sel.classList.contains('open')

function zxCloseSelect(sel: Element) {
  sel.classList.remove('open', 'up')
  const b = zxSelectBtn(sel)
  if (b) b.setAttribute('aria-expanded', 'false')
  const h = sel.querySelector('.z-select-opt.is-hover')
  if (h) h.classList.remove('is-hover')
}
function zxCloseAllSelects(except?: Element) {
  document.querySelectorAll('.z-select.open').forEach((s) => { if (s !== except) zxCloseSelect(s) })
}
function zxOpenSelect(sel: Element) {
  zxCloseAllSelects(sel)
  const btn = zxSelectBtn(sel), menu = sel.querySelector('.z-select-menu') as HTMLElement | null
  if (!btn || !menu) return
  const r = btn.getBoundingClientRect(), gap = 6
  menu.style.width = Math.round(r.width) + 'px'
  menu.style.left = Math.round(r.left) + 'px'
  menu.style.top = Math.round(r.bottom + gap) + 'px'
  sel.classList.remove('up')
  sel.classList.add('open')
  btn.setAttribute('aria-expanded', 'true')
  const mh = menu.offsetHeight || 240
  if (r.bottom + gap + mh > window.innerHeight - 8 && r.top - gap - mh > 8) {
    menu.style.top = Math.round(r.top - gap - mh) + 'px'
    sel.classList.add('up')
  }
  const on = sel.querySelector('.z-select-opt[aria-selected="true"]')
  if (on) { on.classList.add('is-hover'); on.scrollIntoView({ block: 'nearest' }) }
}

/* ===== 提示气泡 ===== */
let zxTipEl: HTMLElement | null = null
function zxTipShow(el: Element) {
  const text = (el.getAttribute('data-tip') || '').trim()
  if (!text) return
  if (!zxTipEl) { zxTipEl = document.createElement('div'); zxTipEl.id = 'zx-tip'; document.body.appendChild(zxTipEl) }
  if (zxTipEl.textContent !== text) zxTipEl.textContent = text
  const r = el.getBoundingClientRect()
  if (!r.width && !r.height) return
  zxTipEl.className = ''
  zxTipEl.style.left = '-9999px'; zxTipEl.style.top = '0px'
  zxTipEl.classList.add('is-open')
  const tw = zxTipEl.offsetWidth, th = zxTipEl.offsetHeight
  let x = r.left + r.width / 2 - tw / 2
  x = Math.max(8, Math.min(x, window.innerWidth - tw - 8))
  let y = r.top - th - 10, below = false
  if (y < 8) { y = r.bottom + 10; below = true }
  if (y + th > window.innerHeight - 8) y = Math.max(8, window.innerHeight - th - 8)
  zxTipEl.style.left = Math.round(x) + 'px'
  zxTipEl.style.top = Math.round(y) + 'px'
  if (below) zxTipEl.classList.add('below')
}
function zxTipHide() { if (zxTipEl) zxTipEl.classList.remove('is-open') }

export function useGlobalBehaviors() {
  const cleanups: Array<() => void> = []
  const on = (target: Document | Window, type: string, fn: EventListener, capture = false) => {
    target.addEventListener(type, fn, capture)
    cleanups.push(() => target.removeEventListener(type, fn, capture))
  }

  onMounted(() => {
    // 提示气泡（原型 mouseover/mouseout/focusin/focusout/scroll/resize）
    on(document, 'mouseover', (e) => {
      const el = (e.target as Element).closest?.('[data-tip]')
      if (el) zxTipShow(el)
    })
    on(document, 'mouseout', (e) => {
      const el = (e.target as Element).closest?.('[data-tip]')
      if (!el) return
      const to = (e as MouseEvent).relatedTarget as Element | null
      if (to && el.contains(to)) return
      zxTipHide()
    })
    on(document, 'focusin', (e) => {
      const el = (e.target as Element).closest?.('[data-tip]')
      if (el) zxTipShow(el)
    })
    on(document, 'focusout', () => zxTipHide())
    on(window, 'scroll', () => { zxTipHide(); zxCloseAllSelects() }, true)
    on(window, 'resize', () => { zxTipHide(); zxCloseAllSelects() })

    // 自绘下拉：选择 / 开合 / 外点关闭（capture 点击，原型一致）
    // 过渡期：引擎页面（body 无 data-zx-vue-page 标记）由引擎自己的下拉处理器负责
    on(document, 'click', (e) => {
      if (!document.body.dataset.zxVuePage) return
      const t = e.target as Element
      const opt = t.closest('.z-select-opt') as HTMLElement | null
      if (opt) {
        const sel = opt.closest('.z-select') as HTMLElement
        const btn = zxSelectBtn(sel)
        const span = btn?.querySelector('span') as HTMLElement | null
        if (span) span.textContent = opt.dataset.val || opt.textContent!.trim()
        sel.querySelectorAll('.z-select-opt').forEach((o) => {
          o.setAttribute('aria-selected', o === opt ? 'true' : 'false')
          o.classList.remove('is-hover')
        })
        const nm = sel.dataset.name
        if (nm && nm.indexOf('__') !== 0 && nm in createForm) (createForm as any)[nm] = opt.dataset.val || opt.textContent!.trim()
        zxCloseSelect(sel)
        if (nm === '__sort') toast('已按「' + (opt.dataset.val || opt.textContent!.trim()) + '」排序 · 本地示例')
        e.preventDefault()
        return
      }
      const btn = t.closest('.z-select-btn')
      if (btn) {
        const sel = btn.closest('.z-select') as Element
        if (zxIsOpen(sel)) zxCloseSelect(sel)
        else zxOpenSelect(sel)
        e.preventDefault()
        return
      }
      if (!t.closest('.z-select')) zxCloseAllSelects()
    }, true)

    // 键盘导航（原型 keydown）
    on(document, 'keydown', (e) => {
      if (!document.body.dataset.zxVuePage) return
      const ke = e as KeyboardEvent
      const t = ke.target as Element
      const sel = t.closest && t.closest('.z-select')
      if (!sel) {
        if (ke.key === 'Escape' && document.querySelector('.z-select.open')) zxCloseAllSelects()
        return
      }
      const btn = zxSelectBtn(sel)
      const opts = [].slice.call(sel.querySelectorAll('.z-select-opt')) as HTMLElement[]
      const cur = (sel.querySelector('.z-select-opt.is-hover') || sel.querySelector('.z-select-opt[aria-selected="true"]')) as HTMLElement | null
      if (ke.key === 'Escape') {
        if (zxIsOpen(sel)) { zxCloseSelect(sel); btn?.focus(); e.preventDefault() }
        return
      }
      if (ke.key === 'ArrowDown' || ke.key === 'ArrowUp') {
        e.preventDefault()
        if (!zxIsOpen(sel)) { zxOpenSelect(sel); return }
        let i = opts.indexOf(cur!)
        i = ke.key === 'ArrowDown' ? Math.min(opts.length - 1, i + 1) : Math.max(0, i - 1)
        opts.forEach((o) => o.classList.remove('is-hover'))
        if (opts[i]) { opts[i].classList.add('is-hover'); opts[i].scrollIntoView({ block: 'nearest' }) }
        return
      }
      if (ke.key === 'Enter' || ke.key === ' ') {
        e.preventDefault()
        if (zxIsOpen(sel)) {
          if (cur && cur.classList.contains('z-select-opt')) cur.click()
          else zxCloseSelect(sel)
        } else zxOpenSelect(sel)
      }
    })

    // 字体面板：点击外部关闭
    on(document, 'click', (e) => {
      const t = e.target as Element
      if (t.closest('.zx-font-panel') || t.closest('.zx-font-switch')) return
      closeFontPanel()
    })

    // data-state 输入写回（原型 input 监听：state[x.dataset.state]=x.value）
    on(document, 'input', (e) => {
      const x = e.target as HTMLElement
      const nm = x.dataset?.state
      if (nm && nm in createForm) (createForm as any)[nm] = (x as HTMLInputElement).value
    })
  })

  onBeforeUnmount(() => cleanups.forEach((fn) => fn()))
}
