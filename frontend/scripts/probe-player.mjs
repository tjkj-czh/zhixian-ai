// 播放器页 DOM 结构探针：定位 Vue 版与原型的高度/结构差异。
import { chromium } from 'playwright'

const browser = await chromium.launch({
  executablePath: process.env.ZX_CHROMIUM_PATH || undefined,
  headless: true,
})
const page = await browser.newPage({ viewport: { width: 1440, height: 900 } })
page.on('pageerror', (e) => console.log('PAGEERROR', String(e).slice(0, 300)))
await page.goto('http://127.0.0.1:5180/#player', { waitUntil: 'load' })
await page.waitForTimeout(1200)

const info = await page.evaluate(() => {
  const q = (s) => document.querySelector(s)
  const rect = (s) => {
    const el = q(s)
    if (!el) return null
    const r = el.getBoundingClientRect()
    return { top: Math.round(r.top), h: Math.round(r.height), w: Math.round(r.width) }
  }
  const fp = q('.z-fullplayer')
  return {
    playerTop: rect('.z-player-top'),
    albumLarge: rect('.z-album-large'),
    playerInfo: rect('.z-player-info'),
    lyricsPanel: rect('.z-lyrics-panel'),
    fullControls: rect('.z-full-controls'),
    related: rect('.z-related'),
    fullplayer: rect('.z-fullplayer'),
    playerTopChildren: q('.z-player-top') ? [...q('.z-player-top').children].map((c) => c.tagName + '.' + c.className) : null,
    infoChildren: q('.z-player-info') ? [...q('.z-player-info').children].map((c) => c.tagName + '.' + c.className + ':' + (c.textContent || '').slice(0, 16)) : null,
    lyricCount: document.querySelectorAll('.z-lyric-lines button').length,
    fpChildren: fp ? [...fp.children].map((c) => c.tagName + '.' + c.className) : null,
  }
})
console.log(JSON.stringify(info, null, 2))
await browser.close()
