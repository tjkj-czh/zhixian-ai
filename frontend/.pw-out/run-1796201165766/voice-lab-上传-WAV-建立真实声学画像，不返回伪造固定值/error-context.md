# Instructions

- Following Playwright test failed.
- Explain why, be concise, respect Playwright best practices.
- Provide a snippet of code with the fix, if possible.

# Test info

- Name: voice-lab.spec.mjs >> 上传 WAV 建立真实声学画像，不返回伪造固定值
- Location: tests\e2e\voice-lab.spec.mjs:96:1

# Error details

```
Error: expect(received).toBeGreaterThan(expected)

Expected: > 0
Received:   0
```

# Page snapshot

```yaml
- generic [active] [ref=f1e1]:
  - generic [ref=f1e3]:
    - banner [ref=f1e4]:
      - link [ref=f1e5] [cursor=pointer]:
        - /url: "#home"
        - img "知弦" [ref=f1e6]
      - navigation [ref=f1e7]:
        - link "首页" [ref=f1e8] [cursor=pointer]:
          - /url: "#home"
        - link "AI创作" [ref=f1e12] [cursor=pointer]:
          - /url: "#create"
        - link "声音测评" [ref=f1e16] [cursor=pointer]:
          - /url: "#voice"
        - link "音乐库" [ref=f1e20] [cursor=pointer]:
          - /url: "#library"
        - link "作品广场" [ref=f1e24] [cursor=pointer]:
          - /url: "#discover"
        - link "创作工具" [ref=f1e28] [cursor=pointer]:
          - /url: "#studio"
      - generic [ref=f1e32]:
        - textbox "搜索音乐" [ref=f1e36]:
          - /placeholder: 搜索歌曲、歌单、创作者...
        - generic "切换页面布局" [ref=f1e37]: 布局
        - button [ref=f1e39] [cursor=pointer]
        - generic [ref=f1e42]:
          - link "个人中心" [ref=f1e43] [cursor=pointer]:
            - /url: "#profile"
          - button "账号与后台菜单" [ref=f1e45] [cursor=pointer]
    - complementary [ref=f1e46]:
      - navigation [ref=f1e47]:
        - link "首页" [ref=f1e48] [cursor=pointer]:
          - /url: "#home"
        - link "AI创作" [ref=f1e52] [cursor=pointer]:
          - /url: "#create"
        - link "声音测评" [ref=f1e56] [cursor=pointer]:
          - /url: "#voice"
        - link "我的音乐" [ref=f1e60] [cursor=pointer]:
          - /url: "#library"
        - link "我的收藏" [ref=f1e64] [cursor=pointer]:
          - /url: "#favorites"
        - link "最近播放" [ref=f1e68] [cursor=pointer]:
          - /url: "#history"
      - generic [ref=f1e73]:
        - text: 我的歌单
        - button [ref=f1e74] [cursor=pointer]
      - link "山水心歌 12首" [ref=f1e77] [cursor=pointer]:
        - /url: "#playlist"
        - generic [ref=f1e78]:
          - text: 山水心歌
          - generic [ref=f1e79]: 12首
      - link "思乡记 18首" [ref=f1e80] [cursor=pointer]:
        - /url: "#playlist"
        - generic [ref=f1e81]:
          - text: 思乡记
          - generic [ref=f1e82]: 18首
      - link "国风精选 26首" [ref=f1e83] [cursor=pointer]:
        - /url: "#playlist"
        - generic [ref=f1e84]:
          - text: 国风精选
          - generic [ref=f1e85]: 26首
      - link "原创作品 8首" [ref=f1e86] [cursor=pointer]:
        - /url: "#playlist"
        - generic [ref=f1e87]:
          - text: 原创作品
          - generic [ref=f1e88]: 8首
    - main [ref=f1e89]:
      - generic [ref=f1e90]:
        - navigation "功能导航" [ref=f1e91]:
          - link "声音实验室" [ref=f1e92] [cursor=pointer]:
            - /url: "#voice"
          - link "音域测试" [ref=f1e96] [cursor=pointer]:
            - /url: "#test"
          - link "声音报告" [ref=f1e100] [cursor=pointer]:
            - /url: "#report"
          - link "歌曲推荐" [ref=f1e104] [cursor=pointer]:
            - /url: "#recommend"
        - generic [ref=f1e108]:
          - generic [ref=f1e109]:
            - heading "个人声音分析报告" [level=1] [ref=f1e110]
            - paragraph [ref=f1e111]: 发现声音优势 · 找到适合自己的音乐方向
          - generic [ref=f1e112]: 报告来自后端对当前声音画像的真实分析；未测量字段显示“尚未测量”。
          - generic [ref=f1e113]:
            - generic [ref=f1e114]:
              - heading "声音画像 · voice" [level=2] [ref=f1e115]
              - generic [ref=f1e116]:
                - generic [ref=f1e117]:
                  - generic [ref=f1e118]: 音区位置
                  - generic [ref=f1e119]: 中低音区
                - generic [ref=f1e120]:
                  - generic [ref=f1e121]: 有效音域
                  - generic [ref=f1e122]: G3 – A3
                - generic [ref=f1e123]:
                  - generic [ref=f1e124]: 舒适音区
                  - generic [ref=f1e125]: G3 – A3
              - heading "测量明细" [level=3] [ref=f1e126]
              - generic [ref=f1e127]:
                - generic [ref=f1e128]: 有效音域
                - generic [ref=f1e129]: G3 – A3（2 半音）
              - generic [ref=f1e130]:
                - generic [ref=f1e131]: 舒适音区
                - generic [ref=f1e132]: G3 – A3
              - generic [ref=f1e133]:
                - generic [ref=f1e134]: 音区位置
                - generic [ref=f1e135]: 中低音区
              - generic [ref=f1e136]:
                - generic [ref=f1e137]: 明亮度
                - generic [ref=f1e138]: 8%
              - generic [ref=f1e139]:
                - generic [ref=f1e140]: 段内音准偏差
                - generic [ref=f1e141]: 8.5 音分（1 段）
              - generic [ref=f1e142]:
                - generic [ref=f1e143]: 目标音准稳定性
                - generic [ref=f1e144]: 尚未测量
              - generic [ref=f1e145]:
                - generic [ref=f1e146]: 分析可靠性
                - generic [ref=f1e147]: 90%
              - generic [ref=f1e148]:
                - generic [ref=f1e149]: 有效发声比例
                - generic [ref=f1e150]: 100%
              - generic [ref=f1e151]:
                - generic [ref=f1e152]: 音频质量
                - generic [ref=f1e153]: 良好
              - generic [ref=f1e154]:
                - generic [ref=f1e155]: 测评来源
                - generic [ref=f1e156]: 上传音频分析
              - generic [ref=f1e157]:
                - generic [ref=f1e158]: 算法版本
                - generic [ref=f1e159]: numpy-yin-1.0.0
              - generic [ref=f1e160]:
                - generic [ref=f1e161]: 测评时间
                - generic [ref=f1e162]: 2026/12/2 08:46:09
              - paragraph [ref=f1e163]: 音区位置只描述音高范围，不代表性别或专业声部。
            - generic [ref=f1e164]:
              - heading "演唱能力评估" [level=2] [ref=f1e165]
              - paragraph [ref=f1e166]: 自由演唱没有目标音高，因此不生成音准准确度评分。
              - generic [ref=f1e167]: 以上指标仅用于创作适配，不是声乐评级，也不代表生理条件。
              - button "查看适合演唱的歌曲" [ref=f1e168] [cursor=pointer]
              - button "重新测试" [ref=f1e171] [cursor=pointer]
              - button "上传新样本" [ref=f1e174] [cursor=pointer]
  - generic [ref=f1e177]: 已载入本地音频；点击播放试听后显示底部播放器。
```

