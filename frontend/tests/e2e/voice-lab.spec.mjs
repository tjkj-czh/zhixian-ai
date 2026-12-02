// 第三阶段声音实验室端到端测试。
// 运行：npx playwright test --config playwright.stage3.config.mjs
//
// 覆盖：入口加载、音频标准同源、真实上传、人工/智能数据区分、未测字段、
//       推荐参数交接与创作页回显、多账号会话隔离、旧会话代际、录音取消。

import { test, expect } from '@playwright/test';

const API = 'http://127.0.0.1:5000/api/v1';

/** 生成 5 秒带谐波与 vibrato 的单声部合成清唱 WAV（16bit / 22050Hz / mono）。 */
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

async function register(request, tag) {
  const username = `e2e_${tag}_${Date.now().toString(36)}${Math.random().toString(36).slice(2, 6)}`;
  const res = await request.post(`${API}/auth/register`, {
    data: { username, password: 'E2e!pass123' },
  });
  const body = await res.json();
  expect(res.status(), JSON.stringify(body)).toBe(200);
  return body;
}

async function signIn(page, request, tag) {
  const d = await register(request, tag);
  await page.goto('/voice-lab.html');
  await page.evaluate(([t, u]) => {
    localStorage.setItem('zx-token', t);
    localStorage.setItem('zx-user', JSON.stringify(u));
    try { sessionStorage.clear(); } catch (e) { /* ignore */ }
  }, [d.token, d.user]);
  await page.reload();
  await page.waitForFunction(() => {
    const a = document.querySelector('#app');
    return a && a.children.length > 0;
  });
  return d;
}

async function gotoHash(page, hash) {
  await page.evaluate((h) => { location.hash = h; }, hash);
}

function wavFile() {
  return { name: 'voice.wav', mimeType: 'audio/wav', buffer: makeWav() };
}

/** 点击「选择音频」后由 voice-lab.js 动态创建 file input，需通过 filechooser 注入。 */
async function uploadWav(page) {
  const btn = page.locator('[data-action="lab-upload"]').first();
  await expect(btn).toBeVisible({ timeout: 15_000 });
  const [chooser] = await Promise.all([
    page.waitForEvent('filechooser'),
    btn.click(),
  ]);
  await chooser.setFiles(wavFile());
}

/**
 * 以「后端真实画像列表」作为上传完成信号。
 * 不能用页面文案判断：voice 页初始就渲染「我的声音画像」，且上传成功后脚本会
 * 强制跳转 #report，宽松文案断言会在上传完成前就命中，导致后续查询/切页过早。
 */
async function waitForUploaded(request, token) {
  await expect.poll(async () => {
    const r = await request.get(`${API}/voice/profiles`, {
      headers: { Authorization: `Bearer ${token}` },
    });
    if (r.status() !== 200) return 0;
    const j = await r.json();
    return (j.profiles || []).length;
  }, { timeout: 30_000, intervals: [200, 400, 800] }).toBeGreaterThan(0);
}

test('独立入口加载第三阶段模块且沿用现有品牌样式', async ({ page }) => {
  await page.goto('/voice-lab.html');
  await expect(page).toHaveTitle(/知弦/);
  const loaded = await page.evaluate(() => !!(window.ZXCore && window.ZXVoiceLab));
  expect(loaded).toBe(true);
  await expect(page.locator('link[rel="stylesheet"]')).toHaveAttribute('href', /style\.css/);
});

test('音频时长标准由后端下发并在页面展示（前后端同源）', async ({ page, request }) => {
  const cfg = await (await request.get(`${API}/voice/config`)).json();
  expect(cfg.min_seconds).toBe(3);
  expect(cfg.max_seconds).toBe(60);
  expect(cfg.max_upload_mb).toBe(20);
  await signIn(page, request, 'cfg');
  await gotoHash(page, 'voice');
  await expect(page.locator('body')).toContainText(
    new RegExp(`${cfg.min_seconds}\\s*[–-]\\s*${cfg.max_seconds}\\s*秒`));
});

test('上传 WAV 建立真实声学画像，不返回伪造固定值', async ({ page, request }) => {
  const d = await signIn(page, request, 'upload');
  await gotoHash(page, 'voice');
  await uploadWav(page);
  await waitForUploaded(request, d.token);
  await expect(page.locator('body')).toContainText('上传音频分析');

  const res = await request.get(`${API}/voice/profiles`, {
    headers: { Authorization: `Bearer ${d.token}` },
  });
  const profiles = (await res.json()).profiles;
  expect(profiles.length).toBeGreaterThan(0);
  const p = profiles[0];
  const f = p.features || {};
  expect(f.measurement_source).toBe('uploaded_audio');
  expect(p.algorithm_version || f.algorithm_version).toBeTruthy();
  expect(f.stability).not.toBe(0.8);
  expect(f.confidence).not.toBe(0.75);
  expect(f.brightness).not.toBe(0.5);
  expect(f.voiced_ratio).toBeGreaterThan(0);
  expect(f.min_midi).not.toBeNull();
});

