// 引擎接管渲染后的播放器几何探针（对照 Vue 版 probe-player.mjs 的数值）。
import { chromium } from 'playwright'

const browser = await chromium.launch({
  executablePath: process.env.ZX_CHROMIUM_PATH || undefined,
  headless: true,
})
const page = await browser.newPage({ viewport: { width: 1440, height: 900 } })
await page.goto('http://127.0.0.1:5180/#player', { waitUntil: 'load' })
await page.waitForTimeout(1200)
await page.evaluate(() => {
  delete document.body.dataset.zxVuePage
  window.__ZX_ENGINE__.render()
})
await page.waitForTimeout(400)
const info = await page.evaluate(() => {
  const q = (s) => document.querySelector(s)
  const rect = (s) => {
    const el = q(s)
    if (!el) return null
    const r = el.getBoundingClientRect()
    return { top: Math.round(r.top), h: Math.round(r.height), w: Math.round(r.width) }
  }
  return {
    playerTop: rect('.z-player-top'),
    albumLarge: rect('.z-album-large'),
    playerInfo: rect('.z-player-info'),
    lyricsPanel: rect('.z-lyrics-panel'),
    fullControls: rect('.z-full-controls'),
    related: rect('.z-related'),
    lyricPanelChildren: [...(q('.z-lyrics-panel')?.children || [])].map((c) => c.tagName + '.' + c.className + ' h=' + Math.round(c.getBoundingClientRect().height)),
  }
})
console.log(JSON.stringify(info, null, 2))
await browser.close()
