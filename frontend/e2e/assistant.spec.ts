import { expect, test, type Page, type Response } from '@playwright/test'
import { randomUUID } from 'node:crypto'

const api = '/api/v1'
const sessionsUrl = api + '/assistant/sessions'
const password = 'Ziqi!Browser-2026'

async function register(page: Page) {
  const response = await page.request.post(api + '/auth/register', {
    data: { username: 'ziqi_e2e_' + randomUUID().replaceAll('-', ''), password },
  })
  expect(response.status(), await response.text()).toBe(200)
  const { token } = await response.json()
  return { Authorization: 'Bearer ' + token }
}

async function openAssistant(page: Page) {
  await page.goto('/#create-chat', { waitUntil: 'domcontentloaded' })
  await expect(page.getByRole('heading', { name: '历史会话' })).toBeVisible()
}

async function openNew(page: Page) {
  await page.getByRole('button', { name: '新对话' }).click()
  const input = page.getByRole('textbox', { name: '发给子期的消息' })
  await expect(input).toBeVisible()
  return input
}

function chatResponse(response: Response) {
  return response.url().endsWith('/chat') && response.request().method() === 'POST'
}

const first = '想写一首温暖怀旧的民谣，讲回到老家看见村口老槐树。'
const change = '保留老槐树，曲风改成巴萨诺瓦，情绪宁静治愈。'

test('子期多轮历史、引擎、切换会话和创作交接', async ({ page }) => {
  await register(page)
  await openAssistant(page)
  const input = await openNew(page)
  const sessionPicker = page.getByLabel('选择会话')
  const firstId = await sessionPicker.inputValue()
  for (const text of [first, change]) {
    await input.fill(text)
    const response = page.waitForResponse(chatResponse)
    await page.getByRole('button', { name: '发送', exact: true }).click()
    const result = await response
    expect(result.status(), await result.text()).toBe(200)
    const body = await result.json()
    if (process.env.ZX_EXPECT_ASSISTANT_ENGINE) {
      expect(body.engine).toBe(process.env.ZX_EXPECT_ASSISTANT_ENGINE)
    }
    await expect(page.getByRole('log').getByText(text, { exact: true })).toBeVisible()
    await expect(page.getByRole('log')).toContainText(body.engine === 'llm' ? '模型引擎' : '本地规则')
  }
  await page.reload({ waitUntil: 'domcontentloaded' })
  await expect(page.getByRole('log').getByText(first, { exact: true })).toBeVisible()
  await expect(page.getByRole('log').getByText(change, { exact: true })).toBeVisible()
  await openNew(page)
  await expect(page.getByRole('log').locator('.msg')).toHaveCount(0)
  await sessionPicker.selectOption(firstId)
  await expect(sessionPicker).toHaveValue(firstId)
  await expect(page.getByRole('log').getByText(change, { exact: true })).toBeVisible()
  await page.getByRole('button', { name: '带入创作工坊' }).click()
  await expect(page).toHaveURL(/#create$/)
  await expect(page.locator('#v2story')).toHaveValue(/老槐树/)
  await expect(page.locator('.z-create-themes button.on')).toHaveText('思乡')
  await expect(page.locator('[data-name=style] button').first()).toHaveText('巴萨诺瓦')
  await expect(page.locator('[data-name=mood] button').first()).toHaveText('宁静 · 治愈')
})

test('子期处理回执丢失，重发同一请求不重复入库', async ({ page }) => {
  await register(page)
  await openAssistant(page)
  const input = await openNew(page)
  const text = '写一首讲故乡的原声民谣'
  const postIds: string[] = []
  await page.route('**/assistant/sessions/*/chat', async route => {
    postIds.push(route.request().postDataJSON().request_id)
    if (postIds.length === 1) {
      const saved = await route.fetch()
      expect(saved.status()).toBe(200)
      await route.abort('failed')
    } else {
      await route.continue()
    }
  })
  await input.fill(text)
  const submit = page.getByRole('button', { name: '发送', exact: true })
  await submit.click()
  await expect(submit).toBeDisabled()
  await expect(page.getByText('子期正在回复…')).toBeVisible()
  await expect(page.getByRole('alert')).toContainText('内容已保留')
  await expect(input).toHaveValue(text)
  const retried = page.waitForResponse(chatResponse)
  await submit.click()
  expect((await retried).status()).toBe(200)
  await expect(page.getByRole('log').locator('.msg')).toHaveCount(2)
  expect(postIds).toHaveLength(2)
  expect(postIds[0]).toBe(postIds[1])
})

test('切换账号后子期会话与创作简报隔离', async ({ page, browser }) => {
  const headers = await register(page)
  const created = await page.request.post(sessionsUrl, { data: { title: '私有创作简报' }, headers })
  expect(created.status()).toBe(200)
  const id = (await created.json()).session.id
  await openAssistant(page)
  await expect(page.getByLabel('选择会话')).toHaveValue(id)
  const origin = new URL(page.url()).origin
  const second = await browser.newPage({ baseURL: origin })
  try {
    const other = await register(second)
    await openAssistant(second)
    await expect(second.getByText('还没有会话')).toBeVisible()
    await expect(second.getByLabel('选择会话')).toHaveCount(0)
    expect((await second.request.get(sessionsUrl + '/' + id, { headers: other })).status()).toBe(404)
  } finally {
    await second.close()
  }
})

