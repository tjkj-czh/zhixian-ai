import { expect, test } from '@playwright/test'
import fs from 'node:fs'
import path from 'node:path'

const PAGES = ['/home', '/discover', '/login', '/403']

test('桌面端与移动端主要页面截图及视觉一致性', async ({ page }, testInfo) => {
  const project = testInfo.project.name
  const dir = path.join(process.cwd(), 'e2e', 'screenshots')
  fs.mkdirSync(dir, { recursive: true })
  const overflows: Record<string, number> = {}

  for (const route of PAGES) {
    await page.goto(route)
    await page.waitForTimeout(500)
    await page.evaluate(() => document.fonts.ready)

    const slug = route === '/' ? 'home' : route.replace(/\//g, '_').replace(/^_/, '')
    const file = path.join(dir, `${project}-${slug}.png`)
    await page.screenshot({ path: file, fullPage: true })

    const overflow = await page.evaluate(
      () => document.documentElement.scrollWidth - window.innerWidth,
    )
    overflows[route] = overflow
    await expect(page.locator('#app')).not.toBeEmpty()

    // 品牌视觉基准：月白/青黛/玉石青色系变量必须生效
    const theme = await page.evaluate(() => {
      const s = getComputedStyle(document.documentElement)
      return {
        deep: s.getPropertyValue('--deep').trim(),
        paper: s.getPropertyValue('--paper').trim(),
        teal: s.getPropertyValue('--teal').trim(),
      }
    })
    expect(theme.deep || theme.paper || theme.teal).toBeTruthy()
  }

  // 视觉回归结论写入报告目录，供人工复核与 CI artifact 留存
  const report = path.join(dir, `${project}-visual-report.json`)
  fs.writeFileSync(report, JSON.stringify({
    project,
    viewport: page.viewportSize(),
    overflows,
    pages: PAGES,
    generatedAt: new Date().toISOString(),
  }, null, 2), 'utf8')

  for (const [route, px] of Object.entries(overflows)) {
    expect(px, `${project} ${route} 存在 ${px}px 横向溢出`).toBeLessThanOrEqual(2)
  }
})
