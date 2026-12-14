import { expect, test, type Page } from '@playwright/test'
import { randomUUID } from 'node:crypto'

const api = '/api/v1'
const jobApi = api + '/creation-tasks'
const password = 'Queue!Browser-2026'

async function account(page: Page) {
  const response = await page.request.post(api + '/auth/register', { data: {
    username: 'queue_ui_' + randomUUID().replaceAll('-', ''), password,
  } })
  expect(response.status()).toBe(200)
  await page.goto('/#create')
  return { Authorization: 'Bearer ' + (await response.json()).token }
}

test('浏览器提交创作任务并从作品页打开结果', async ({ page }) => {
  await account(page)
  await page.locator('#v2story').fill('创作《暮色航线》，民谣，温暖')
  await page.getByRole('button', { name: '生成器乐样带' }).click()
  await expect(page.getByRole('link', { name: '查看创作任务 ›' })).toBeVisible({ timeout: 30000 })
  await page.getByRole('link', { name: '查看创作任务 ›' }).click()
  await expect(page).toHaveURL(/#projects$/)
  const taskList = page.locator('[aria-label="创作任务"]')
  await expect(taskList).toBeVisible()
  await expect(taskList).toContainText('创作完成')
  await taskList.getByRole('button', { name: '打开作品' }).click()
  await expect(page.getByRole('heading', { name: '暮色航线 · V1' })).toBeVisible()
})

test('用户可查询自己的任务，其他账号无法读写', async ({ page }) => {
  const owner = await account(page)
  const other = await account(page)
  const response = await page.request.post(jobApi + '/compose',
    { headers: { ...owner, 'Idempotency-Key': randomUUID() }, data: { clues: '测试待取消的任务', route: 'local' } })
  expect(response.status()).toBe(202)
  const task = await response.json()
  expect(task.progress).toBe(0)
  expect((await page.request.get(jobApi + '/' + task.task_id, { headers: other })).status()).toBe(404)
  expect((await page.request.post(jobApi + '/' + task.task_id + '/cancel', { headers: other })).status()).toBe(404)
  expect((await page.request.get(jobApi + '/' + task.task_id, { headers: owner })).status()).toBe(200)
  expect((await page.request.post(jobApi + '/compose', { headers: owner, data: { clues: 'missing key' } })).status()).toBe(422)
})
