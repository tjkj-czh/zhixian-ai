import { chromium } from 'playwright';
import { writeFileSync } from 'node:fs';

const exe = 'C:\\Users\\Administrator\\AppData\\Local\\ms-playwright\\chromium_headless_shell-1248\\chrome-headless-shell-win64\\chrome-headless-shell.exe';
const out = { logs: [], cases: [] };
const browser = await chromium.launch({ executablePath: exe, headless: true, args: ['--no-sandbox'] });
const ctx = await browser.newContext({ viewport: { width: 1280, height: 800 } });
const page = await ctx.newPage();
page.on('console', m => { if (m.type() === 'error' || m.type() === 'warning') out.logs.push('CONSOLE ' + m.type() + ': ' + m.text().slice(0, 300)); });
page.on('pageerror', e => out.logs.push('PAGEERROR: ' + String(e.message).slice(0, 400)));
page.on('requestfailed', r => out.logs.push('REQFAIL: ' + r.url().slice(0, 160) + ' :: ' + (r.failure()?.errorText || '')));

async function snap(label) {
  const info = await page.evaluate(() => {
    const app = document.querySelector('#app');
    const dlg = document.querySelector('#dialog');
    const zapp = document.querySelector('.z-app');
    const panel = document.querySelector('#app .panel');
    const cs = zapp ? getComputedStyle(zapp) : null;
    return {
      url: location.href,
      title: document.title,
      appLen: app ? app.innerHTML.length : -1,
      appChildren: app ? app.children.length : -1,
      appText: app ? app.innerText.replace(/\s+/g, ' ').trim().slice(0, 500) : null,
      appHtmlHead: app ? app.innerHTML.slice(0, 600) : null,
      bodyText: document.body.innerText.replace(/\s+/g, ' ').trim().slice(0, 500),
      dialogOpen: dlg ? dlg.open : null,
      dialogHtmlHead: dlg ? dlg.innerHTML.slice(0, 400) : null,
      hasEngine: !!window.__ZX_ENGINE__,
      hasVoiceLab: !!window.ZXVoiceLab,
      zAppCount: document.querySelectorAll('.z-app').length,
      mainCount: document.querySelectorAll('.z-main').length,
      panelRect: panel ? (() => { const r = panel.getBoundingClientRect(); return { x: r.x, y: r.y, w: r.width, h: r.height, display: getComputedStyle(panel).display, visibility: getComputedStyle(panel).visibility }; })() : null,
      zappDisplay: cs ? cs.display : null,
      zappBg: cs ? cs.backgroundColor : null,
      mainInnerLen: document.querySelector('.z-main') ? document.querySelector('.z-main').innerHTML.length : -1,
    };
  });
  out.cases.push({ label, ...info });
}

// 清空会话后直接访问需要登录的页面
await page.goto('http://127.0.0.1:5180/#create', { waitUntil: 'load' });
await page.evaluate(() => localStorage.clear());
await page.reload({ waitUntil: 'load' });
await page.waitForTimeout(1200);
await snap('A_未登录_#create_初始');

// 首页对照
await page.evaluate(() => { location.hash = 'home'; });
await page.waitForTimeout(600);
await snap('B_未登录_#home');

// 再切到声音测评
await page.evaluate(() => { location.hash = 'voice'; });
await page.waitForTimeout(600);
await snap('C_未登录_#voice');

writeFileSync('D:\\CZH\\zhixian-ai\\frontend\\.stage3-blank-diag.json', JSON.stringify(out, null, 2), 'utf8');
await browser.close();
console.log('DIAG_OK cases=' + out.cases.length + ' logs=' + out.logs.length);
