// 第三阶段声音实验室端到端测试配置。
// 使用独立文件名，避免与并行任务默认的 playwright.config.* 冲突。
//
// 本地：先启动后端 5000 与 vite dev 5180（或让 webServer 自动拉起），
//   npx playwright test --config playwright.stage3.config.mjs
// CI：ZX_BACKEND_CMD / ZX_BACKEND_CWD 由 workflow 注入。

import { defineConfig } from '@playwright/test';

const BACKEND = 'http://127.0.0.1:5000';
const WEB = 'http://127.0.0.1:5180';

// 本机已安装 chromium_headless_shell-1248；当前 @playwright/test 期望 1255。
// 本地复用已有浏览器避免联网下载；CI 走 playwright install 安装的匹配版本。
const localExe = (process.platform === 'win32' && !process.env.CI && process.env.LOCALAPPDATA)
  ? `${process.env.LOCALAPPDATA}\\ms-playwright\\chromium_headless_shell-1248\\chrome-headless-shell-win64\\chrome-headless-shell.exe`
  : undefined;

export default defineConfig({
  testDir: './tests/e2e',
  testMatch: '**/*.spec.mjs',
  // 每次运行写入全新目录，避免清理旧目录触发沙箱回收站限制
  outputDir: `./.pw-out/run-${Date.now()}`,
  fullyParallel: false,
  workers: 1,
  timeout: 45_000,
  expect: { timeout: 15_000 },
  reporter: [['list'], ['json', { outputFile: './playwright-results/last-run.json' }]],
  use: {
    baseURL: WEB,
    trace: 'retain-on-failure',
    screenshot: 'only-on-failure',
    launchOptions: {
      ...(localExe ? { executablePath: localExe } : {}),
      // 浏览器虚拟麦克风：不需要真实硬件即可验证录音/取消/权限流程
      args: [
        '--use-fake-ui-for-media-stream',
        '--use-fake-device-for-media-stream',
        '--autoplay-policy=no-user-gesture-required',
      ],
    },
  },
  webServer: [
    {
      command: process.env.ZX_BACKEND_CMD
        || 'python -m uvicorn app.main:app --host 127.0.0.1 --port 5000 --log-level warning',
      cwd: process.env.ZX_BACKEND_CWD || '../backend',
      url: BACKEND + '/api/health',
      reuseExistingServer: !process.env.CI,
      timeout: 120_000,
    },
    {
      // dev server 的 vite.config.ts 已配置 /api -> 127.0.0.1:5000 代理
      command: 'node node_modules/vite/bin/vite.js --port 5180 --strictPort',
      url: WEB + '/voice-lab.html',
      reuseExistingServer: !process.env.CI,
      timeout: 60_000,
    },
  ],
});
