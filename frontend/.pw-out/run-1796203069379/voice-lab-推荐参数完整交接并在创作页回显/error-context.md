# Instructions

- Following Playwright test failed.
- Explain why, be concise, respect Playwright best practices.
- Provide a snippet of code with the fix, if possible.

# Test info

- Name: voice-lab.spec.mjs >> 推荐参数完整交接并在创作页回显
- Location: tests\e2e\voice-lab.spec.mjs:156:1

# Error details

```
Error: expect(locator).toContainText(expected) failed

Locator: locator('body')
Timeout: 15000ms
- Expected substring  -  1
+ Received string     + 10

- 已带入的声音参数
+
+
+ 首页AI创作声音测评音乐库作品广场创作工具布局深青首页精简首页浅色探索品牌首页沉浸播放会员中心文字体霞鹜文楷个人中心会员中心退出登录首页AI创作声音测评我的音乐我的收藏最近播放我的歌单 山水心歌12首思乡记18首国风精选26首原创作品8首AI 创作工坊你的灵感，我们为你谱成歌创作主题选择题材与风格灵感描述输入故事或关键词声音设置使用你的声音或AI歌手生成歌曲获得完整作品创作主题 必填爱情思乡风景战争励志赞美自定义灵感描述 必填我想写一首思乡的歌，讲述一个年轻人离开家乡多年，想念父母，也怀念小时候村口的老树。歌曲温暖、有希望。50/500 你的声音档案将用于个性化音乐适配查看声音档案 ›风格与设置音乐风格国风民谣国风民谣国风 · 抒情流行民谣史诗交响摇滚R&B纯音乐情感基调温暖 · 怀念温暖 · 怀念深情 · 浪漫悲壮 · 激昂宁静 · 治愈欢乐 · 轻快歌曲节奏中速 (70–90 BPM)中速 (70–90 BPM)慢速 (50–70 BPM)快速 (100–140 BPM)演唱方式AI 歌手AI 歌手本人录唱授权音库创作模式智能创作智能创作专业创作本地创作开始生成歌曲与子期对话原型预览：生成能力待接入音乐模型。
+
+
+
+
+
+
+

Call log:
  - Expect "toContainText" locator('body') with timeout 15000ms
  - waiting for locator('body')
    9 × locator resolved to <body data-font="wenkai" class="zx-reference">…</body>
      - unexpected value "

首页AI创作声音测评音乐库作品广场创作工具布局深青首页精简首页浅色探索品牌首页沉浸播放会员中心文字体霞鹜文楷个人中心会员中心退出登录首页AI创作声音测评我的音乐我的收藏最近播放我的歌单 山水心歌12首思乡记18首国风精选26首原创作品8首AI 创作工坊你的灵感，我们为你谱成歌创作主题选择题材与风格灵感描述输入故事或关键词声音设置使用你的声音或AI歌手生成歌曲获得完整作品创作主题 必填爱情思乡风景战争励志赞美自定义灵感描述 必填我想写一首思乡的歌，讲述一个年轻人离开家乡多年，想念父母，也怀念小时候村口的老树。歌曲温暖、有希望。50/500 你的声音档案将用于个性化音乐适配查看声音档案 ›风格与设置音乐风格国风民谣国风民谣国风 · 抒情流行民谣史诗交响摇滚R&B纯音乐情感基调温暖 · 怀念温暖 · 怀念深情 · 浪漫悲壮 · 激昂宁静 · 治愈欢乐 · 轻快歌曲节奏中速 (70–90 BPM)中速 (70–90 BPM)慢速 (50–70 BPM)快速 (100–140 BPM)演唱方式AI 歌手AI 歌手本人录唱授权音库创作模式智能创作智能创作专业创作本地创作开始生成歌曲与子期对话原型预览：生成能力待接入音乐模型。






已带上声音参数，创作页将按你的音域约束"
    24 × locator resolved to <body data-font="wenkai" class="zx-reference">…</body>
       - unexpected value "

首页AI创作声音测评音乐库作品广场创作工具布局深青首页精简首页浅色探索品牌首页沉浸播放会员中心文字体霞鹜文楷个人中心会员中心退出登录首页AI创作声音测评我的音乐我的收藏最近播放我的歌单 山水心歌12首思乡记18首国风精选26首原创作品8首AI 创作工坊你的灵感，我们为你谱成歌创作主题选择题材与风格灵感描述输入故事或关键词声音设置使用你的声音或AI歌手生成歌曲获得完整作品创作主题 必填爱情思乡风景战争励志赞美自定义灵感描述 必填我想写一首思乡的歌，讲述一个年轻人离开家乡多年，想念父母，也怀念小时候村口的老树。歌曲温暖、有希望。50/500 你的声音档案将用于个性化音乐适配查看声音档案 ›风格与设置音乐风格国风民谣国风民谣国风 · 抒情流行民谣史诗交响摇滚R&B纯音乐情感基调温暖 · 怀念温暖 · 怀念深情 · 浪漫悲壮 · 激昂宁静 · 治愈欢乐 · 轻快歌曲节奏中速 (70–90 BPM)中速 (70–90 BPM)慢速 (50–70 BPM)快速 (100–140 BPM)演唱方式AI 歌手AI 歌手本人录唱授权音库创作模式智能创作智能创作专业创作本地创作开始生成歌曲与子期对话原型预览：生成能力待接入音乐模型。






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
  - heading "AI 创作工坊" [level=1]
  - paragraph: 你的灵感，我们为你谱成歌
  - text: 创作主题 选择题材与风格 灵感描述 输入故事或关键词 声音设置 使用你的声音或AI歌手 生成歌曲 获得完整作品
  - heading "创作主题 必填" [level=3]:
    - text: 创作主题
    - emphasis: 必填
  - button "爱情"
  - button "思乡"
  - button "风景"
  - button "战争"
  - button "励志"
  - button "赞美"
  - button "自定义"
  - heading "灵感描述 必填" [level=3]:
    - text: 灵感描述
    - emphasis: 必填
  - textbox "讲述你的故事、人物、场景和情感...": 我想写一首思乡的歌，讲述一个年轻人离开家乡多年，想念父母，也怀念小时候村口的老树。歌曲温暖、有希望。
  - text: 50/500 你的声音档案将用于个性化音乐适配
  - link "查看声音档案 ›":
    - /url: "#report"
  - heading "风格与设置" [level=3]
  - text: 音乐风格
  - button "国风民谣"
  - text: 情感基调
  - button "温暖 · 怀念"
  - text: 歌曲节奏
  - button "中速 (70–90 BPM)"
  - text: 演唱方式
  - button "AI 歌手"
  - text: 创作模式
  - button "智能创作"
  - button "开始生成歌曲"
  - button "与子期对话"
  - text: 原型预览：生成能力待接入音乐模型。
```

# Test source

```ts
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
> 178 |   await expect(page.locator('body')).toContainText('已带入的声音参数');
      |                                      ^ Error: expect(locator).toContainText(expected) failed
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
  241 | 
```