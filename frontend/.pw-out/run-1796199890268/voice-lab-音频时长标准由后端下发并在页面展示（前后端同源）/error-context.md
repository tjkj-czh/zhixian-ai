# Instructions

- Following Playwright test failed.
- Explain why, be concise, respect Playwright best practices.
- Provide a snippet of code with the fix, if possible.

# Test info

- Name: voice-lab.spec.mjs >> 音频时长标准由后端下发并在页面展示（前后端同源）
- Location: tests\e2e\voice-lab.spec.mjs:76:1

# Error details

```
Error: expect(locator).toContainText(expected) failed

Locator: locator('body')
Timeout: 15000ms
Expected pattern: /3\s*[–-]\s*60\s*秒/
Received string:  "·
首页AI创作声音测评音乐库作品广场创作工具布局深青首页精简首页浅色探索品牌首页沉浸播放会员中心文字体霞鹜文楷个人中心会员中心退出登录首页AI创作声音测评我的音乐我的收藏最近播放我的歌单 山水心歌12首思乡记18首国风精选26首原创作品8首闻弦知意，为你成歌。从你的声音出发，融合 AI 与音乐创作，为你谱写独一无二的原创歌曲。开始创作　→观看介绍声音测评探索你的音域与音色AI作词从灵感到动人歌词AI作曲生成专属旋律与和弦智能编曲多风格专业配器AI演唱用你的声音或AI歌声演绎音乐工作站从创作到成品一体化 为你推荐精选推荐新歌上架国风古韵情感抒怀治愈放松换一批03:42春江花月夜知弦AI · 古风04:05山居听雨清风子 · 国风03:28远方的家知弦AI · 思乡04:18长安雪墨云客 · 古风04:06星河入梦知弦AI · 治愈 精选推荐查看更多 ›268.4万国风雅韵古风 | 诗意 | 意境193.7万山水吟唱自然 | 风景 | 旅行321.0万情歌物语爱情 | 陪伴 | 告白148.6万家国壮歌战争 | 史诗 | 热血217.3万思乡记乡愁 | 亲情 | 回忆热门歌曲榜周榜月榜总榜1知音未晚知弦AI▷ 125.6万2高山流水知弦AI▷ 98.2万3故乡的月知弦AI▷ 87.9万4江南烟雨知弦AI▷ 76.3万5一念长安知弦AI▷ 63.8万······
"

Call log:
  - Expect "toContainText" locator('body') with timeout 15000ms
  - waiting for locator('body')
    33 × locator resolved to <body data-font="wenkai" class="zx-reference">…</body>
       - unexpected value "

首页AI创作声音测评音乐库作品广场创作工具布局深青首页精简首页浅色探索品牌首页沉浸播放会员中心文字体霞鹜文楷个人中心会员中心退出登录首页AI创作声音测评我的音乐我的收藏最近播放我的歌单 山水心歌12首思乡记18首国风精选26首原创作品8首闻弦知意，为你成歌。从你的声音出发，融合 AI 与音乐创作，为你谱写独一无二的原创歌曲。开始创作　→观看介绍声音测评探索你的音域与音色AI作词从灵感到动人歌词AI作曲生成专属旋律与和弦智能编曲多风格专业配器AI演唱用你的声音或AI歌声演绎音乐工作站从创作到成品一体化 为你推荐精选推荐新歌上架国风古韵情感抒怀治愈放松换一批03:42春江花月夜知弦AI · 古风04:05山居听雨清风子 · 国风03:28远方的家知弦AI · 思乡04:18长安雪墨云客 · 古风04:06星河入梦知弦AI · 治愈 精选推荐查看更多 ›268.4万国风雅韵古风 | 诗意 | 意境193.7万山水吟唱自然 | 风景 | 旅行321.0万情歌物语爱情 | 陪伴 | 告白148.6万家国壮歌战争 | 史诗 | 热血217.3万思乡记乡愁 | 亲情 | 回忆热门歌曲榜周榜月榜总榜1知音未晚知弦AI▷ 125.6万2高山流水知弦AI▷ 98.2万3故乡的月知弦AI▷ 87.9万4江南烟雨知弦AI▷ 76.3万5一念长安知弦AI▷ 63.8万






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
  - img "知弦"
  - heading "闻弦知意，为你成歌。" [level=1]
  - paragraph: 从你的声音出发，融合 AI 与音乐创作， 为你谱写独一无二的原创歌曲。
  - button "开始创作 →"
  - button "观看介绍"
  - link "声音测评 探索你的音域与音色":
    - /url: "#voice"
  - link "AI作词 从灵感到动人歌词":
    - /url: "#lyrics"
  - link "AI作曲 生成专属旋律与和弦":
    - /url: "#compose"
  - link "智能编曲 多风格专业配器":
    - /url: "#arrange"
  - link "AI演唱 用你的声音或AI歌声演绎":
    - /url: "#sing"
  - link "音乐工作站 从创作到成品一体化":
    - /url: "#studio"
  - heading "为你推荐" [level=2]
  - button "精选推荐"
  - button "新歌上架"
  - button "国风古韵"
  - button "情感抒怀"
  - button "治愈放松"
  - button "换一批"
  - article:
    - button "查看 春江花月夜"
    - text: 03:42 春江花月夜 知弦AI · 古风
  - article:
    - button "查看 山居听雨"
    - text: 04:05 山居听雨 清风子 · 国风
  - article:
    - button "查看 远方的家"
    - text: 03:28 远方的家 知弦AI · 思乡
  - article:
    - button "查看 长安雪"
    - text: 04:18 长安雪 墨云客 · 古风
  - article:
    - button "查看 星河入梦"
    - text: 04:06 星河入梦 知弦AI · 治愈
  - heading "精选推荐" [level=2]
  - link "查看更多 ›":
    - /url: "#discover"
  - article:
    - button "查看 国风雅韵": 268.4万
    - text: 国风雅韵 古风 | 诗意 | 意境
  - article:
    - button "查看 山水吟唱": 193.7万
    - text: 山水吟唱 自然 | 风景 | 旅行
  - article:
    - button "查看 情歌物语": 321.0万
    - text: 情歌物语 爱情 | 陪伴 | 告白
  - article:
    - button "查看 家国壮歌": 148.6万
    - text: 家国壮歌 战争 | 史诗 | 热血
  - article:
    - button "查看 思乡记": 217.3万
    - text: 思乡记 乡愁 | 亲情 | 回忆
  - complementary:
    - heading "热门歌曲榜" [level=2]
    - button "周榜"
    - button "月榜"
    - button "总榜"
    - text: 1 知音未晚 知弦AI ▷ 125.6万
    - button
    - text: 2 高山流水 知弦AI ▷ 98.2万
    - button
    - text: 3 故乡的月 知弦AI ▷ 87.9万
    - button
    - text: 4 江南烟雨 知弦AI ▷ 76.3万
    - button
    - text: 5 一念长安 知弦AI ▷ 63.8万
    - button
```

