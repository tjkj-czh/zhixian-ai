# Instructions

- Following Playwright test failed.
- Explain why, be concise, respect Playwright best practices.
- Provide a snippet of code with the fix, if possible.

# Test info

- Name: voice-lab.spec.mjs >> 人工自评明确标注非声学检测，未测字段显示尚未测量
- Location: tests\e2e\voice-lab.spec.mjs:109:1

# Error details

```
Test timeout of 45000ms exceeded.
```

```
Error: locator.click: Test timeout of 45000ms exceeded.
Call log:
  - waiting for locator('[data-action="lab-test-mode:manual"]')

```

# Page snapshot

```yaml
- generic [ref=f1e3]:
  - banner [ref=f1e4]:
    - link [ref=f1e5] [cursor=pointer]:
      - /url: "#home"
      - img "知弦" [ref=f1e6]
    - navigation [ref=f1e7]:
      - link "首页" [ref=f1e8] [cursor=pointer]:
        - /url: "#home"
      - link "AI创作" [ref=f1e10] [cursor=pointer]:
        - /url: "#create"
      - link "声音测评" [ref=f1e12] [cursor=pointer]:
        - /url: "#voice"
      - link "音乐库" [ref=f1e14] [cursor=pointer]:
        - /url: "#library"
      - link "作品广场" [ref=f1e16] [cursor=pointer]:
        - /url: "#discover"
      - link "创作工具" [ref=f1e18] [cursor=pointer]:
        - /url: "#studio"
    - generic [ref=f1e20]:
      - textbox "搜索音乐" [ref=f1e24]:
        - /placeholder: 搜索歌曲、歌单、创作者...
      - generic "切换页面布局" [ref=f1e25]: 布局
      - button [ref=f1e27] [cursor=pointer]
      - generic [ref=f1e30]:
        - link "个人中心" [ref=f1e31] [cursor=pointer]:
          - /url: "#profile"
        - button "账号与后台菜单" [ref=f1e33] [cursor=pointer]
  - complementary [ref=f1e34]:
    - navigation [ref=f1e35]:
      - link "首页" [ref=f1e36] [cursor=pointer]:
        - /url: "#home"
      - link "AI创作" [ref=f1e40] [cursor=pointer]:
        - /url: "#create"
      - link "声音测评" [ref=f1e44] [cursor=pointer]:
        - /url: "#voice"
      - link "我的音乐" [ref=f1e48] [cursor=pointer]:
        - /url: "#library"
      - link "我的收藏" [ref=f1e52] [cursor=pointer]:
        - /url: "#favorites"
      - link "最近播放" [ref=f1e56] [cursor=pointer]:
        - /url: "#history"
    - generic [ref=f1e61]:
      - text: 我的歌单
      - button [ref=f1e62] [cursor=pointer]
    - link "山水心歌 12首" [ref=f1e65] [cursor=pointer]:
      - /url: "#playlist"
      - generic [ref=f1e66]:
        - text: 山水心歌
        - generic [ref=f1e67]: 12首
    - link "思乡记 18首" [ref=f1e68] [cursor=pointer]:
      - /url: "#playlist"
      - generic [ref=f1e69]:
        - text: 思乡记
        - generic [ref=f1e70]: 18首
    - link "国风精选 26首" [ref=f1e71] [cursor=pointer]:
      - /url: "#playlist"
      - generic [ref=f1e72]:
        - text: 国风精选
        - generic [ref=f1e73]: 26首
    - link "原创作品 8首" [ref=f1e74] [cursor=pointer]:
      - /url: "#playlist"
      - generic [ref=f1e75]:
        - text: 原创作品
        - generic [ref=f1e76]: 8首
  - main [ref=f1e77]:
    - generic [ref=f1e79]:
      - img "知弦" [ref=f1e80]
      - heading "闻弦知意，为你成歌。" [level=1] [ref=f1e81]
      - paragraph [ref=f1e82]: 从你的声音出发，融合 AI 与音乐创作，为你谱写独一无二的原创歌曲。
      - generic [ref=f1e83]:
        - button "开始创作 →" [ref=f1e84] [cursor=pointer]
        - button "观看介绍" [ref=f1e87] [cursor=pointer]
    - generic [ref=f1e90]:
      - link "声音测评 探索你的音域与音色" [ref=f1e91] [cursor=pointer]:
        - /url: "#voice"
        - generic [ref=f1e94]:
          - text: 声音测评
          - generic [ref=f1e95]: 探索你的音域与音色
      - link "AI作词 从灵感到动人歌词" [ref=f1e96] [cursor=pointer]:
        - /url: "#lyrics"
        - generic [ref=f1e99]:
          - text: AI作词
          - generic [ref=f1e100]: 从灵感到动人歌词
      - link "AI作曲 生成专属旋律与和弦" [ref=f1e101] [cursor=pointer]:
        - /url: "#compose"
        - generic [ref=f1e104]:
          - text: AI作曲
          - generic [ref=f1e105]: 生成专属旋律与和弦
      - link "智能编曲 多风格专业配器" [ref=f1e106] [cursor=pointer]:
        - /url: "#arrange"
        - generic [ref=f1e109]:
          - text: 智能编曲
          - generic [ref=f1e110]: 多风格专业配器
      - link "AI演唱 用你的声音或AI歌声演绎" [ref=f1e111] [cursor=pointer]:
        - /url: "#sing"
        - generic [ref=f1e114]:
          - text: AI演唱
          - generic [ref=f1e115]: 用你的声音或AI歌声演绎
      - link "音乐工作站 从创作到成品一体化" [ref=f1e116] [cursor=pointer]:
        - /url: "#studio"
        - generic [ref=f1e119]:
          - text: 音乐工作站
          - generic [ref=f1e120]: 从创作到成品一体化
    - generic [ref=f1e121]:
      - generic [ref=f1e122]:
        - generic [ref=f1e123]:
          - heading "为你推荐" [level=2] [ref=f1e124]
          - generic [ref=f1e128]:
            - button "精选推荐" [ref=f1e129] [cursor=pointer]
            - button "新歌上架" [ref=f1e130] [cursor=pointer]
            - button "国风古韵" [ref=f1e131] [cursor=pointer]
            - button "情感抒怀" [ref=f1e132] [cursor=pointer]
            - button "治愈放松" [ref=f1e133] [cursor=pointer]
          - button "换一批" [ref=f1e134] [cursor=pointer]
        - generic [ref=f1e137]:
          - article [ref=f1e138]:
            - generic [ref=f1e139]:
              - button "查看 春江花月夜" [ref=f1e140] [cursor=pointer]
              - generic [ref=f1e143]: 03:42
            - generic [ref=f1e144]:
              - generic [ref=f1e145]: 春江花月夜
              - generic [ref=f1e146]: 知弦AI · 古风
          - article [ref=f1e147]:
            - generic [ref=f1e148]:
              - button "查看 山居听雨" [ref=f1e149] [cursor=pointer]
              - generic [ref=f1e152]: 04:05
            - generic [ref=f1e153]:
              - generic [ref=f1e154]: 山居听雨
              - generic [ref=f1e155]: 清风子 · 国风
          - article [ref=f1e156]:
            - generic [ref=f1e157]:
              - button "查看 远方的家" [ref=f1e158] [cursor=pointer]
              - generic [ref=f1e161]: 03:28
            - generic [ref=f1e162]:
              - generic [ref=f1e163]: 远方的家
              - generic [ref=f1e164]: 知弦AI · 思乡
          - article [ref=f1e165]:
            - generic [ref=f1e166]:
              - button "查看 长安雪" [ref=f1e167] [cursor=pointer]
              - generic [ref=f1e170]: 04:18
            - generic [ref=f1e171]:
              - generic [ref=f1e172]: 长安雪
              - generic [ref=f1e173]: 墨云客 · 古风
          - article [ref=f1e174]:
            - generic [ref=f1e175]:
              - button "查看 星河入梦" [ref=f1e176] [cursor=pointer]
              - generic [ref=f1e179]: 04:06
            - generic [ref=f1e180]:
              - generic [ref=f1e181]: 星河入梦
              - generic [ref=f1e182]: 知弦AI · 治愈
        - generic [ref=f1e183]:
          - heading "精选推荐" [level=2] [ref=f1e184]
          - link "查看更多 ›" [ref=f1e188] [cursor=pointer]:
            - /url: "#discover"
        - generic [ref=f1e189]:
          - article [ref=f1e190]:
            - button "查看 国风雅韵" [ref=f1e192] [cursor=pointer]: 268.4万
            - generic [ref=f1e195]:
              - generic [ref=f1e196]: 国风雅韵
              - generic [ref=f1e197]: 古风 | 诗意 | 意境
          - article [ref=f1e198]:
            - button "查看 山水吟唱" [ref=f1e200] [cursor=pointer]: 193.7万
            - generic [ref=f1e203]:
              - generic [ref=f1e204]: 山水吟唱
              - generic [ref=f1e205]: 自然 | 风景 | 旅行
          - article [ref=f1e206]:
            - button "查看 情歌物语" [ref=f1e208] [cursor=pointer]: 321.0万
            - generic [ref=f1e211]:
              - generic [ref=f1e212]: 情歌物语
              - generic [ref=f1e213]: 爱情 | 陪伴 | 告白
          - article [ref=f1e214]:
            - button "查看 家国壮歌" [ref=f1e216] [cursor=pointer]: 148.6万
            - generic [ref=f1e219]:
              - generic [ref=f1e220]: 家国壮歌
              - generic [ref=f1e221]: 战争 | 史诗 | 热血
          - article [ref=f1e222]:
            - button "查看 思乡记" [ref=f1e224] [cursor=pointer]: 217.3万
            - generic [ref=f1e227]:
              - generic [ref=f1e228]: 思乡记
              - generic [ref=f1e229]: 乡愁 | 亲情 | 回忆
      - complementary [ref=f1e230]:
        - generic [ref=f1e231]:
          - heading "热门歌曲榜" [level=2] [ref=f1e232]
          - generic [ref=f1e236]:
            - button "周榜" [ref=f1e237] [cursor=pointer]
            - button "月榜" [ref=f1e238] [cursor=pointer]
            - button "总榜" [ref=f1e239] [cursor=pointer]
        - generic [ref=f1e240]:
          - generic [ref=f1e241]: "1"
          - generic [ref=f1e242]:
            - text: 知音未晚
            - generic [ref=f1e243]: 知弦AI
          - generic [ref=f1e244]: ▷ 125.6万
          - button [ref=f1e245] [cursor=pointer]
        - generic [ref=f1e248]:
          - generic [ref=f1e249]: "2"
          - generic [ref=f1e250]:
            - text: 高山流水
            - generic [ref=f1e251]: 知弦AI
          - generic [ref=f1e252]: ▷ 98.2万
          - button [ref=f1e253] [cursor=pointer]
        - generic [ref=f1e256]:
          - generic [ref=f1e257]: "3"
          - generic [ref=f1e258]:
            - text: 故乡的月
            - generic [ref=f1e259]: 知弦AI
          - generic [ref=f1e260]: ▷ 87.9万
          - button [ref=f1e261] [cursor=pointer]
        - generic [ref=f1e264]:
          - generic [ref=f1e265]: "4"
          - generic [ref=f1e266]:
            - text: 江南烟雨
            - generic [ref=f1e267]: 知弦AI
          - generic [ref=f1e268]: ▷ 76.3万
          - button [ref=f1e269] [cursor=pointer]
        - generic [ref=f1e272]:
          - generic [ref=f1e273]: "5"
          - generic [ref=f1e274]:
            - text: 一念长安
            - generic [ref=f1e275]: 知弦AI
          - generic [ref=f1e276]: ▷ 63.8万
          - button [ref=f1e277] [cursor=pointer]
```

