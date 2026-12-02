# Instructions

- Following Playwright test failed.
- Explain why, be concise, respect Playwright best practices.
- Provide a snippet of code with the fix, if possible.

# Test info

- Name: voice-lab.spec.mjs >> 推荐参数完整交接并在创作页回显
- Location: tests\e2e\voice-lab.spec.mjs:137:1

# Error details

```
Error: expect(locator).toBeVisible() failed

Locator: locator('[data-action="lab-handoff"]')
Expected: visible
Timeout: 20000ms
Error: element(s) not found

Call log:
  - Expect "toBeVisible" locator('[data-action="lab-handoff"]') with timeout 20000ms
  - waiting for locator('[data-action="lab-handoff"]')

```

```yaml
- banner:
  - link "知弦":
    - /url: "#home"
    - img "知弦"
  - navigation:
    - link "首页":
      - /url: "#home"
    - link "AI创作":
      - /url: "#create"
    - link "声音测评":
      - /url: "#voice"
    - link "音乐库":
      - /url: "#library"
    - link "作品广场":
      - /url: "#discover"
    - link "创作工具":
      - /url: "#studio"
  - textbox "搜索音乐":
    - /placeholder: 搜索歌曲、歌单、创作者...
  - text: 布局
  - button
  - link "个人中心":
    - /url: "#profile"
  - button "账号与后台菜单"
- complementary:
  - navigation:
    - link "首页":
      - /url: "#home"
    - link "AI创作":
      - /url: "#create"
    - link "声音测评":
      - /url: "#voice"
    - link "我的音乐":
      - /url: "#library"
    - link "我的收藏":
      - /url: "#favorites"
    - link "最近播放":
      - /url: "#history"
  - text: 我的歌单
  - button
  - link "山水心歌 12首":
    - /url: "#playlist"
  - link "思乡记 18首":
    - /url: "#playlist"
  - link "国风精选 26首":
    - /url: "#playlist"
  - link "原创作品 8首":
    - /url: "#playlist"
- main:
  - navigation "功能导航":
    - link "声音实验室":
      - /url: "#voice"
    - link "音域测试":
      - /url: "#test"
    - link "声音报告":
      - /url: "#report"
    - link "歌曲推荐":
      - /url: "#recommend"
  - heading "个人声音分析报告" [level=1]
  - paragraph: 发现声音优势 · 找到适合自己的音乐方向
  - text: 报告来自后端对当前声音画像的真实分析；未测量字段显示“尚未测量”。
  - heading "声音画像 · voice" [level=2]
  - text: 音区位置 中低音区 有效音域 G3 – A3 舒适音区 G3 – A3
  - heading "测量明细" [level=3]
  - text: 有效音域 G3 – A3（2 半音） 舒适音区 G3 – A3 音区位置 中低音区 明亮度 8% 段内音准偏差 8.5 音分（1 段） 目标音准稳定性 尚未测量 分析可靠性 90% 有效发声比例 100% 音频质量 良好 测评来源 上传音频分析 算法版本 numpy-yin-1.0.0 测评时间 2026/12/2 08:46:17
  - paragraph: 音区位置只描述音高范围，不代表性别或专业声部。
  - heading "演唱能力评估" [level=2]
  - paragraph: 自由演唱没有目标音高，因此不生成音准准确度评分。
  - text: 以上指标仅用于创作适配，不是声乐评级，也不代表生理条件。
  - button "查看适合演唱的歌曲"
  - button "重新测试"
  - button "上传新样本"
```

# Test source