# Test source

```ts
  1   | // 第三阶段声音实验室端到端测试。
  2   | // 运行：npx playwright test --config playwright.stage3.config.mjs
  3   | //
  4   | // 覆盖：入口加载、音频标准同源、真实上传、人工/智能数据区分、未测字段、
  5   | //       推荐参数交接与创作页回显、多账号会话隔离、旧会话代际、录音取消。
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
  68  | test('独立入口加载第三阶段模块且沿用现有品牌样式', async ({ page }) => {
  69  |   await page.goto('/voice-lab.html');
  70  |   await expect(page).toHaveTitle(/知弦/);
  71  |   const loaded = await page.evaluate(() => !!(window.ZXCore && window.ZXVoiceLab));
  72  |   expect(loaded).toBe(true);
  73  |   await expect(page.locator('link[rel="stylesheet"]')).toHaveAttribute('href', /style\.css/);
  74  | });
  75  | 
  76  | test('音频时长标准由后端下发并在页面展示（前后端同源）', async ({ page, request }) => {
  77  |   const cfg = await (await request.get(`${API}/voice/config`)).json();
  78  |   expect(cfg.min_seconds).toBe(3);
  79  |   expect(cfg.max_seconds).toBe(60);
  80  |   expect(cfg.max_upload_mb).toBe(20);
  81  |   await signIn(page, request, 'cfg');
  82  |   await gotoHash(page, 'voice');
> 83  |   await expect(page.locator('body')).toContainText(
      |                                      ^ Error: expect(locator).toContainText(expected) failed
  84  |     new RegExp(`${cfg.min_seconds}\\s*[–-]\\s*${cfg.max_seconds}\\s*秒`));
  85  | });
  86  | 
  87  | test('上传 WAV 建立真实声学画像，不返回伪造固定值', async ({ page, request }) => {
  88  |   const d = await signIn(page, request, 'upload');
  89  |   await gotoHash(page, 'voice');
  90  |   await page.locator('#labVoiceFile').setInputFiles(wavFile());
  91  |   await expect(page.locator('body')).toContainText(/上传音频分析|声音画像/, { timeout: 30_000 });
  92  | 
  93  |   const res = await request.get(`${API}/voice/profiles`, {
  94  |     headers: { Authorization: `Bearer ${d.token}` },
  95  |   });
  96  |   const profiles = (await res.json()).profiles;
  97  |   expect(profiles.length).toBeGreaterThan(0);
  98  |   const p = profiles[0];
  99  |   const f = p.features || {};
  100 |   expect(f.measurement_source).toBe('uploaded_audio');
  101 |   expect(p.algorithm_version || f.algorithm_version).toBeTruthy();
  102 |   expect(f.stability).not.toBe(0.8);
  103 |   expect(f.confidence).not.toBe(0.75);
  104 |   expect(f.brightness).not.toBe(0.5);
  105 |   expect(f.voiced_ratio).toBeGreaterThan(0);
  106 |   expect(f.min_midi).not.toBeNull();
  107 | });
  108 | 
  109 | test('人工自评明确标注非声学检测，未测字段显示尚未测量', async ({ page, request }) => {
  110 |   const d = await signIn(page, request, 'manual');
  111 |   await gotoHash(page, 'test');
  112 |   await page.locator('[data-action="lab-test-mode:manual"]').click();
  113 |   await expect(page.locator('body')).toContainText('人工自评 · 仅记录你选择的音高');
  114 |   await expect(page.locator('body')).toContainText('非声学检测');
  115 |   await page.locator('[data-action="lab-manual-submit"]').click();
  116 |   await expect(page.locator('body')).toContainText('尚未测量', { timeout: 20_000 });
  117 | 
  118 |   const res = await request.get(`${API}/voice/profiles`, {
  119 |     headers: { Authorization: `Bearer ${d.token}` },
  120 |   });
  121 |   const f = ((await res.json()).profiles[0] || {}).features || {};
  122 |   expect(f.measurement_source).toBe('manual_assessment');
  123 |   expect(f.brightness ?? null).toBeNull();
  124 |   expect(f.voiced_ratio ?? null).toBeNull();
  125 |   expect(f.pitch_deviation ?? null).toBeNull();
  126 | });
  127 | 
  128 | test('推荐参数完整交接并在创作页回显', async ({ page, request }) => {
  129 |   await signIn(page, request, 'handoff');
  130 |   await gotoHash(page, 'voice');
  131 |   await page.locator('#labVoiceFile').setInputFiles(wavFile());
  132 |   await expect(page.locator('body')).toContainText(/上传音频分析|声音画像/, { timeout: 30_000 });
  133 | 
  134 |   await gotoHash(page, 'recommend');
  135 |   const handoffBtn = page.locator('[data-action="lab-handoff"]');
  136 |   await expect(handoffBtn).toBeVisible({ timeout: 20_000 });
  137 |   await handoffBtn.click();
  138 |   await expect.poll(() => page.evaluate(() => location.hash)).toBe('#create');
  139 | 
  140 |   const h = await page.evaluate(() => {
  141 |     try { return JSON.parse(sessionStorage.getItem('zx-creation-handoff') || 'null'); }
  142 |     catch (e) { return null; }
  143 |   });
  144 |   expect(h).toBeTruthy();
  145 |   for (const k of ['voice_profile_id', 'profile_version', 'topic', 'recommended_style',
  146 |     'bpm', 'key', 'mode', 'min_midi', 'max_midi', 'comfortable_range']) {
  147 |     expect(h).toHaveProperty(k);
  148 |   }
  149 |   await expect(page.locator('body')).toContainText('已带入的声音参数');
  150 |   await expect(page.locator('body')).toContainText('音域约束');
  151 |   await expect(page.locator('body')).toContainText('画像版本');
  152 | });
  153 | 
  154 | test('退出并切换账号后清空声音画像与播放器私有状态', async ({ page, request }) => {
  155 |   await signIn(page, request, 'isoA');
  156 |   await gotoHash(page, 'voice');
  157 |   await page.locator('#labVoiceFile').setInputFiles(wavFile());
  158 |   await expect(page.locator('body')).toContainText(/上传音频分析|声音画像/, { timeout: 30_000 });
  159 | 
  160 |   const cleared = await page.evaluate(() => {
  161 |     if (typeof zxLogout === 'function') zxLogout();
  162 |     return {
  163 |       token: localStorage.getItem('zx-token'),
  164 |       user: localStorage.getItem('zx-user'),
  165 |       epoch: window.ZXVoiceLab ? ZXVoiceLab.epoch() : -1,
  166 |     };
  167 |   });
  168 |   expect(cleared.token).toBeNull();
  169 |   expect(cleared.user).toBeNull();
  170 | 
  171 |   const b = await register(request, 'isoB');
  172 |   await page.evaluate(([t, u]) => {
  173 |     localStorage.setItem('zx-token', t);
  174 |     localStorage.setItem('zx-user', JSON.stringify(u));
  175 |   }, [b.token, b.user]);
  176 |   await page.reload();
  177 |   await gotoHash(page, 'voice');
  178 | 
  179 |   const res = await request.get(`${API}/voice/profiles`, {
  180 |     headers: { Authorization: `Bearer ${b.token}` },
  181 |   });
  182 |   expect((await res.json()).profiles).toHaveLength(0);
  183 |   await expect(page.locator('body')).not.toContainText('冒烟声色');
```