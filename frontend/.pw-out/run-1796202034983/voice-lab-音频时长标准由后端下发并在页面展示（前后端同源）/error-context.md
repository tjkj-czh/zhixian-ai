# Instructions

- Following Playwright test failed.
- Explain why, be concise, respect Playwright best practices.
- Provide a snippet of code with the fix, if possible.

# Test info

- Name: voice-lab.spec.mjs >> 音频时长标准由后端下发并在页面展示（前后端同源）
- Location: tests\e2e\voice-lab.spec.mjs:103:1

# Error details

```
Error: expect(locator).toContainText(expected) failed

Locator: locator('body')
Timeout: 15000ms
Expected pattern: /3\s*[–-]\s*60\s*秒/
Received string:  "·
首页AI创作声音测评音乐库作品广场创作工具布局深青首页精简首页浅色探索品牌首页沉浸播放会员中心文字体霞鹜文楷个人中心会员中心退出登录首页AI创作声音测评我的音乐我的收藏最近播放我的歌单 山水心歌12首思乡记18首国风精选26首原创作品8首声音实验室音域测试声音报告歌曲推荐听音阁 · VOICE LAB声音测评听见你的声音，找到属于你的旋律。从音域、音色到演唱能力，为每一次音乐创作建立专属声音档案。01在线音域测试跟随钢琴参考音，逐步探索你的舒适音区。开始测试02上传声音样本使用已有清唱或演唱录音，建立个人声音档案。选择音频03实时录音直接在浏览器内录制一段自然、舒适的清唱。开始录音我的声音画像尚未建立拖拽 WAV 音频到这里，或选择文件仅支持 WAV · 单文件不超过 20MB · 建议 10–20 秒清唱选择音频你的声音，值得被听懂完成测评后，查看音域、音准与演唱方向，寻找更适合你的歌曲。查看声音报告探索推荐歌曲声音画像只用于创作适配，不会用于模型训练或声音克隆。······
"

Call log:
  - Expect "toContainText" locator('body') with timeout 15000ms
  - waiting for locator('body')
    33 × locator resolved to <body data-font="wenkai" class="zx-reference">…</body>
       - unexpected value "

首页AI创作声音测评音乐库作品广场创作工具布局深青首页精简首页浅色探索品牌首页沉浸播放会员中心文字体霞鹜文楷个人中心会员中心退出登录首页AI创作声音测评我的音乐我的收藏最近播放我的歌单 山水心歌12首思乡记18首国风精选26首原创作品8首声音实验室音域测试声音报告歌曲推荐听音阁 · VOICE LAB声音测评听见你的声音，找到属于你的旋律。从音域、音色到演唱能力，为每一次音乐创作建立专属声音档案。01在线音域测试跟随钢琴参考音，逐步探索你的舒适音区。开始测试02上传声音样本使用已有清唱或演唱录音，建立个人声音档案。选择音频03实时录音直接在浏览器内录制一段自然、舒适的清唱。开始录音我的声音画像尚未建立拖拽 WAV 音频到这里，或选择文件仅支持 WAV · 单文件不超过 20MB · 建议 10–20 秒清唱选择音频你的声音，值得被听懂完成测评后，查看音域、音准与演唱方向，寻找更适合你的歌曲。查看声音报告探索推荐歌曲声音画像只用于创作适配，不会用于模型训练或声音克隆。






"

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
  - text: 听音阁 · VOICE LAB
  - heading "声音测评" [level=1]
  - paragraph: 听见你的声音，找到属于你的旋律。
  - text: 从音域、音色到演唱能力，为每一次音乐创作建立专属声音档案。 01
  - heading "在线音域测试" [level=2]
  - paragraph: 跟随钢琴参考音，逐步探索你的舒适音区。
  - button "开始测试"
  - text: "02"
  - heading "上传声音样本" [level=2]
  - paragraph: 使用已有清唱或演唱录音，建立个人声音档案。
  - button "选择音频"
  - text: "03"
  - heading "实时录音" [level=2]
  - paragraph: 直接在浏览器内录制一段自然、舒适的清唱。
  - button "开始录音"
  - heading "我的声音画像" [level=2]
  - text: 尚未建立
  - heading "拖拽 WAV 音频到这里，或选择文件" [level=3]
  - text: 仅支持 WAV · 单文件不超过 20MB · 建议 10–20 秒清唱
  - button "选择音频"
  - heading "你的声音，值得被听懂" [level=2]
  - paragraph: 完成测评后，查看音域、音准与演唱方向，寻找更适合你的歌曲。
  - button "查看声音报告"
  - button "探索推荐歌曲"
  - text: 声音画像只用于创作适配，不会用于模型训练或声音克隆。
```

