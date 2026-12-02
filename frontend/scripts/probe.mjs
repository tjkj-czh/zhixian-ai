import { chromium } from 'playwright'

const browser = await chromium.launch({
  executablePath: process.env.ZX_CHROMIUM_PATH || undefined,
  headless: true,
})
const page = await browser.newPage({ viewport: { width: 1440, height: 900 } })
page.on('console', (m) => console.log('CONSOLE', m.type(), m.text().slice(0, 400)))
page.on('pageerror', (e) => console.log('PAGEERROR', String(e).slice(0, 800)))
page.on('requestfailed', (r) => console.log('REQFAIL', r.url().slice(0, 140), r.failure()?.errorText))

await page.goto('http://127.0.0.1:5180/#home', { waitUntil: 'load' })
await page.waitForTimeout(1500)
console.log('APP_HTML_LEN', await page.evaluate(() => document.getElementById('app')?.innerHTML.length ?? -1))
console.log('ENGINE', await page.evaluate(() => !!window.__ZX_ENGINE__))
console.log('BODY_CLASS', await page.evaluate(() => document.body.className))
console.log('STYLE_SHEETS', await page.evaluate(() => document.styleSheets.length))
console.log('HEAD_FIRST', await page.evaluate(() => (document.getElementById('app')?.innerHTML || '').slice(0, 200)))
await browser.close()
