// 视觉基线采集：对当前入口逐页截图，供 Vue 版做像素级 1:1 对比。
// 用法: node scripts/capture.mjs <outDir> [baseURL]
import { chromium } from 'playwright'
import fs from 'node:fs'
import path from 'node:path'
import crypto from 'node:crypto'

const outDir = process.argv[2] || 'baseline'
const baseURL = process.argv[3] || 'http://127.0.0.1:5180'
const only = (process.env.ZX_PAGES || '').split(',').filter(Boolean)
const requireDist = process.env.ZX_CAPTURE_DIST === '1'

const CORE = [
  'home', 'discover', 'explore', 'landing', 'home-compact',
  'library', 'playlist', 'player', 'player-night', 'search',
  'create', 'voice', 'profile', 'member', 'admin',
]
// 全部 37 页（P0-00 §2.9：视觉回归必须覆盖现有全部页面）
const ALL_PAGES = [
  ...CORE,
  'test', 'report', 'recommend', 'create-chat', 'plan', 'lyrics',
  'compose', 'arrange', 'sing', 'studio', 'projects',
  'albums', 'history', 'favorites',
  'users', 'models', 'agents', 'tasks', 'gpu', 'rights', 'billing', 'sys',
]
const PAGES = only.length ? only : process.env.ZX_ALL_PAGES ? ALL_PAGES : CORE
const ADMIN_PAGES = new Set(['admin', 'users', 'models', 'agents', 'tasks', 'gpu', 'rights', 'billing', 'sys'])
// 五种标准视口（P0-00 §2.9）；ZX_VIEWPORTS=core 时退回原双视口
const VIEWPORTS_ALL = [
  { name: '1920', width: 1920, height: 1080 },
  { name: '1440', width: 1440, height: 900 },
  { name: '1366', width: 1366, height: 768 },
  { name: '768', width: 768, height: 1024 },
  { name: '390', width: 390, height: 844 },
]
const VIEWPORTS_CORE = [
  { name: 'desktop', width: 1440, height: 900 },
  { name: 'mobile', width: 390, height: 844 },
]
const VIEWPORTS = process.env.ZX_VIEWPORTS === 'core' ? VIEWPORTS_CORE : VIEWPORTS_ALL
// 登录态注入（Vue 应用：POST /auth/login 建立 HttpOnly Refresh Cookie，
// 重新加载后应用经 /auth/refresh 恢复内存会话；引擎时代用的 localStorage 注入已废弃）
const LOGIN_USER = process.env.ZX_LOGIN_USER || ''
const LOGIN_PASS = process.env.ZX_LOGIN_PASS || ''

fs.mkdirSync(outDir, { recursive: true })
const browser = await chromium.launch({
  executablePath: process.env.ZX_CHROMIUM_PATH || undefined,
  headless: true,
  args: ['--force-color-profile=srgb', '--disable-lcd-text'],
})