# Test source

```ts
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
  70  |   const btn = page.locator('[data-action="lab-upload"]').first();
  71  |   await expect(btn).toBeVisible({ timeout: 15_000 });
  72  |   const [chooser] = await Promise.all([
  73  |     page.waitForEvent('filechooser'),
  74  |     btn.click(),
  75  |   ]);
  76  |   await chooser.setFiles(wavFile());
  77  | }
  78  | 
  79  | /**
  80  |  * 以「后端真实画像列表」作为上传完成信号。
  81  |  * 不能用页面文案判断：voice 页初始就渲染「我的声音画像」，且上传成功后脚本会
  82  |  * 强制跳转 #report，宽松文案断言会在上传完成前就命中，导致后续查询/切页过早。
  83  |  */
  84  | async function waitForUploaded(request, token) {
  85  |   await expect.poll(async () => {
  86  |     const r = await request.get(`${API}/voice/profiles`, {
  87  |       headers: { Authorization: `Bearer ${token}` },
  88  |     });
  89  |     if (r.status() !== 200) return 0;
  90  |     const j = await r.json();
  91  |     return (j.profiles || []).length;
  92  |   }, { timeout: 30_000, intervals: [200, 400, 800] }).toBeGreaterThan(0);
  93  | }
  94  | 
  95  | test('独立入口加载第三阶段模块且沿用现有品牌样式', async ({ page }) => {
  96  |   await page.goto('/voice-lab.html');
  97  |   await expect(page).toHaveTitle(/知弦/);
  98  |   const loaded = await page.evaluate(() => !!(window.ZXCore && window.ZXVoiceLab));
  99  |   expect(loaded).toBe(true);
  100 |   await expect(page.locator('link[rel="stylesheet"]')).toHaveAttribute('href', /style\.css/);
  101 | });
  102 | 
  103 | test('音频时长标准由后端下发并在页面展示（前后端同源）', async ({ page, request }) => {
  104 |   const cfg = await (await request.get(`${API}/voice/config`)).json();
  105 |   expect(cfg.min_seconds).toBe(3);
  106 |   expect(cfg.max_seconds).toBe(60);
  107 |   expect(cfg.max_upload_mb).toBe(20);
  108 |   await signIn(page, request, 'cfg');
  109 |   await gotoHash(page, 'voice');
> 110 |   await expect(page.locator('body')).toContainText(
      |                                      ^ Error: expect(locator).toContainText(expected) failed
  111 |     new RegExp(`${cfg.min_seconds}\\s*[–-]\\s*${cfg.max_seconds}\\s*秒`));
  112 | });
  113 | 
  114 | test('上传 WAV 建立真实声学画像，不返回伪造固定值', async ({ page, request }) => {
  115 |   const d = await signIn(page, request, 'upload');
  116 |   await gotoHash(page, 'voice');
  117 |   await uploadWav(page);
  118 |   await waitForUploaded(request, d.token);
  119 |   await expect(page.locator('body')).toContainText('上传音频分析');
  120 | 
  121 |   const res = await request.get(`${API}/voice/profiles`, {
  122 |     headers: { Authorization: `Bearer ${d.token}` },
  123 |   });
  124 |   const profiles = (await res.json()).profiles;
  125 |   expect(profiles.length).toBeGreaterThan(0);
  126 |   const p = profiles[0];
  127 |   const f = p.features || {};
  128 |   expect(f.measurement_source).toBe('uploaded_audio');
  129 |   expect(p.algorithm_version || f.algorithm_version).toBeTruthy();
  130 |   expect(f.stability).not.toBe(0.8);
  131 |   expect(f.confidence).not.toBe(0.75);
  132 |   expect(f.brightness).not.toBe(0.5);
  133 |   expect(f.voiced_ratio).toBeGreaterThan(0);
  134 |   expect(f.min_midi).not.toBeNull();
  135 | });
  136 | 
  137 | test('人工自评明确标注非声学检测，未测字段显示尚未测量', async ({ page, request }) => {
  138 |   const d = await signIn(page, request, 'manual');
  139 |   await gotoHash(page, 'test');
  140 |   await page.locator('[data-action="lab-test-mode:manual"]').click();
  141 |   await expect(page.locator('body')).toContainText('人工自评 · 仅记录你选择的音高');
  142 |   await expect(page.locator('body')).toContainText('非声学检测');
  143 |   await page.locator('[data-action="lab-manual-submit"]').click();
  144 |   await expect(page.locator('body')).toContainText('尚未测量', { timeout: 20_000 });
  145 | 
  146 |   const res = await request.get(`${API}/voice/profiles`, {
  147 |     headers: { Authorization: `Bearer ${d.token}` },
  148 |   });
  149 |   const f = ((await res.json()).profiles[0] || {}).features || {};
  150 |   expect(f.measurement_source).toBe('manual_assessment');
  151 |   expect(f.brightness ?? null).toBeNull();
  152 |   expect(f.voiced_ratio ?? null).toBeNull();
  153 |   expect(f.pitch_deviation ?? null).toBeNull();
  154 | });
  155 | 
  156 | test('推荐参数完整交接并在创作页回显', async ({ page, request }) => {
  157 |   const d = await signIn(page, request, 'handoff');
  158 |   await gotoHash(page, 'voice');
  159 |   await uploadWav(page);
  160 |   await waitForUploaded(request, d.token);
  161 | 
  162 |   // 上传完成后再切换页面：上传成功会强制 hash=#report，过早切页会被覆盖。
  163 |   await gotoHash(page, 'recommend');
  164 |   const handoffBtn = page.locator('[data-action="lab-handoff"]');
  165 |   await expect(handoffBtn).toBeVisible({ timeout: 20_000 });
  166 |   await handoffBtn.click();
  167 |   await expect.poll(() => page.evaluate(() => location.hash)).toBe('#create');
  168 | 
  169 |   const h = await page.evaluate(() => {
  170 |     try { return JSON.parse(sessionStorage.getItem('zx-creation-handoff') || 'null'); }
  171 |     catch (e) { return null; }
  172 |   });
  173 |   expect(h).toBeTruthy();
  174 |   for (const k of ['voice_profile_id', 'profile_version', 'topic', 'recommended_style',
  175 |     'bpm', 'key', 'mode', 'min_midi', 'max_midi', 'comfortable_range']) {
  176 |     expect(h).toHaveProperty(k);
  177 |   }
  178 |   await expect(page.locator('body')).toContainText('已带入的声音参数');
  179 |   await expect(page.locator('body')).toContainText('音域约束');
  180 |   await expect(page.locator('body')).toContainText('画像版本');
  181 | });
  182 | 
  183 | test('退出并切换账号后清空声音画像与播放器私有状态', async ({ page, request }) => {
  184 |   const d = await signIn(page, request, 'isoA');
  185 |   await gotoHash(page, 'voice');
  186 |   await uploadWav(page);
  187 |   await waitForUploaded(request, d.token);
  188 | 
  189 |   const cleared = await page.evaluate(() => {
  190 |     if (typeof window.zxLogout === 'function') window.zxLogout();
  191 |     return {
  192 |       token: localStorage.getItem('zx-token'),
  193 |       user: localStorage.getItem('zx-user'),
  194 |       epoch: window.ZXVoiceLab ? ZXVoiceLab.epoch() : -1,
  195 |     };
  196 |   });
  197 |   expect(cleared.token).toBeNull();
  198 |   expect(cleared.user).toBeNull();
  199 | 
  200 |   const b = await register(request, 'isoB');
  201 |   await page.evaluate(([t, u]) => {
  202 |     localStorage.setItem('zx-token', t);
  203 |     localStorage.setItem('zx-user', JSON.stringify(u));
  204 |   }, [b.token, b.user]);
  205 |   await page.reload();
  206 |   await gotoHash(page, 'voice');
  207 | 
  208 |   const res = await request.get(`${API}/voice/profiles`, {
  209 |     headers: { Authorization: `Bearer ${b.token}` },
  210 |   });
```