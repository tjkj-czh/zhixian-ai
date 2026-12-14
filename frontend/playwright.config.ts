import { defineConfig, devices } from '@playwright/test'
import os from 'node:os'
import path from 'node:path'

// 每次运行使用全新临时目录，避免清空旧产物（Windows 回收站钩子对非空目录删除会失败）
const runId = process.env.ZX_E2E_RUN_ID || new Date().toISOString().replace(/[:.]/g, '-')
const artifactRoot = path.join(os.tmpdir(), 'zx-playwright', runId)
// 本机若浏览器版本与 Playwright 内置 revision 不一致，可显式指定已有可执行文件
const executablePath = process.env.ZX_CHROMIUM_PATH || undefined

export default defineConfig({
  testDir: './e2e',
  testMatch: ['smoke.spec.ts', 'voice.spec.ts', 'assistant.spec.ts', 'works.spec.ts', 'tasks.spec.ts', 'tasks.spec.ts'],
  outputDir: path.join(artifactRoot, 'results'),
  timeout: 45_000,
  expect: { timeout: 10_000 },
  fullyParallel: false,
  retries: 0,
  reporter: [
    ['list'],
    ['json', { outputFile: path.join(artifactRoot, 'report.json') }],
  ],
  use: {
    baseURL: process.env.ZX_E2E_URL || 'http://localhost:5000',
    trace: 'retain-on-failure',
    screenshot: 'only-on-failure',
    launchOptions: {
      executablePath,
      args: ['--use-fake-ui-for-media-stream', '--no-proxy-server'],
    },
  },
  projects: [
    {
      name: 'desktop',
      use: {
        ...devices['Desktop Chrome'],
        browserName: 'chromium',
        viewport: { width: 1440, height: 900 },
      },
    },
    {
      name: 'mobile',
      use: {
        ...devices['iPhone 13'],
        browserName: 'chromium',
        viewport: { width: 390, height: 844 },
      },
    },
  ],
})
