// 对比 Vue / 引擎两版 .z-fullplayer 的计算样式与网格参数。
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
  const cs = (s) => {
    const el = q(s)
    if (!el) return null
    const c = getComputedStyle(el)
    return { display: c.display, cols: c.gridTemplateColumns, rows: c.gridTemplateRows, gap: c.gap }
  }
  const item = (s) => {
    const el = q(s)
    if (!el) return null
    const c = getComputedStyle(el)
    return { col: c.gridColumn, row: c.gridRow, alignSelf: c.alignSelf }
  }
  return {
    fp: cs('.z-fullplayer'),
    top: item('.z-player-top'),
    controls: item('.z-full-controls'),
    related: item('.z-related'),
    lyrics: item('.z-lyrics-panel'),
    bodyClass: document.body.className,
    appClass: q('#app > .z-app')?.className,
  }
})

console.log('VUE:', JSON.stringify(await grab(), null, 2))
await page.evaluate(() => {
  delete document.body.dataset.zxVuePage
  window.__ZX_ENGINE__.render()
})
await page.waitForTimeout(400)
console.log('ENGINE:', JSON.stringify(await grab(), null, 2))
await browser.close()
