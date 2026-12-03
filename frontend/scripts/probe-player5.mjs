// 深挖 .z-full-controls / .z-player-top 的布局计算属性差异。
import { chromium } from 'playwright'

const browser = await chromium.launch({
  executablePath: process.env.ZX_CHROMIUM_PATH || undefined,
  headless: true,
})
const page = await browser.newPage({ viewport: { width: 1440, height: 900 } })
await page.goto('http://127.0.0.1:5180/#player', { waitUntil: 'load' })
await page.waitForTimeout(1200)

const grab = () => page.evaluate(() => {
  const q = (s) => document.querySelector(s)
  const rect = (s) => {
    const el = q(s)
    if (!el) return null
    const r = el.getBoundingClientRect()
    return { top: Math.round(r.top), h: Math.round(r.height), w: Math.round(r.width), left: Math.round(r.left) }
  }
  const cs = (s, props) => {
    const el = q(s)
    if (!el) return null
    const c = getComputedStyle(el)
    return Object.fromEntries(props.map((p) => [p, c[p]]))
  }
  const P = ['position', 'marginTop', 'marginBottom', 'width', 'display', 'gridTemplateColumns', 'gridTemplateRows', 'gridColumn', 'gridRow', 'height', 'minHeight', 'flexBasis', 'alignSelf', 'gridColumnStart', 'gridColumnEnd']
  return {
    rect_fullplayer: rect('.z-fullplayer'),
    rect_top: rect('.z-player-top'),
    rect_controls: rect('.z-full-controls'),
    rect_related: rect('.z-related'),
    cs_fullplayer: cs('.z-fullplayer', P),
    cs_top: cs('.z-player-top', P),
    cs_controls: cs('.z-full-controls', P),
    cs_related: cs('.z-related', P),
    cs_lyrics: cs('.z-lyrics-panel', P),
    rect_lyrics: rect('.z-lyrics-panel'),
  }
})

console.log('VUE:', JSON.stringify(await grab(), null, 1))
await page.evaluate(() => {
  delete document.body.dataset.zxVuePage
  window.__ZX_ENGINE__.render()
})
await page.waitForTimeout(400)
console.log('ENGINE:', JSON.stringify(await grab(), null, 1))
await browser.close()
