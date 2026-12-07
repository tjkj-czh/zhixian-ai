import { test, expect, type Page } from '@playwright/test'

function makeWav(seconds = 5, f0 = 196) {
  const sr = 22050;
  const n = Math.floor(sr * seconds);
  const buf = Buffer.alloc(44 + n * 2);
  buf.write('RIFF', 0); buf.writeUInt32LE(36 + n * 2, 4); buf.write('WAVE', 8);
  buf.write('fmt ', 12); buf.writeUInt32LE(16, 16); buf.writeUInt16LE(1, 20);
  buf.writeUInt16LE(1, 22); buf.writeUInt32LE(sr, 24); buf.writeUInt32LE(sr * 2, 28);
  buf.writeUInt16LE(2, 32); buf.writeUInt16LE(16, 34);
  buf.write('data', 36); buf.writeUInt32LE(n * 2, 40);
  let phase = 0;
  for (let i = 0; i < n; i += 1) {
    const t = i / sr;
    const f = f0 * (1 + 0.01 * Math.sin(2 * Math.PI * 5 * t));
    phase += 2 * Math.PI * f / sr;
    const env = Math.min(1, t / 0.4) * (0.85 + 0.15 * Math.sin(2 * Math.PI * 0.7 * t));
    const v = (0.35 * Math.sin(phase) + 0.18 * Math.sin(2 * phase)
      + 0.08 * Math.sin(3 * phase)) * env;
    buf.writeInt16LE(Math.max(-32767, Math.min(32767, Math.round(v * 32767))), 44 + i * 2);
  }
  return buf;
}


const password = 'E2e!voice-8235'
const userName = () => 'vue_' + Date.now().toString(36) + Math.random().toString(36).slice(2, 8)
const auth = (token: string) => ({ Authorization: 'Bearer ' + token })
const api = '/api/v1'

