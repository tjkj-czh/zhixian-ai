# Instructions

- Following Playwright test failed.
- Explain why, be concise, respect Playwright best practices.
- Provide a snippet of code with the fix, if possible.

# Test info

- Name: voice-lab.spec.mjs >> 人工自评明确标注非声学检测，未测字段显示尚未测量
- Location: tests\e2e\voice-lab.spec.mjs:137:1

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
          - heading "引导式音域测试" [level=1] [ref=f1e110]
          - paragraph [ref=f1e111]: 先热身，再跟随钢琴音阶轻声演唱；不需要勉强达到极限音高。
        - generic [ref=f1e112]:
          - generic [ref=f1e113]:
            - heading "音阶跟唱 · 第 1 / 12 步" [level=2] [ref=f1e114]
            - generic [ref=f1e115]:
              - generic [ref=f1e116]: C3
              - paragraph [ref=f1e117]: 听取参考音，跟唱约 3 秒；能稳定唱出就点「能唱」
              - button "播放参考音" [ref=f1e118] [cursor=pointer]
              - button "能唱，记录" [ref=f1e121] [cursor=pointer]
              - button "下一音" [ref=f1e124] [cursor=pointer]
            - heading "已记录 0 个音" [level=3] [ref=f1e127]
            - paragraph [ref=f1e128]: 还没有记录，从低音区慢慢往上试
            - generic [ref=f1e129]:
              - generic [ref=f1e130] [cursor=pointer]: C2
              - generic [ref=f1e132] [cursor=pointer]
              - generic [ref=f1e134] [cursor=pointer]
              - generic [ref=f1e135] [cursor=pointer]
              - generic [ref=f1e137] [cursor=pointer]
              - generic [ref=f1e139] [cursor=pointer]
              - generic [ref=f1e141] [cursor=pointer]
              - generic [ref=f1e142] [cursor=pointer]: C3
              - generic [ref=f1e144] [cursor=pointer]
              - generic [ref=f1e146] [cursor=pointer]
              - generic [ref=f1e147] [cursor=pointer]
              - generic [ref=f1e149] [cursor=pointer]
              - generic [ref=f1e151] [cursor=pointer]
              - generic [ref=f1e153] [cursor=pointer]
              - generic [ref=f1e154] [cursor=pointer]: C4
              - generic [ref=f1e156] [cursor=pointer]
              - generic [ref=f1e158] [cursor=pointer]
              - generic [ref=f1e159] [cursor=pointer]
              - generic [ref=f1e161] [cursor=pointer]
              - generic [ref=f1e163] [cursor=pointer]
              - generic [ref=f1e165] [cursor=pointer]
              - generic [ref=f1e166] [cursor=pointer]: C5
              - generic [ref=f1e168] [cursor=pointer]
              - generic [ref=f1e170] [cursor=pointer]
              - generic [ref=f1e171] [cursor=pointer]
              - generic [ref=f1e173] [cursor=pointer]
              - generic [ref=f1e175] [cursor=pointer]
              - generic [ref=f1e177] [cursor=pointer]
          - generic [ref=f1e178]:
            - heading "录制或直接提交" [level=2] [ref=f1e179]
            - img "示意波形" [ref=f1e180]
            - paragraph [ref=f1e276]: 也可以录制一段清唱，由后端做真实音高检测。
            - button "录制跟唱" [ref=f1e277] [cursor=pointer]
            - button "提交测试结果" [ref=f1e280] [cursor=pointer]
            - button "清空记录" [ref=f1e283] [cursor=pointer]
            - generic [ref=f1e286]: 至少记录 2 个能稳定演唱的音高才能提交；结果会保存为一份声音画像。
```

# Test source

```ts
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
  110 |   await expect(page.locator('body')).toContainText(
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
> 140 |   await page.locator('[data-action="lab-test-mode:manual"]').click();
      |                                                              ^ Error: locator.click: Test timeout of 45000ms exceeded.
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
  211 |   expect((await res.json()).profiles).toHaveLength(0);
  212 |   await expect(page.locator('body')).not.toContainText('冒烟声色');
  213 | });
  214 | 
  215 | test('会话代际递增且旧请求被标记为失效', async ({ page, request }) => {
  216 |   await signIn(page, request, 'epoch');
  217 |   const e1 = await page.evaluate(() => window.ZXVoiceLab.epoch());
  218 |   await page.evaluate(() => window.ZXVoiceLab.onSessionChange({ id: 'another-user' }));
  219 |   const e2 = await page.evaluate(() => window.ZXVoiceLab.epoch());
  220 |   expect(e2).toBeGreaterThan(e1);
  221 |   const stale = await page.evaluate(() => window.ZXVoiceLab.isStale({ status: 499 }));
  222 |   expect(stale).toBe(true);
  223 | });
  224 | 
  225 | test('取消录音不产生上传请求', async ({ page, request }) => {
  226 |   await signIn(page, request, 'rec');
  227 |   let uploads = 0;
  228 |   await page.route('**/api/v1/voice/upload**', async (route) => {
  229 |     uploads += 1;
  230 |     await route.continue();
  231 |   });
  232 |   await gotoHash(page, 'voice');
  233 |   await page.locator('[data-action="lab-record"]').click();
  234 |   await page.waitForTimeout(800);
  235 |   const cancel = page.locator('[data-action="lab-rec-cancel"]');
  236 |   if (await cancel.count()) await cancel.click();
  237 |   await page.waitForTimeout(500);
  238 |   expect(uploads).toBe(0);
  239 |   await page.unroute('**/api/v1/voice/upload**');
  240 | });
```