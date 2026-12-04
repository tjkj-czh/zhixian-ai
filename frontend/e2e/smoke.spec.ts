import { test, expect } from '@playwright/test'

/** 公共页面：必须渲染出与 V3.3 完全一致的原型 DOM */
const PUBLIC_PAGES = ['home', 'explore', 'landing', 'home-compact', 'discover', 'search', 'player', 'player-night']

test.describe('公共页面渲染', () => {
  for (const page_name of PUBLIC_PAGES) {
    test(`#${page_name} 渲染出原型 DOM 且无脚本异常`, async ({ page }) => {
      const errors: string[] = []
      page.on('pageerror', (e) => errors.push(String(e)))
      await page.goto(`/#${page_name}`, { waitUntil: 'domcontentloaded' })
      await expect(page.locator('body')).toHaveAttribute('data-zx-vue-page', page_name)
      await expect(page.locator('#app .z-app')).toHaveCount(1)
      expect(errors).toEqual([])
    })
  }
})

test('未登录访问受保护页显示「请先登录」', async ({ page }) => {
  await page.goto('/#projects', { waitUntil: 'domcontentloaded' })
  await expect(page.locator('#app')).toContainText('请先登录')
})

test('未登录访问管理页显示「需要管理员权限」', async ({ page }) => {
  await page.goto('/admin.html#admin', { waitUntil: 'domcontentloaded' })
  await expect(page.locator('#app')).toContainText('需要管理员权限')
})

test('样式表已生效：body 有背景色且样式表已加载', async ({ page }) => {
  await page.goto('/#home', { waitUntil: 'domcontentloaded' })
  await expect(page.locator('body')).toHaveAttribute('data-zx-vue-page', 'home')
  const bg = await page.evaluate(() => getComputedStyle(document.body).backgroundColor)
  expect(bg).not.toBe('rgba(0, 0, 0, 0)')
  const sheets = await page.evaluate(() => document.styleSheets.length)
  expect(sheets).toBeGreaterThan(0)
})
