import { expect, test } from '@playwright/test'
import { randomUUID } from 'node:crypto'

test('生成歌词和曲谱、播放作品、保存改稿和激活旧版本', async ({ page }) => {
  const registration = await page.request.post('/api/v1/auth/register', { data: {
    username: 'works_' + randomUUID().replaceAll('-', ''), password: 'Works!2026-browser',
  } })
  expect(registration.status()).toBe(200)
  await page.goto('/#create')
  await page.locator('[data-name="mode"] .z-select-btn').click()
  await page.getByRole('option', { name: '本地创作', exact: true }).click()
  await page.locator('#v2story').fill('创作《远山的信》，温暖原声民谣，F 大调，112 BPM')
  await page.getByRole('button', { name: '生成歌词与配乐' }).click()
  await expect(page.getByRole('heading', { name: '远山的信', exact: true })).toBeVisible({ timeout: 30000 })
  await expect(page.getByText('主旋律 · 和声 · 吉他 · 贝斯 · 鼓组')).toBeVisible()
  await page.getByRole('button', { name: '加载试听' }).click()
  const audio = page.locator('audio')
  await expect(audio).toBeVisible()
  await audio.evaluate(async element => {
    await (element as HTMLAudioElement).play()
  })
  await expect.poll(() => audio.evaluate(node => (node as HTMLAudioElement).currentTime)).toBeGreaterThan(0)
  await page.getByRole('link', { name: '已保存到我的作品 ›' }).click()
  await page.getByRole('button', { name: '查看作品' }).click()
  await expect(page.getByRole('heading', { name: '远山的信 · V1' })).toBeVisible()
  const lyrics = page.locator('#work-lyrics')
  const original = await lyrics.inputValue()
  await lyrics.fill('[主歌]\n走过旧车站\n把远山的信送还故乡')
  await page.getByRole('button', { name: '保存歌词为新版本' }).click()
  await expect(page.getByRole('heading', { name: '远山的信 · V2' })).toBeVisible()
  await expect(lyrics).toHaveValue(/把远山的信送还故乡/)
  await page.getByRole('button', { name: '切换到 V1' }).click()
  await expect(page.getByRole('heading', { name: '远山的信 · V1' })).toBeVisible()
  await expect(lyrics).toHaveValue(original)
  await page.getByRole('button', { name: '返回作品列表' }).click()
  await expect(page.getByRole('button', { name: '查看作品' })).toBeVisible()
})