# Test source

```ts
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
  83  |   await expect(page.locator('body')).toContainText(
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
> 112 |   await page.locator('[data-action="lab-test-mode:manual"]').click();
      |                                                              ^ Error: locator.click: Test timeout of 45000ms exceeded.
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
  184 | });
  185 | 
  186 | test('会话代际递增且旧请求被标记为失效', async ({ page, request }) => {
  187 |   await signIn(page, request, 'epoch');
  188 |   const e1 = await page.evaluate(() => window.ZXVoiceLab.epoch());
  189 |   await page.evaluate(() => window.ZXVoiceLab.onSessionChange({ id: 'another-user' }));
  190 |   const e2 = await page.evaluate(() => window.ZXVoiceLab.epoch());
  191 |   expect(e2).toBeGreaterThan(e1);
  192 |   const stale = await page.evaluate(() => window.ZXVoiceLab.isStale({ status: 499 }));
  193 |   expect(stale).toBe(true);
  194 | });
  195 | 
  196 | test('取消录音不产生上传请求', async ({ page, request }) => {
  197 |   await signIn(page, request, 'rec');
  198 |   let uploads = 0;
  199 |   await page.route('**/api/v1/voice/upload**', async (route) => {
  200 |     uploads += 1;
  201 |     await route.continue();
  202 |   });
  203 |   await gotoHash(page, 'voice');
  204 |   await page.locator('[data-action="lab-record"]').click();
  205 |   await page.waitForTimeout(800);
  206 |   const cancel = page.locator('[data-action="lab-rec-cancel"]');
  207 |   if (await cancel.count()) await cancel.click();
  208 |   await page.waitForTimeout(500);
  209 |   expect(uploads).toBe(0);
  210 |   await page.unroute('**/api/v1/voice/upload**');
  211 | });
  212 | 
```