# Test source

```ts
  6   | 
  7   | import { test, expect } from '@playwright/test';
  8   | 
  9   | const API = 'http://127.0.0.1:5000/api/v1';
  10  | 
  11  | /** 生成 5 秒带谐波与 vibrato 的单声部合成清唱 WAV（16bit / 22050Hz / mono）。 */
  12  | function makeWav(seconds = 5, f0 = 196) {
  13  |   const sr = 22050;
  14  |   const n = Math.floor(sr * seconds);
  15  |   const buf = Buffer.alloc(44 + n * 2);
  16  |   buf.write('RIFF', 0); buf.writeUInt32LE(36 + n * 2, 4); buf.write('WAVE', 8);
  17  |   buf.write('fmt ', 12); buf.writeUInt32LE(16, 16); buf.writeUInt16LE(1, 20);
  18  |   buf.writeUInt16LE(1, 22); buf.writeUInt32LE(sr, 24); buf.writeUInt32LE(sr * 2, 28);
  19  |   buf.writeUInt16LE(2, 32); buf.writeUInt16LE(16, 34);
  20  |   buf.write('data', 36); buf.writeUInt32LE(n * 2, 40);
  21  |   let phase = 0;
  22  |   for (let i = 0; i < n; i += 1) {
  23  |     const t = i / sr;
  24  |     const f = f0 * (1 + 0.01 * Math.sin(2 * Math.PI * 5 * t));
  25  |     phase += 2 * Math.PI * f / sr;
  26  |     const env = Math.min(1, t / 0.4) * (0.85 + 0.15 * Math.sin(2 * Math.PI * 0.7 * t));
  27  |     const v = (0.35 * Math.sin(phase) + 0.18 * Math.sin(2 * phase)
  28  |       + 0.08 * Math.sin(3 * phase)) * env;
  29  |     buf.writeInt16LE(Math.max(-32767, Math.min(32767, Math.round(v * 32767))), 44 + i * 2);
  30  |   }
  31  |   return buf;
  32  | }
  33  | 
  34  | async function register(request, tag) {
  35  |   const username = `e2e_${tag}_${Date.now().toString(36)}${Math.random().toString(36).slice(2, 6)}`;
  36  |   const res = await request.post(`${API}/auth/register`, {
  37  |     data: { username, password: 'E2e!pass123' },
  38  |   });
  39  |   const body = await res.json();
  40  |   expect(res.status(), JSON.stringify(body)).toBe(200);
  41  |   return body;
  42  | }
  43  | 
  44  | async function signIn(page, request, tag) {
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
> 106 |   expect(profiles.length).toBeGreaterThan(0);
      |                           ^ Error: expect(received).toBeGreaterThan(expected)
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
  145 |   await expect(handoffBtn).toBeVisible({ timeout: 20_000 });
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
```