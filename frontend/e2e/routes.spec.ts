import { expect, test } from '@playwright/test'

const API = '/api/v1'

test('首页可直接访问并保留知弦品牌', async ({ page }) => {
  const errors: string[] = []
  page.on('pageerror', (e) => errors.push(e.message))
  await page.goto('/home')
  await expect(page).toHaveTitle(/知弦/)
  await expect(page.locator('#app')).not.toBeEmpty()
  expect(errors).toEqual([])
})

test('未登录访问受保护路由跳转登录并携带回跳地址', async ({ page }) => {
  await page.goto('/works')
  await expect(page).toHaveURL(/\/login\?redirect=/)
})

test('未登录访问管理路由同样被登录守卫拦截', async ({ page }) => {
  await page.goto('/admin/users')
  await expect(page).toHaveURL(/\/login/)
})

test('刷新任意合法路由不白屏', async ({ page }) => {
  for (const path of ['/home', '/discover', '/login', '/403', '/404']) {
    await page.goto(path)
    await expect(page.locator('#app')).not.toBeEmpty({ timeout: 15_000 })
  }
})

test('密码错误给出提示且不关闭登录窗口', async ({ page }) => {
  await page.goto('/login')
  await page.locator('input[autocomplete="username"]').fill('no-such-user-zx-e2e')
  await page.locator('input[type="password"]').fill('WrongPass!234')
  await page.locator('.z-auth-submit').click()
  await expect(page.locator('.z-auth-error')).toBeVisible()
  await expect(page.locator('.z-auth-card')).toBeVisible()
  await expect(page).toHaveURL(/\/login/)
})

test('注册登录退出闭环：会话恢复与退出后重新拦截', async ({ page, request }) => {
  const username = `e2e_${Date.now()}_${Math.floor(Math.random() * 10000)}`
  const password = 'E2eTest!234'

  const registered = await request.post(`${API}/auth/register`, {
    data: { username, password },
  })
  expect(registered.status()).toBe(200)

  await page.goto('/login')
  await page.locator('input[autocomplete="username"]').fill(username)
  await page.locator('input[type="password"]').fill(password)
  await page.locator('.z-auth-submit').click()
  await expect(page).toHaveURL(/\/home/)

  // 刷新后由 HttpOnly Refresh Cookie 恢复会话，不白屏、不回登录页
  await page.reload()
  await expect(page).toHaveURL(/\/home/)
  await expect(page.locator('#app')).not.toBeEmpty()

  await page.goto('/works')
  await expect(page).toHaveURL(/\/works/)

  // 清除 Refresh Cookie 并重载：Access Token 只在内存中，重载后必须无法恢复会话
  await page.context().clearCookies()
  await page.reload()
  await page.goto('/works')
  await expect(page).toHaveURL(/\/login\?redirect=/)
})
