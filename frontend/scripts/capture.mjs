// 视觉基线采集：对当前入口逐页截图，供 Vue 版做像素级 1:1 对比。
// 用法: node scripts/capture.mjs <outDir> [baseURL]
import { chromium } from 'playwright'
import fs from 'node:fs'
import path from 'node:path'
import crypto from 'node:crypto'

const outDir = process.argv[2] || 'baseline'
const baseURL = process.argv[3] || 'http://127.0.0.1:5180'
const only = (process.env.ZX_PAGES || '').split(',').filter(Boolean)

const CORE = [
  'home', 'discover', 'explore', 'landing', 'home-compact',
  'library', 'playlist', 'player', 'player-night', 'search',
  'create', 'voice', 'profile', 'member', 'admin',
]
const PAGES = only.length ? only : CORE
const ADMIN_PAGES = new Set(['admin', 'users', 'models', 'agents', 'tasks', 'gpu', 'rights', 'billing', 'sys'])
const VIEWPORTS = [
  { name: 'desktop', width: 1440, height: 900 },
  { name: 'mobile', width: 390, height: 844 },
]

fs.mkdirSync(outDir, { recursive: true })
const browser = await chromium.launch({
  executablePath: process.env.ZX_CHROMIUM_PATH || undefined,
  headless: true,
  args: ['--force-color-profile=srgb', '--disable-lcd-text'],
})

const manifest = {}
for (const vp of VIEWPORTS) {
  for (const pageName of PAGES) {
    const context = await browser.newContext({
      viewport: { width: vp.width, height: vp.height },
      deviceScaleFactor: 1,
      colorScheme: 'light',
      reducedMotion: 'reduce',
    })
    const page = await context.newPage()
    const entry = ADMIN_PAGES.has(pageName) ? '/admin.html' : '/'
    const url = `${baseURL}${entry}#${pageName}`
    try {
      await page.goto(url, { waitUntil: 'load', timeout: 20000 })
      await page.evaluate(() => document.fonts.ready)
      await page.waitForTimeout(350)
      const file = path.join(outDir, `${vp.name}-${pageName}.png`)
      await page.screenshot({ path: file, animations: 'disabled' })
      const buf = fs.readFileSync(file)
      manifest[`${vp.name}-${pageName}`] = {
        sha256: crypto.createHash('sha256').update(buf).digest('hex'),
        bytes: buf.length,
      }
    } catch (err) {
      manifest[`${vp.name}-${pageName}`] = { error: String(err).slice(0, 200) }
    }
    await context.close()
  }
}
fs.writeFileSync(path.join(outDir, 'manifest.json'), JSON.stringify(manifest, null, 2) + '\n')
await browser.close()
console.log('CAPTURED', outDir, Object.keys(manifest).length)
