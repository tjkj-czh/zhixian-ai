/**
 * 全站 UI 服务：toast / toastTop / dialog / 字体面板。
 * 这些浮层元素与原型输出逐字一致（.toast / .toast-top / #zx-font-panel）。
 */
import { ref } from 'vue'
import { ICON_PATHS } from '../lib/icons'

/** 原型 I()：图标 HTML 字符串（用于 dialog 正文等纯文本组装场景） */
export function zIcon(n: string) {
  return `<svg class="icon" viewBox="0 0 24 24" aria-hidden="true"><path d="${ICON_PATHS[n] || ICON_PATHS.music}"/></svg>`
}
/** 原型 B()：按钮 HTML 字符串 */
export function zBtn(t: string, action: string, i?: string, cls = '') {
  return `<button class="${cls}" data-action="${action}">${i ? zIcon(i) : ''}${t}</button>`
}

function spawnToast(cls: string, text: string, ms: number) {
  document.querySelector('.' + cls)?.remove()
  const el = document.createElement('div')
  el.className = cls
  if (cls === 'toast-top') el.setAttribute('role', 'alert')
  el.textContent = text
  document.body.append(el)
  setTimeout(() => el.remove(), ms)
}

/** 普通提示（原型 toast()） */
export function toast(t: string) {
  spawnToast('toast', t, 2800)
}

/** 会话失效等需要立刻被看到的提示（原型 toastTop()，样式在 login-modal.css） */
export function toastTop(t: string) {
  spawnToast('toast-top', t, 3600)
}

/** 原型 dialog()：复用 index.html 的 <dialog id="dialog"> */
export function dialog(title: string, trustedBody: string) {
  const d = document.getElementById('dialog') as HTMLDialogElement | null
  if (!d) return
  d.innerHTML =
    `<div class="row between"><h2></h2><button class="ghost" data-action="close"><svg class="icon" viewBox="0 0 24 24" aria-hidden="true"><path d="M5 5l14 14M19 5 5 19"/></svg></button></div>` +
    `<div class="zx-dialog-body">${trustedBody}</div>`
  d.querySelector('h2')!.textContent = title
  d.querySelector('[data-action="close"]')?.addEventListener('click', () => d.close())
  if (!d.open) d.showModal()
}

/* ===== 本地字体库（12 款，离线可用，localStorage 记忆；非敏感偏好，允许持久化） ===== */
export const ZX_FONTS = [
  { k: 'wenkai', n: '霞鹜文楷', f: 'zxWenKai', tip: '温润楷体 · 默认推荐' },
  { k: 'serif', n: '思源宋体', f: 'zxSerif', tip: '端庄宋体 · 通用易读' },
  { k: 'sans', n: '思源黑体', f: 'zxSans', tip: '现代黑体 · 清爽易读' },
  { k: 'mashan', n: '马善政楷书', f: 'zxMaShan', tip: '毛笔楷书 · 飘逸' },
  { k: 'xiaowei', n: '站酷小薇', f: 'zxXiaoWei', tip: '文艺宋体 · 雅致' },
  { k: 'huangyou', n: '庆科黄油', f: 'zxHuangYou', tip: '圆润标题体 · 活泼' },
  { k: 'kuaile', n: '站酷快乐', f: 'zxKuaiLe', tip: '手写快乐体 · 轻松' },
  { k: 'longcang', n: '龙藏体', f: 'zxLongCang', tip: '行书 · 潇洒连笔' },
  { k: 'zhimang', n: '志莽行书', f: 'zxZhiMang', tip: '行草 · 大气奔放' },
  { k: 'maocao', n: '刘建毛草', f: 'zxMaoCao', tip: '草书 · 艺术装饰' },
]
export const zxFontName = (k: string) => (ZX_FONTS.find((f) => f.k === k) || ZX_FONTS[0]).n

export function zxFontApply(k: string) {
  const f = ZX_FONTS.find((x) => x.k === k) || ZX_FONTS[0]
  const stack = "'" + f.f + "','Microsoft YaHei','PingFang SC',sans-serif"
  const r = document.documentElement.style
  r.setProperty('--zx-calligraphy', stack)
  r.setProperty('--zx-serif', stack)
  r.setProperty('--zx-sans', stack)
  document.body.setAttribute('data-font', f.k)
  try { localStorage.setItem('zx-font', f.k) } catch {}
  const cur = document.getElementById('zxFontCur')
  if (cur) cur.textContent = f.n
}

export function zxFontBoot() {
  let k = 'wenkai'
  try { k = localStorage.getItem('zx-font') || 'wenkai' } catch {}
  if (!ZX_FONTS.some((f) => f.k === k)) k = 'wenkai'
  zxFontApply(k)
}

/** 字体面板开合状态（Vue Teleport 渲染，DOM 与原型一致） */
export const fontPanelAnchor = ref<HTMLElement | null>(null)
export const fontPanelOpen = ref(false)

export function openFontPanel(anchor: HTMLElement) {
  fontPanelAnchor.value = anchor
  fontPanelOpen.value = true
}
export function closeFontPanel() {
  fontPanelOpen.value = false
}