```ts
  45  |   const d = await register(request, tag);
  46  |   await page.goto('/voice-lab.html');
  47  |   await page.evaluate(([t, u]) => {
  48  |     localStorage.setItem('zx-token', t);
  49  |     localStorage.setItem('zx-user', JSON.stringify(u));
  50  |     try { sessionStorage.clear(); } catch (e) { /* ignore */ }
  51  |   }, [d.token, d.user]);
  52  |   await page.reload();
  53  |   await page.waitForFunction(() => {
  54  |     const a = document.querySelector('#app');
  55  |     return a && a.children.length > 0;
  56  |   });
  57  |   return d;
  58  | }
  59  | 
  60  | async function gotoHash(page, hash) {
  61  |   await page.evaluate((h) => { location.hash = h; }, hash);
  62  | }
  63  | 
  64  | function wavFile() {
  65  |   return { name: 'voice.wav', mimeType: 'audio/wav', buffer: makeWav() };
  66  | }
  67  | 
  68  | /** 点击「选择音频」后由 voice-lab.js 动态创建 file input，需通过 filechooser 注入。 */
  69  | async function uploadWav(page) {
  70  |   const [chooser] = await Promise.all([
  71  |     page.waitForEvent('filechooser'),
  72  |     page.locator('[data-action="lab-upload"]').first().click(),
  73  |   ]);
  74  |   await chooser.setFiles(wavFile());
  75  | }
  76  | 
  77  | test('独立入口加载第三阶段模块且沿用现有品牌样式', async ({ page }) => {
  78  |   await page.goto('/voice-lab.html');
  79  |   await expect(page).toHaveTitle(/知弦/);
  80  |   const loaded = await page.evaluate(() => !!(window.ZXCore && window.ZXVoiceLab));
  81  |   expect(loaded).toBe(true);
  82  |   await expect(page.locator('link[rel="stylesheet"]')).toHaveAttribute('href', /style\.css/);
  83  | });
  84  | 
  85  | test('音频时长标准由后端下发并在页面展示（前后端同源）', async ({ page, request }) => {
  86  |   const cfg = await (await request.get(`${API}/voice/config`)).json();
  87  |   expect(cfg.min_seconds).toBe(3);
  88  |   expect(cfg.max_seconds).toBe(60);
  89  |   expect(cfg.max_upload_mb).toBe(20);
  90  |   await signIn(page, request, 'cfg');
  91  |   await gotoHash(page, 'voice');
  92  |   await expect(page.locator('body')).toContainText(
  93  |     new RegExp(`${cfg.min_seconds}\\s*[–-]\\s*${cfg.max_seconds}\\s*秒`));
  94  | });
  95  | 
  96  | test('上传 WAV 建立真实声学画像，不返回伪造固定值', async ({ page, request }) => {
  97  |   const d = await signIn(page, request, 'upload');
  98  |   await gotoHash(page, 'voice');
  99  |   await uploadWav(page);
  100 |   await expect(page.locator('body')).toContainText(/上传音频分析|声音画像/, { timeout: 30_000 });
  101 | 
  102 |   const res = await request.get(`${API}/voice/profiles`, {
  103 |     headers: { Authorization: `Bearer ${d.token}` },
  104 |   });
  105 |   const profiles = (await res.json()).profiles;
  106 |   expect(profiles.length).toBeGreaterThan(0);
  107 |   const p = profiles[0];
  108 |   const f = p.features || {};
  109 |   expect(f.measurement_source).toBe('uploaded_audio');
  110 |   expect(p.algorithm_version || f.algorithm_version).toBeTruthy();
  111 |   expect(f.stability).not.toBe(0.8);
  112 |   expect(f.confidence).not.toBe(0.75);
  113 |   expect(f.brightness).not.toBe(0.5);
  114 |   expect(f.voiced_ratio).toBeGreaterThan(0);
  115 |   expect(f.min_midi).not.toBeNull();
  116 | });
  117 | 
  118 | test('人工自评明确标注非声学检测，未测字段显示尚未测量', async ({ page, request }) => {
  119 |   const d = await signIn(page, request, 'manual');
  120 |   await gotoHash(page, 'test');
  121 |   await page.locator('[data-action="lab-test-mode:manual"]').click();
  122 |   await expect(page.locator('body')).toContainText('人工自评 · 仅记录你选择的音高');
  123 |   await expect(page.locator('body')).toContainText('非声学检测');
  124 |   await page.locator('[data-action="lab-manual-submit"]').click();
  125 |   await expect(page.locator('body')).toContainText('尚未测量', { timeout: 20_000 });
  126 | 
  127 |   const res = await request.get(`${API}/voice/profiles`, {
  128 |     headers: { Authorization: `Bearer ${d.token}` },
  129 |   });
  130 |   const f = ((await res.json()).profiles[0] || {}).features || {};
  131 |   expect(f.measurement_source).toBe('manual_assessment');
  132 |   expect(f.brightness ?? null).toBeNull();
  133 |   expect(f.voiced_ratio ?? null).toBeNull();
  134 |   expect(f.pitch_deviation ?? null).toBeNull();
  135 | });
  136 | 
  137 | test('推荐参数完整交接并在创作页回显', async ({ page, request }) => {
  138 |   await signIn(page, request, 'handoff');
  139 |   await gotoHash(page, 'voice');
  140 |   await uploadWav(page);
  141 |   await expect(page.locator('body')).toContainText(/上传音频分析|声音画像/, { timeout: 30_000 });
  142 | 
  143 |   await gotoHash(page, 'recommend');
  144 |   const handoffBtn = page.locator('[data-action="lab-handoff"]');
> 145 |   await expect(handoffBtn).toBeVisible({ timeout: 20_000 });
      |                            ^ Error: expect(locator).toBeVisible() failed
  146 |   await handoffBtn.click();
  147 |   await expect.poll(() => page.evaluate(() => location.hash)).toBe('#create');
  148 | 
  149 |   const h = await page.evaluate(() => {
  150 |     try { return JSON.parse(sessionStorage.getItem('zx-creation-handoff') || 'null'); }
  151 |     catch (e) { return null; }
  152 |   });
  153 |   expect(h).toBeTruthy();
  154 |   for (const k of ['voice_profile_id', 'profile_version', 'topic', 'recommended_style',
  155 |     'bpm', 'key', 'mode', 'min_midi', 'max_midi', 'comfortable_range']) {
  156 |     expect(h).toHaveProperty(k);
  157 |   }
  158 |   await expect(page.locator('body')).toContainText('已带入的声音参数');
  159 |   await expect(page.locator('body')).toContainText('音域约束');
  160 |   await expect(page.locator('body')).toContainText('画像版本');
  161 | });
  162 | 
  163 | test('退出并切换账号后清空声音画像与播放器私有状态', async ({ page, request }) => {
  164 |   await signIn(page, request, 'isoA');
  165 |   await gotoHash(page, 'voice');
  166 |   await uploadWav(page);
  167 |   await expect(page.locator('body')).toContainText(/上传音频分析|声音画像/, { timeout: 30_000 });
  168 | 
  169 |   const cleared = await page.evaluate(() => {
  170 |     if (typeof window.zxLogout === 'function') window.zxLogout();
  171 |     return {
  172 |       token: localStorage.getItem('zx-token'),
  173 |       user: localStorage.getItem('zx-user'),
  174 |       epoch: window.ZXVoiceLab ? ZXVoiceLab.epoch() : -1,
  175 |     };
  176 |   });
  177 |   expect(cleared.token).toBeNull();
  178 |   expect(cleared.user).toBeNull();
  179 | 
  180 |   const b = await register(request, 'isoB');
  181 |   await page.evaluate(([t, u]) => {
  182 |     localStorage.setItem('zx-token', t);
  183 |     localStorage.setItem('zx-user', JSON.stringify(u));
  184 |   }, [b.token, b.user]);
  185 |   await page.reload();
  186 |   await gotoHash(page, 'voice');
  187 | 
  188 |   const res = await request.get(`${API}/voice/profiles`, {
  189 |     headers: { Authorization: `Bearer ${b.token}` },
  190 |   });
  191 |   expect((await res.json()).profiles).toHaveLength(0);
  192 |   await expect(page.locator('body')).not.toContainText('冒烟声色');
  193 | });
  194 | 
  195 | test('会话代际递增且旧请求被标记为失效', async ({ page, request }) => {
  196 |   await signIn(page, request, 'epoch');
  197 |   const e1 = await page.evaluate(() => window.ZXVoiceLab.epoch());
  198 |   await page.evaluate(() => window.ZXVoiceLab.onSessionChange({ id: 'another-user' }));
  199 |   const e2 = await page.evaluate(() => window.ZXVoiceLab.epoch());
  200 |   expect(e2).toBeGreaterThan(e1);
  201 |   const stale = await page.evaluate(() => window.ZXVoiceLab.isStale({ status: 499 }));
  202 |   expect(stale).toBe(true);
  203 | });
  204 | 
  205 | test('取消录音不产生上传请求', async ({ page, request }) => {
  206 |   await signIn(page, request, 'rec');
  207 |   let uploads = 0;
  208 |   await page.route('**/api/v1/voice/upload**', async (route) => {
  209 |     uploads += 1;
  210 |     await route.continue();
  211 |   });
  212 |   await gotoHash(page, 'voice');
  213 |   await page.locator('[data-action="lab-record"]').click();
  214 |   await page.waitForTimeout(800);
  215 |   const cancel = page.locator('[data-action="lab-rec-cancel"]');
  216 |   if (await cancel.count()) await cancel.click();
  217 |   await page.waitForTimeout(500);
  218 |   expect(uploads).toBe(0);
  219 |   await page.unroute('**/api/v1/voice/upload**');
  220 | });
  221 | 
```