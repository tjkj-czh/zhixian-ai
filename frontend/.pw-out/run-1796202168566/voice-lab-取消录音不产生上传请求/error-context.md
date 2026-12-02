# Instructions

- Following Playwright test failed.
- Explain why, be concise, respect Playwright best practices.
- Provide a snippet of code with the fix, if possible.

# Test info

- Name: voice-lab.spec.mjs >> 取消录音不产生上传请求
- Location: tests\e2e\voice-lab.spec.mjs:225:1

# Error details

```
Test timeout of 45000ms exceeded.
```

```
Error: locator.click: Test timeout of 45000ms exceeded.
Call log:
  - waiting for locator('[data-action="lab-record"]')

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
        - generic [ref=f1e110]:
          - text: 听音阁 · VOICE LAB
          - heading "声音测评" [level=1] [ref=f1e111]
          - paragraph [ref=f1e112]: 听见你的声音，找到属于你的旋律。
          - generic [ref=f1e113]: 从音域、音色到演唱能力，为每一次音乐创作建立专属声音档案。
        - generic [ref=f1e183]:
          - generic [ref=f1e184]:
            - generic [ref=f1e185]: "01"
            - heading "在线音域测试" [level=2] [ref=f1e189]
            - paragraph [ref=f1e190]: 跟随钢琴参考音，逐步探索你的舒适音区。
            - button "开始测试" [ref=f1e191] [cursor=pointer]
          - generic [ref=f1e194]:
            - generic [ref=f1e195]: "02"
            - heading "上传声音样本" [level=2] [ref=f1e199]
            - paragraph [ref=f1e200]: 使用已有清唱或演唱录音，建立个人声音档案。
            - button "选择音频" [ref=f1e201] [cursor=pointer]
          - generic [ref=f1e204]:
            - generic [ref=f1e205]: "03"
            - heading "实时录音" [level=2] [ref=f1e209]
            - paragraph [ref=f1e210]: 直接在浏览器内录制一段自然、舒适的清唱。
            - button "开始录音" [ref=f1e211] [cursor=pointer]
        - generic [ref=f1e214]:
          - generic [ref=f1e215]:
            - generic [ref=f1e216]:
              - heading "我的声音画像" [level=2] [ref=f1e217]
              - generic [ref=f1e218]: 尚未建立
            - generic [ref=f1e219]:
              - heading "拖拽 WAV 音频到这里，或选择文件" [level=3] [ref=f1e222]
              - generic [ref=f1e223]: 仅支持 WAV · 单文件不超过 20MB · 建议 10–20 秒清唱
              - button "选择音频" [ref=f1e224] [cursor=pointer]
          - generic [ref=f1e227]:
            - heading "你的声音，值得被听懂" [level=2] [ref=f1e231]
            - paragraph [ref=f1e232]: 完成测评后，查看音域、音准与演唱方向，寻找更适合你的歌曲。
            - button "查看声音报告" [ref=f1e233] [cursor=pointer]
            - button "探索推荐歌曲" [ref=f1e236] [cursor=pointer]
            - generic [ref=f1e239]: 声音画像只用于创作适配，不会用于模型训练或声音克隆。
```

# Test source

```ts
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
> 233 |   await page.locator('[data-action="lab-record"]').click();
      |                                                    ^ Error: locator.click: Test timeout of 45000ms exceeded.
  234 |   await page.waitForTimeout(800);
  235 |   const cancel = page.locator('[data-action="lab-rec-cancel"]');
  236 |   if (await cancel.count()) await cancel.click();
  237 |   await page.waitForTimeout(500);
  238 |   expect(uploads).toBe(0);
  239 |   await page.unroute('**/api/v1/voice/upload**');
  240 | });
  241 | 
```