async function signIn(page: Page, route = 'voice', username = userName()) {
  const response = await page.request.post(api + '/auth/register', { data: { username, password } })
  expect(response.status(), await response.text()).toBe(200)
  await page.goto('/#' + route, { waitUntil: 'domcontentloaded' })
  await expect(page.locator('.z-top, header.header').first()).toBeVisible()
  return { ...(await response.json()), username }
}
async function visit(page: Page, route: string) {
  await page.evaluate((hash) => { location.hash = hash }, route)
}
async function upload(page: Page, name = '声学样本.wav') {
  const [chooser] = await Promise.all([
    page.waitForEvent('filechooser'), page.locator('[data-action="voice-upload"]').first().click(),
  ])
  await chooser.setFiles({ name, mimeType: 'audio/wav', buffer: makeWav() })
}
async function manual(page: Page) {
  await visit(page, 'test')
  await page.getByRole('button', { name: '人工自评 · 记录音高' }).click()
  await page.locator('[data-action="range-manual-submit"]').click()
  await expect(page).toHaveURL(/#report$/)
}
async function loginForm(page: Page, username: string, secret: string) {
  const modal = page.locator('.zx-auth-body')
  if (!await modal.isVisible()) await page.getByRole('button', { name: '登录 / 注册' }).click()
  await modal.locator('[name=username]').fill(username)
  await modal.locator('[name=password]').fill(secret)
  await modal.locator('[type=submit]').click()
}
async function logout(page: Page) {
  const sent = page.waitForResponse((r) => r.url().endsWith('/auth/logout'))
  const menu = page.getByRole('button', { name: '账号与后台菜单' })
  if (await page.evaluate(() => navigator.maxTouchPoints > 0)) await menu.tap()
  else await menu.click()
  await page.getByRole('button', { name: '退出登录' }).click()
  expect((await sent).status()).toBe(200)
  await expect(page.getByRole('button', { name: '登录 / 注册' })).toBeVisible()
}

test('正式 Vue 入口、品牌样式和同源测评标准', async ({ page }) => {
  await signIn(page)
  await expect(page).toHaveTitle(/知弦/)
  await expect(page.locator('script[type=module][src*="/assets/main-"]')).toHaveCount(1)
  await expect(page.locator('link[rel=stylesheet][href*="style.css"]')).toHaveCount(1)
  const config = await (await page.request.get(api + '/voice/config')).json()
  expect(config).toMatchObject({ min_seconds: 3, max_seconds: 60, max_upload_mb: 20 })
  await expect(page.locator('.upload')).toContainText('3–60 秒')
})

test('首页先登录再进入 AI 创作，关闭弹窗留在原页', async ({ page, request }) => {
  const username = userName()
  const registered = await request.post(api + '/auth/register', { data: { username, password } })
  expect(registered.status()).toBe(200)
  await page.goto('/#home', { waitUntil: 'domcontentloaded' })
  const modal = page.locator('.zx-auth-body')
  await page.locator('.z-top nav').getByRole('link', { name: 'AI创作' }).click()
  await expect(modal).toBeVisible()
  await expect(page).toHaveURL(/#home$/)
  await expect(page.locator('.z-hero')).toBeVisible()
  await page.getByRole('button', { name: '关闭登录弹窗' }).click()
  await expect(modal).toBeHidden()
  await expect(page).toHaveURL(/#home$/)

  await page.getByRole('button', { name: /开始创作/ }).click()
  await expect(modal).toBeVisible()
  await expect(page).toHaveURL(/#home$/)
  await loginForm(page, username, 'Wrong-pass-8235')
  await expect(modal.locator('.zx-auth-error')).not.toBeEmpty()
  await expect(page).toHaveURL(/#home$/)
  const received = page.waitForResponse((response) => response.url().endsWith('/auth/login'))
  await loginForm(page, username, password)
  const response = await received
  expect(response.ok()).toBeTruthy()
  expect((await response.json()).session_id).toBeTruthy()
  await expect(modal).toBeHidden()
  await expect(page).toHaveURL(/#create$/)
  await expect(page.getByRole('heading', { name: 'AI 创作工坊' })).toBeVisible()
})

test('注册表单完成登录并进入受保护页面', async ({ page }) => {
  await page.goto('/#voice', { waitUntil: 'domcontentloaded' })
  const modal = page.locator('.zx-auth-body')
  await expect(modal).toBeVisible()
  await modal.getByRole('button', { name: '去注册' }).click()
  const username = userName()
  await modal.locator('[name=username]').fill(username)
  await modal.locator('[name=password]').fill(password)
  await modal.locator('[name=password2]').fill(password)
  const saved = page.waitForResponse((response) => response.url().endsWith('/auth/register'))
  await modal.locator('[type=submit]').click()
  expect((await saved).status()).toBe(200)
  await expect(modal).toBeHidden()
  await expect(page.locator('.upload')).toBeVisible()
  await expect(page).toHaveURL(/#voice$/)
})

test('WAV 上传保存声学画像并渲染实测来源', async ({ page }) => {
  const { token } = await signIn(page)
  await upload(page)
  await expect(page).toHaveURL(/#report$/)
  await expect(page.getByText('录音上传 · 后端分析', { exact: true })).toBeVisible()
  const { profiles: [result] } = await (await page.request.get(api + '/voice/profiles', { headers: auth(token) })).json()
  expect(result.measurement_source).toBe('uploaded_audio')
  expect(result.algorithm_version).toBeTruthy()
  expect(result.features.voiced_ratio).toBeGreaterThan(0)
  expect(result.features.stability).not.toBe(0.8)
  expect(result.features.confidence).not.toBe(0.75)
  expect(result.features.brightness).not.toBe(0.5)
  expect(result.min_midi).toBeGreaterThan(0)
})

test('人工自评、画像音域切换和未测量字段', async ({ page }) => {
  const { token } = await signIn(page)
  await manual(page)
  await expect(page.getByText('人工自评 · 非声学检测', { exact: true })).toHaveCount(2)
  await expect(page.locator('.scoreline b').filter({ hasText: '未测量' })).toHaveCount(4)
  const first = await page.locator('.keyboard .hit').count()
  const response = await page.request.post(api + '/voice/range-test', {
    headers: auth(token), data: { mode: 'manual_assessment', notes: [60, 61], name: '窄音域' },
  })
  expect(response.ok()).toBeTruthy()
  const { profile } = await response.json()
  expect(profile.confidence).toBeNull()
  for (const metric of ['brightness', 'voiced_ratio', 'pitch_deviation']) expect(profile.features[metric] ?? null).toBeNull()
  await page.reload()
  await expect(page.getByText('声音画像 · 窄音域')).toBeVisible()
  await expect(page.locator('.keyboard .hit')).toHaveCount(1)
  expect(first).toBeGreaterThan(1)
  await page.getByRole('button', { name: '音域测试', exact: true }).click()
  await expect(page.locator('.keyboard .hit')).toHaveCount(first)
})

test('推荐参数从真实 API 完整交接并应用到创作页', async ({ page }) => {
  await signIn(page)
  await manual(page)
  const received = page.waitForResponse((r) => r.url().includes('/recommend?') && r.ok())
  await visit(page, 'recommend')
  const { handoff } = await (await received).json()
  for (const key of ['voice_profile_id', 'profile_version', 'measurement_source', 'topic', 'recommended_style',
    'bpm', 'key', 'mode', 'min_midi', 'max_midi', 'comfortable_range', 'rule_score', 'basis']) {
    expect(handoff).toHaveProperty(key)
  }
  await expect(page.getByText(/规则适配分/).first()).toBeVisible()
  await page.getByRole('button', { name: '带着这些参数去创作' }).click()
  await expect(page.getByText('已带入的声音参数')).toBeVisible()
  await expect(page.locator('.z-create-themes button.on')).toHaveText(handoff.topic)
  await expect(page.locator('[data-name=style] button').first()).toContainText(handoff.recommended_style)
  await expect(page.locator('[data-name=tempo] button').first()).toContainText(handoff.bpm + ' BPM')
  await expect(page.getByText(`音域约束 ${handoff.min_midi}–${handoff.max_midi} MIDI`, { exact: false })).toBeVisible()
  await expect(page.getByText(`画像版本 ${handoff.profile_version}`, { exact: false })).toBeVisible()
  const mode = handoff.mode === 'major' ? '大调' : '小调'
  await expect(page.getByText(`${handoff.bpm} BPM · ${handoff.key} ${mode}`, { exact: false })).toBeVisible()
})

test('浏览器退出撤销会话并清除画像、收藏和本地播放器', async ({ page, request }) => {
  const a = await signIn(page)
  await page.evaluate(() => {
    const observed = document.createElement('meta')
    observed.name = 'e2e-player-url'
    document.head.append(observed)
    const create = URL.createObjectURL.bind(URL)
    URL.createObjectURL = (source) => (observed.content = create(source))
  })
  const filename = '只属于账号 A 的试听.wav'
  await upload(page, filename)
  await expect(page).toHaveURL(/#report$/)
  await visit(page, 'player')
  await expect(page.locator('.zx-full-local')).toContainText(filename)
  const objectUrl = await page.locator('meta[name="e2e-player-url"]').getAttribute('content')
  expect(objectUrl).toMatch(/^blob:/)
  await page.getByRole('button', { name: '播放/暂停' }).click()
  await expect(page.locator('.z-disc')).toHaveClass(/\bspinning\b/)
  await page.locator('.z-player-actions > div').filter({ hasText: '喜欢' }).getByRole('button').click()
  await visit(page, 'favorites')
  await expect(page.locator('.z-songtable .z-tr:not(.z-th)')).toHaveCount(1)
  const b = userName()
  expect((await request.post(api + '/auth/register', { data: { username: b, password } })).ok()).toBeTruthy()
  await logout(page)
  const canStillLoad = await page.evaluate((url) => new Promise<boolean>((resolve) => {
    const audio = new Audio()
    audio.onloadedmetadata = () => resolve(true)
    audio.onerror = () => resolve(false)
    audio.preload = 'metadata'
    audio.src = url!
  }), objectUrl)
  expect(canStillLoad).toBe(false)
  expect((await request.get(api + '/auth/me', { headers: auth(a.token) })).status()).toBe(401)
  await loginForm(page, b, password)
  await expect(page.getByRole('button', { name: '账号与后台菜单' })).toBeVisible()
  await visit(page, 'player')
  await expect(page.locator('.zx-full-local')).toHaveText('示例歌曲 · 尚未接入真实音源')
  await expect(page.locator('.z-disc')).not.toHaveClass(/\bspinning\b/)
  await visit(page, 'favorites')
  await expect(page.locator('.z-songtable .z-tr:not(.z-th)')).toHaveCount(0)
  await visit(page, 'voice')
  await expect(page.getByText('尚未建立', { exact: true })).toBeVisible()
  expect(await page.evaluate(() => ['zx-token', 'zx-user', 'zx-active-profile'].map((key) => localStorage.getItem(key)))).toEqual([null, null, null])
})

for (const kind of ['profiles', 'recommend', 'upload']) {
  test('切换账号时丢弃迟到的 ' + kind + ' 响应', async ({ page, context }) => {
    const a = await signIn(page, 'home')
    if (kind === 'recommend') await manual(page)
    if (kind === 'upload') await visit(page, 'voice')
    const pattern = kind === 'recommend' ? '**/voice/profiles/*/recommend?*' : '**/voice/' + kind
    let held!: () => void
    let release!: () => void
    const waiting = new Promise<void>((resolve) => { held = resolve })
    const gate = new Promise<void>((resolve) => { release = resolve })
    const late = page.route(pattern, async (route) => {
      const response = await route.fetch()
      held()
      await gate
      await route.fulfill({ response }).catch(() => undefined)
    }, { times: 1 })
    await late
    if (kind === 'upload') await upload(page, '只属于账号A.wav')
    else await visit(page, kind === 'recommend' ? 'recommend' : 'voice')
    await waiting
    const tab = await context.newPage()
    await tab.goto('/#home')
    // Simulate a second authenticated tab logging in through the actual UI.
    const b = userName()
    const accountContext = await context.browser()!.newContext()
    try {
      expect((await accountContext.request.post(new URL(api + '/auth/register', page.url()).href, { data: { username: b, password } })).ok()).toBeTruthy()
      // Reopen the log-in form in the second tab after revoking the prior local identity.
      await logout(tab)
      await loginForm(tab, b, password)
      await expect(tab.locator('.z-top-user')).toBeVisible()
      await expect(page.locator('.z-top-user')).toBeVisible()
      release()
      await visit(page, 'voice')
      await expect(page.getByText('尚未建立', { exact: true })).toBeVisible()
      await expect(page.locator('body')).toHaveAttribute('data-zx-vue-page', 'voice')
      expect(await page.locator('body').innerText()).not.toContain('只属于账号A')
      const forbidden = await page.request.get(api + '/auth/me', { headers: auth(a.token) })
      expect(forbidden.status()).toBe(401)
    } finally { release(); await accountContext.close() }
  })
}

async function virtualMic(page: Page, live: boolean) {
  await page.addInitScript(({ live }) => {
    const original = AudioWorkletNode
    window.AudioWorkletNode = class extends original {
      constructor(ctx: BaseAudioContext, name: string, options?: AudioWorkletNodeOptions) {
        super(ctx, name, options)
        document.body.dataset.worklet = name
      }
    }
    navigator.mediaDevices.getUserMedia = async () => {
      const context = new AudioContext()
      const output = context.createMediaStreamDestination()
      const fundamental = context.createOscillator()
      const gain = context.createGain()
      gain.gain.value = 0.3
      fundamental.connect(gain).connect(output)
      fundamental.frequency.value = live ? 261.625565 : 196
      fundamental.start()
      if (!live) {
        const harmonic = context.createOscillator()
        const amplitude = context.createGain()
        harmonic.frequency.value = 392
        amplitude.gain.value = 0.13
        harmonic.connect(amplitude).connect(output)
        harmonic.start()
      }
      const track = output.stream.getAudioTracks()[0]
      const nativeStop = track.stop.bind(track)
      const micStart = context.currentTime
      document.body.dataset.micSeconds = '0'
      const timer = window.setInterval(() => {
        document.body.dataset.micSeconds = String(context.currentTime - micStart)
        if (!live) return
        const text = document.querySelector('.test-card .metric')?.textContent?.trim()
        fundamental.frequency.value = text === 'C#4' ? 277.182631 : text === 'D4' ? 293.664768 : 261.625565
      }, 100)
      track.stop = () => {
        nativeStop()
        clearInterval(timer)
        void context.close()
        document.body.dataset.micReleased = 'true'
      }
      await context.resume()
      return output.stream
    }
  }, { live })
}

test('网页录音取消零上传，确认后完成 WAV 上传', async ({ page }) => {
  await virtualMic(page, false)
  await signIn(page)
  let uploads = 0
  page.on('request', (r) => { if (r.url().endsWith('/voice/upload')) uploads++ })
  const record = page.locator('[data-action=record]')
  const dialog = page.locator('#voice-dialog')
  await record.click()
  await expect(dialog.getByText('正在录音')).toBeVisible()
  await dialog.getByRole('button', { name: '取消' }).click()
  await expect(dialog).not.toBeVisible()
  await expect(page.locator('body')).toHaveAttribute('data-mic-released', 'true')
  expect(uploads).toBe(0)
  await record.click()
  await expect(dialog).toBeVisible()
  await expect.poll(async () => Number(await page.locator('body').getAttribute('data-mic-seconds')), {
    timeout: 12_000,
  }).toBeGreaterThanOrEqual(4.25)
  await dialog.getByRole('button', { name: '停止录音' }).click()
  await expect(dialog.getByRole('button', { name: '确认上传' })).toBeVisible()
  expect(uploads).toBe(0)
  await dialog.getByRole('button', { name: '确认上传' }).click()
  await expect(page).toHaveURL(/#report$/)
  expect(uploads).toBe(1)
})

test('录音计时已达标但实际采样不足时不给出上传确认', async ({ page }) => {
  await virtualMic(page, false)
  await signIn(page)
  let uploads = 0
  page.on('request', (r) => { if (r.url().endsWith('/voice/upload')) uploads++ })
  const dialog = page.locator('#voice-dialog')
  await page.locator('[data-action=record]').click()
  await expect(dialog.getByText('正在录音')).toBeVisible()
  await expect.poll(async () => Number(await page.locator('body').getAttribute('data-mic-seconds')))
    .toBeGreaterThanOrEqual(1.25)
  await page.evaluate(() => {
    const original = performance.now.bind(performance)
    Object.defineProperty(performance, 'now', { value: () => original() + 5000 })
  })
  await dialog.getByRole('button', { name: '停止录音' }).click()
  await expect(dialog).not.toBeVisible()
  await expect(page.getByText(/录音过短/)).toBeVisible()
  await expect(page.locator('body')).toHaveAttribute('data-mic-released', 'true')
  expect(uploads).toBe(0)
})

test('切换页面后释放迟到的麦克风授权且不上传', async ({ page }) => {
  await virtualMic(page, false)
  await signIn(page)
  await page.evaluate(() => {
    const getMicrophone = navigator.mediaDevices.getUserMedia.bind(navigator.mediaDevices)
    navigator.mediaDevices.getUserMedia = async (options) => {
      const stream = await getMicrophone(options)
      document.body.dataset.micPending = 'true'
      await new Promise<void>((resolve) =>
        window.addEventListener('zx-test-mic-granted', () => resolve(), { once: true }))
      return stream
    }
  })
  const uploads: string[] = []
  page.on('request', (request) => {
    if (request.url().endsWith('/voice/upload')) uploads.push(request.url())
  })
  await page.locator('[data-action=record]').click()
  await expect(page.locator('body')).toHaveAttribute('data-mic-pending', 'true')
  await visit(page, 'discover')
  await expect(page.locator('body')).toHaveAttribute('data-zx-vue-page', 'discover')
  await page.evaluate(() => window.dispatchEvent(new Event('zx-test-mic-granted')))
  await expect(page.locator('body')).toHaveAttribute('data-mic-released', 'true')
  await expect(page.locator('#voice-dialog[open]')).toHaveCount(0)
  expect(uploads).toEqual([])
})

test('AudioWorklet 实时跟唱使用实测置信度、时长和音分', async ({ page }) => {
  await virtualMic(page, true)
  await signIn(page, 'test')
  await page.getByRole('button', { name: '开始智能检测' }).click()
  await expect(page.locator('body')).toHaveAttribute('data-worklet', 'zx-pitch')
  await expect(page.locator('[data-range-result][data-pass=true]')).toHaveCount(2, { timeout: 16_000 })
  await page.getByRole('button', { name: '停止检测' }).click()
  const sent = page.waitForRequest((r) => r.url().endsWith('/voice/range-test'))
  await page.getByRole('button', { name: '提交检测结果' }).click()
  const body = (await sent).postDataJSON()
  expect(body.mode).toBe('live_pitch_test')
  expect(body.engine_version).toMatch(/audio-worklet-yin/)
  expect(body).not.toHaveProperty('brightness')
  for (const hit of body.hits) {
    expect(hit.confidence).toBeGreaterThan(0.6)
    expect(hit.duration).toBeGreaterThan(0.25)
    expect(Math.abs(hit.deviation_cents)).toBeLessThan(50)
  }
  await expect(page).toHaveURL(/#report$/)
  await expect(page.getByText('智能检测 · 浏览器实测', { exact: true })).toBeVisible()
})

test('删除画像时把名称作为纯文本展示', async ({ page }) => {
  const { token } = await signIn(page, 'home')
  const name = '<b>画像 & 字符</b>'
  expect((await page.request.post(api + '/voice/range-test', {
    headers: auth(token), data: { mode: 'manual_assessment', notes: [50, 65], name },
  })).ok()).toBeTruthy()
  await visit(page, 'voice')
  await page.getByRole('button', { name: '删除', exact: true }).click()
  const dialog = page.locator('#voice-dialog')
  await expect(dialog).toContainText(name)
  await expect(dialog.locator('b')).toHaveCount(0)
})

test('登录失败零刷新，页面重载恢复会话', async ({ page }) => {
  const { username } = await signIn(page, 'home')
  await logout(page)
  let refreshes = 0
  page.on('request', (r) => { if (r.url().endsWith('/auth/refresh')) refreshes++ })
  await loginForm(page, username, 'Wrong-pass-8235')
  await expect(page.locator('.zx-auth-error')).not.toBeEmpty()
  expect(refreshes).toBe(0)
  await loginForm(page, username, password)
  await expect(page.locator('.z-top-user')).toBeVisible()
  await page.reload()
  await expect(page.locator('.z-top-user')).toBeVisible()
  expect(refreshes).toBe(1)
})

test('真实 Access Token 过期后三标签共享一次刷新', async ({ page, context }, info) => {
  test.skip(info.project.name !== 'desktop' || process.env.ZX_E2E_SHORT_TOKEN !== '1',
    '需要 1 分钟 Access Token 的验收服务')
  test.setTimeout(95_000)
  await context.addInitScript(() => {
    const send = BroadcastChannel.prototype.postMessage
    BroadcastChannel.prototype.postMessage = function (message) {
      if (this.name === 'zx-auth-v2' && message.type === 'refreshed') {
        window.setTimeout(() => send.call(this, message), 1000)
      } else {
        send.call(this, message)
      }
    }
  })
  const account = await signIn(page, 'home')
  expect(account.expires_in).toBe(60)
  const tabs = [page, await context.newPage(), await context.newPage()]
  for (const tab of tabs.slice(1)) {
    await tab.goto('/#home')
    await expect(tab.locator('.z-top-user')).toBeVisible()
  }
  const responses: number[] = []
  let refreshes = 0
  for (const tab of tabs) {
    tab.on('request', (request) => {
      if (request.url().endsWith('/auth/refresh')) refreshes++
    })
    tab.on('response', (response) => {
      if (response.url().endsWith('/voice/profiles')) responses.push(response.status())
    })
  }
  await page.waitForTimeout(62_000)
  await Promise.all(tabs.map((tab) => visit(tab, 'voice')))
  for (const tab of tabs) await expect(tab.getByText('尚未建立', { exact: true })).toBeVisible()
  await expect.poll(() => responses.filter((status) => status === 200).length).toBe(3)
  expect(responses.filter((status) => status === 401).length).toBeGreaterThan(0)
  expect(refreshes).toBe(1)
})