const manifestPath = path.join(outDir, 'manifest.json')
let manifest = {}
try { manifest = JSON.parse(fs.readFileSync(manifestPath, 'utf8')) } catch { /* 首次运行 */ }
for (const vp of VIEWPORTS) {
  for (const pageName of PAGES) {
    // 登录态整页重试：全量跑时后端可能对 /auth/login 或页面引导期的 /auth/refresh
    // 限流，表现为截图时页面仍是未登录/门禁态（暗色页）。用「布局壳已渲染」作为
    // 采集成功判据，未达标则退避后重建上下文重试，避免假差异污染对比。
    let captured = false
    for (let attempt = 0; attempt < 3 && !captured; attempt++) {
      if (attempt > 0) await new Promise((r) => setTimeout(r, 2000 * attempt))
      const context = await browser.newContext({
        viewport: { width: vp.width, height: vp.height },
        deviceScaleFactor: 1,
        colorScheme: 'light',
        reducedMotion: 'reduce',
      })
      try {
        if (LOGIN_USER) {
          // 通过 Playwright API 请求上下文预登录：Cookie 写入浏览器上下文，
          // 随后的页面加载中 Vue bootstrap（/auth/refresh）即可恢复会话。
          // （不能先 goto 再页内 fetch 后重复 goto：同 URL 的二次 goto 是同文档导航，不会重载页面。）
          let loginOk = false
          for (let li = 0; li < 3 && !loginOk; li++) {
            if (li > 0) await new Promise((r) => setTimeout(r, 1500 * li))
            const loginRes = await context.request.post(baseURL + '/api/v1/auth/login', {
              data: { username: LOGIN_USER, password: LOGIN_PASS },
              headers: { 'Content-Type': 'application/json' },
            })
            loginOk = loginRes.ok()
            if (!loginOk) console.error('LOGIN-FAIL', pageName, loginRes.status(), `attempt ${li + 1}`)
          }
          if (!loginOk) continue
        }
        const page = await context.newPage()
        const entry = ADMIN_PAGES.has(pageName) ? '/admin.html' : '/'
        const url = `${baseURL}${entry}#${pageName}`
        await page.goto(url, { waitUntil: 'load', timeout: 20000 })
        await page.evaluate(() => document.fonts.ready)
        if (LOGIN_USER) {
          // 等待认证引导（/auth/refresh + /auth/me）完成：登录后布局壳出现。
          await page.waitForSelector('.z-top, header.header', { timeout: 10000 }).catch(() => {})
          await page.waitForTimeout(400)
          // 会话降级检测：布局壳未出现（仍在门禁/未登录态）→ 本次采集作废重试。
          const shellOk = await page.evaluate(() =>
            document.body.classList.contains('zx-reference')
            || !!document.querySelector('header.header'))
          if (!shellOk) { console.error('SESSION-DEGRADED', pageName, `attempt ${attempt + 1}`); continue }
        } else {
          await page.waitForTimeout(350)
        }
        if (requireDist) {
          const route = await page.evaluate(() => ({
            vuePage: document.body.dataset.zxVuePage,
            bundle: document.querySelector('script[type="module"][src^="/assets/main-"]')?.getAttribute('src'),
            activeLayout: Boolean(document.querySelector('#vue-root .z-top, #vue-root header.header')),
          }))
          if (route.vuePage !== pageName || !route.bundle || !route.activeLayout) {
            throw new Error('Formal Vue route could not be verified: ' + JSON.stringify(route))
          }
          await page.evaluate(() => {
            const visible = [...document.images].filter((image) => {
              const bounds = image.getBoundingClientRect()
              return image.getAttribute('src') && bounds.width && bounds.height && bounds.right > 0 && bounds.bottom > 0
                && bounds.left < innerWidth && bounds.top < innerHeight
            })
            const loads = visible.map(async (image) => {
              if (image.loading === 'lazy') image.loading = 'eager'
              await image.decode().catch(() => {
                throw new Error('Visible image did not load: ' + image.getAttribute('src'))
              })
            })
            let timeout
            const deadline = new Promise((_, reject) => {
              timeout = setTimeout(() => reject(new Error('Visible images did not finish loading')), 8000)
            })
            return Promise.race([Promise.all(loads), deadline]).finally(() => clearTimeout(timeout))
          })
        }
        const file = path.join(outDir, `${vp.name}-${pageName}.png`)
        await page.screenshot({ path: file, animations: 'disabled' })
        const buf = fs.readFileSync(file)
        manifest[`${vp.name}-${pageName}`] = {
          sha256: crypto.createHash('sha256').update(buf).digest('hex'),
          bytes: buf.length,
        }
        captured = true
      } catch (err) {
        manifest[`${vp.name}-${pageName}`] = { error: String(err).slice(0, 200) }
      } finally {
        await context.close()
      }
    }
  }
}
fs.writeFileSync(manifestPath, JSON.stringify(manifest, null, 2) + '\n')
await browser.close()
console.log('CAPTURED', outDir, Object.keys(manifest).length)
if (PAGES.some((page) => VIEWPORTS.some((vp) => !manifest[`${vp.name}-${page}`]?.sha256))) {
  process.exitCode = 1
}
