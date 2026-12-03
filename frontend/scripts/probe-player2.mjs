// 对比 Vue 版与引擎版播放器 DOM：同一页面先存 Vue 渲染结果，
// 再移除 data-zx-vue-page 标记并调用引擎 render()，取得引擎 DOM 后对比。
import { chromium } from 'playwright'
import fs from 'node:fs'

const browser = await chromium.launch({
  executablePath: process.env.ZX_CHROMIUM_PATH || undefined,
  headless: true,
})
const page = await browser.newPage({ viewport: { width: 1440, height: 900 } })
page.on('pageerror', (e) => console.log('PAGEERROR', String(e).slice(0, 300)))
await page.goto('http://127.0.0.1:5180/#player', { waitUntil: 'load' })
await page.waitForTimeout(1200)

const vueHtml = await page.evaluate(() => document.querySelector('.z-fullplayer')?.outerHTML || '')
await page.evaluate(() => {
  delete document.body.dataset.zxVuePage
  window.__ZX_ENGINE__.render()
})
await page.waitForTimeout(400)
const engineHtml = await page.evaluate(() => document.querySelector('.z-fullplayer')?.outerHTML || '')
fs.writeFileSync('_vue_player.html', vueHtml)
fs.writeFileSync('_engine_player.html', engineHtml)
console.log('vue-len', vueHtml.length, 'engine-len', engineHtml.length)
await browser.close()