test('人工自评明确标注非声学检测，未测字段显示尚未测量', async ({ page, request }) => {
  const d = await signIn(page, request, 'manual');
  await gotoHash(page, 'test');
  await page.locator('[data-action="lab-test-mode:manual"]').click();
  await expect(page.locator('body')).toContainText('人工自评 · 仅记录你选择的音高');
  await expect(page.locator('body')).toContainText('非声学检测');
  await page.locator('[data-action="lab-manual-submit"]').click();
  await expect(page.locator('body')).toContainText('尚未测量', { timeout: 20_000 });

  const res = await request.get(`${API}/voice/profiles`, {
    headers: { Authorization: `Bearer ${d.token}` },
  });
  const f = ((await res.json()).profiles[0] || {}).features || {};
  expect(f.measurement_source).toBe('manual_assessment');
  expect(f.brightness ?? null).toBeNull();
  expect(f.voiced_ratio ?? null).toBeNull();
  expect(f.pitch_deviation ?? null).toBeNull();
});

test('推荐参数完整交接并在创作页回显', async ({ page, request }) => {
  const d = await signIn(page, request, 'handoff');
  await gotoHash(page, 'voice');
  await uploadWav(page);
  await waitForUploaded(request, d.token);

  // 上传完成后再切换页面：上传成功会强制 hash=#report，过早切页会被覆盖。
  await gotoHash(page, 'recommend');
  const handoffBtn = page.locator('[data-action="lab-handoff"]');
  await expect(handoffBtn).toBeVisible({ timeout: 20_000 });
  await handoffBtn.click();
  await expect.poll(() => page.evaluate(() => location.hash)).toBe('#create');

  const h = await page.evaluate(() => {
    try { return JSON.parse(sessionStorage.getItem('zx-creation-handoff') || 'null'); }
    catch (e) { return null; }
  });
  expect(h).toBeTruthy();
  for (const k of ['voice_profile_id', 'profile_version', 'topic', 'recommended_style',
    'bpm', 'key', 'mode', 'min_midi', 'max_midi', 'comfortable_range']) {
    expect(h).toHaveProperty(k);
  }
  await expect(page.locator('body')).toContainText('已带入的声音参数');
  await expect(page.locator('body')).toContainText('音域约束');
  await expect(page.locator('body')).toContainText('画像版本');
});

test('退出并切换账号后清空声音画像与播放器私有状态', async ({ page, request }) => {
  const d = await signIn(page, request, 'isoA');
  await gotoHash(page, 'voice');
  await uploadWav(page);
  await waitForUploaded(request, d.token);

  const cleared = await page.evaluate(() => {
    if (typeof window.zxLogout === 'function') window.zxLogout();
    return {
      token: localStorage.getItem('zx-token'),
      user: localStorage.getItem('zx-user'),
      epoch: window.ZXVoiceLab ? ZXVoiceLab.epoch() : -1,
    };
  });
  expect(cleared.token).toBeNull();
  expect(cleared.user).toBeNull();

  const b = await register(request, 'isoB');
  await page.evaluate(([t, u]) => {
    localStorage.setItem('zx-token', t);
    localStorage.setItem('zx-user', JSON.stringify(u));
  }, [b.token, b.user]);
  await page.reload();
  await gotoHash(page, 'voice');

  const res = await request.get(`${API}/voice/profiles`, {
    headers: { Authorization: `Bearer ${b.token}` },
  });
  expect((await res.json()).profiles).toHaveLength(0);
  await expect(page.locator('body')).not.toContainText('冒烟声色');
});

test('会话代际递增且旧请求被标记为失效', async ({ page, request }) => {
  await signIn(page, request, 'epoch');
  const e1 = await page.evaluate(() => window.ZXVoiceLab.epoch());
  await page.evaluate(() => window.ZXVoiceLab.onSessionChange({ id: 'another-user' }));
  const e2 = await page.evaluate(() => window.ZXVoiceLab.epoch());
  expect(e2).toBeGreaterThan(e1);
  const stale = await page.evaluate(() => window.ZXVoiceLab.isStale({ status: 499 }));
  expect(stale).toBe(true);
});

test('取消录音不产生上传请求', async ({ page, request }) => {
  await signIn(page, request, 'rec');
  let uploads = 0;
  await page.route('**/api/v1/voice/upload**', async (route) => {
    uploads += 1;
    await route.continue();
  });
  await gotoHash(page, 'voice');
  await page.locator('[data-action="lab-record"]').click();
  await page.waitForTimeout(800);
  const cancel = page.locator('[data-action="lab-rec-cancel"]');
  if (await cancel.count()) await cancel.click();
  await page.waitForTimeout(500);
  expect(uploads).toBe(0);
  await page.unroute('**/api/v1/voice/upload**');
});
