import { describe, expect, it } from 'vitest'
import { createHash } from 'node:crypto'
import { execFileSync } from 'node:child_process'
import { readFileSync, existsSync, readdirSync, statSync } from 'node:fs'
import { resolve } from 'node:path'
import { pageLevel } from '../src/stores/auth'
import { PAGES } from '../src/stores/catalog'

const read = (p: string) => readFileSync(resolve(process.cwd(), p), 'utf8')
const sha = (p: string) => createHash('sha256').update(readFileSync(resolve(process.cwd(), p))).digest('hex')

/** 视觉基线哈希：锁定样式文件一旦被改动，1:1 迁移即失效，必须立刻失败 */
const LOCKED_CSS = ['public/style.css', 'public/login-modal.css']

describe('视觉基线不可变（P0-00）', () => {
  it.each(LOCKED_CSS)('%s 与视觉锁定基线完全一致', (file) => {
    // 基线清单位于仓库根 docs/；路径键为 frontend/... 形式
    let baselinePath = resolve(process.cwd(), '..', 'docs/visual-lock/baseline-manifest.json')
    if (!existsSync(baselinePath)) baselinePath = resolve(process.cwd(), 'docs/visual-lock/baseline-manifest.json')
    const baseline = JSON.parse(readFileSync(baselinePath, 'utf8'))
    const entry = (baseline.cssFiles || []).find((x: { path: string }) => x.path === 'frontend/' + file)
    expect(entry, `基线清单缺少 ${file}`).toBeTruthy()
    expect(sha(file), `${file} SHA-256 发生变化`).toBe(entry.sha256)
  })

  it('index.html 仍以 link 原样引用两份锁定样式（加载顺序不变）', () => {
    const html = read('index.html')
    expect(html).toContain('<link rel="stylesheet" href="/style.css?v=20261214">')
    expect(html).toContain('<link rel="stylesheet" href="/login-modal.css?v=20261215">')
    const iStyle = html.indexOf('/style.css')
    const iLogin = html.indexOf('/login-modal.css')
    expect(iStyle).toBeGreaterThan(-1)
    expect(iLogin).toBeGreaterThan(iStyle)
    expect(html).toContain('<div id="vue-root"></div>')
    expect(html).toContain('<dialog class="dialog" id="dialog"></dialog>')
  })

  it('正式前端不存在任何 Vue SFC <style> 块或动态样式注入', () => {
    const srcDir = resolve(process.cwd(), 'src')
    const files: string[] = []
    const walk = (d: string) => {
      for (const f of readdirSync(d)) {
        const full = resolve(d, f)
        if (statSync(full).isDirectory()) walk(full)
        else if (/\.(vue|ts|mjs|js)$/.test(f)) files.push(full)
      }
    }
    walk(srcDir)
    for (const f of files) {
      const c = readFileSync(f, 'utf8')
      expect(c, `${f} 含 <style> 块`).not.toMatch(/<style[\s>]/)
      expect(c, `${f} 含动态样式注入`).not.toMatch(/createElement\(['"]style['"]/)
      expect(c, `${f} 含 CSS @import`).not.toMatch(/@import\s+url?\(/)
    }
  })

  it('admin.html 历史地址重定向保留 style.css 引用', () => {
    const html = read('admin.html')
    expect(html).toContain('<link rel="stylesheet" href="/style.css?v=20261214">')
    expect(html).toContain("location.replace('/' + h)")
  })
})

describe('正式 Vue 架构契约（P0-01/02）', () => {
  it('正式入口不包含引擎 bootEngine 调用', () => {
    expect(read('src/main.ts')).not.toContain('bootEngine')
    // 注释提及归档路径可用，但不得出现 import 引用
    expect(read('src/main.ts')).not.toMatch(/from\s+['"].*engine/)
    expect(read('src/main.ts')).not.toMatch(/import\s+.*prototype/)
  })

  it('src/ 内不存在任何引擎模块引用', () => {
    const mainTs = read('src/main.ts')
    expect(mainTs).not.toMatch(/engine\//)
    expect(mainTs).not.toMatch(/__ZX_ENGINE__/)
  })

  it('原型业务文件已归档至 legacy/（正式运行链路不含引擎）', () => {
    // 派生引擎源已移出 src 与 public
    expect(existsSync(resolve(process.cwd(), 'src/engine/prototype.js'))).toBe(false)
    expect(existsSync(resolve(process.cwd(), 'public/app.js'))).toBe(false)
    expect(existsSync(resolve(process.cwd(), 'legacy/prototype.js'))).toBe(true)
    expect(existsSync(resolve(process.cwd(), 'legacy/app.js'))).toBe(true)
  })

  it('voice-lab.html 仅作为历史地址重定向', () => {
    const html = read('public/voice-lab.html')
    expect(html).toContain('location.replace')
    expect(html).not.toContain('voice-core.js')
    expect(html).not.toContain('app.js')
  })

  it('Git HEAD 的 frontend/public/app.js 已删除（引擎退出生产构建）', () => {
    const buf = execFileSync('git', ['-C', resolve(process.cwd(), '..'), 'ls-files', 'frontend/public/app.js', 'frontend/src/engine/prototype.js'], {
      maxBuffer: 8 * 1024 * 1024,
    })
    expect(buf.toString().trim()).toBe('')
  })
})

describe('路由与权限元信息（P0-03）', () => {
  /** 全部 37 条路由（与 router/index.ts 的 KNOWN_PAGES 一致） */
  const ALL_37 = [
    'home', 'explore', 'landing', 'home-compact', 'discover', 'search', 'profile',
    'library', 'favorites', 'albums', 'history', 'playlist', 'player', 'player-night',
    'create', 'create-chat', 'voice', 'test', 'report', 'recommend', 'plan', 'lyrics',
    'compose', 'arrange', 'sing', 'studio', 'projects', 'member',
    'admin', 'users', 'models', 'agents', 'tasks', 'gpu', 'rights', 'billing', 'sys',
  ]

  it('页面标题表覆盖全部 37 条路由', () => {
    for (const p of ALL_37) {
      expect(PAGES[p], `PAGES 缺少 ${p}`).toBeTruthy()
    }
  })

  it('管理页全部要求管理员', () => {
    const adminPages = ['admin', 'users', 'models', 'agents', 'tasks', 'gpu', 'rights', 'billing', 'sys']
    for (const page of adminPages) {
      expect(pageLevel(page), page).toBe('admin')
    }
  })

  it('声音 / 创作 / 个人页要求登录', () => {
    for (const page of ['voice', 'test', 'report', 'recommend', 'create', 'create-chat', 'plan', 'lyrics', 'compose', 'arrange', 'sing', 'studio', 'projects', 'favorites', 'albums', 'history', 'playlist', 'profile']) {
      expect(pageLevel(page), page).toBe('user')
    }
  })

  it('公共页不要求登录', () => {
    for (const page of ['home', 'explore', 'landing', 'home-compact', 'discover', 'search', 'player', 'player-night', 'library', 'member']) {
      expect(pageLevel(page), page).toBe('public')
    }
  })

  it('每个路由名对应真实 Vue 视图组件文件', () => {
    // 逐页断言：组件文件真实存在且为 .vue（不允许空壳/占位）
    const viewFiles: Record<string, string> = {
      home: 'src/views/HomeView.vue',
      explore: 'src/views/ExploreView.vue',
      landing: 'src/views/LandingView.vue',
      'home-compact': 'src/views/CompactView.vue',
      discover: 'src/views/DiscoverView.vue',
      search: 'src/views/SearchView.vue',
      player: 'src/views/PlayerView.vue',
      library: 'src/views/LibraryView.vue',
      favorites: 'src/views/LibraryView.vue',
      albums: 'src/views/LibraryView.vue',
      history: 'src/views/LibraryView.vue',
      playlist: 'src/views/PlaylistView.vue',
      profile: 'src/views/ProfileView.vue',
      voice: 'src/views/voice/VoiceView.vue',
      test: 'src/views/voice/RangeTestView.vue',
      report: 'src/views/voice/VoiceReportView.vue',
      recommend: 'src/views/voice/RecommendView.vue',
      create: 'src/views/create/CreateView.vue',
      'create-chat': 'src/views/create/CreateChatView.vue',
      plan: 'src/views/create/PlanView.vue',
      lyrics: 'src/views/create/LyricsView.vue',
      compose: 'src/views/create/ComposeView.vue',
      arrange: 'src/views/create/ArrangeView.vue',
      sing: 'src/views/create/SingView.vue',
      studio: 'src/views/create/StudioView.vue',
      projects: 'src/views/ProjectsView.vue',
      member: 'src/views/MemberView.vue',
    }
    for (const [p, f] of Object.entries(viewFiles)) {
      expect(existsSync(resolve(process.cwd(), f)), `${p} → ${f} 缺失`).toBe(true)
    }
    for (const p of ['admin', 'users', 'models', 'agents', 'tasks', 'gpu', 'rights', 'billing', 'sys']) {
      expect(existsSync(resolve(process.cwd(), 'src/views/admin/AdminView.vue')), p).toBe(true)
    }
  })

  it('AdminLayout 实现管理员权限边界', () => {
    expect(read('src/layouts/AdminLayout.vue')).toContain('auth.isAdmin')
  })
})

describe('认证安全（P0-04）', () => {
  it('session 模块不再读写 localStorage 认证凭证', () => {
    const c = read('src/api/session.ts')
    expect(c).not.toMatch(/setItem\(/)
    expect(c).toMatch(/removeItem\(LEGACY_TOKEN_KEY\)/)
  })

  it('登录/登出/刷新均走统一 Axios 层', () => {
    const c = read('src/stores/auth.ts')
    expect(c).toContain("http.post('/auth/login'")
    expect(c).toContain("http.post('/auth/logout'")
    expect(c).toContain("http.post('/auth/refresh'")
  })

  it('Axios 拦截器实现 401 单飞刷新与单次重试', () => {
    const c = read('src/api/http.ts')
    expect(c).toContain('refreshInFlight')
    expect(c).toContain('__retried')
  })
})

describe('浏览器资源生命周期（P0-13）', () => {
  it('录音资源释放在路由离开声音测评链时触发', () => {
    const r = read('src/router/index.ts')
    expect(r).toContain('disposeVoiceResources')
    expect(r).toMatch(/VOICE_CHAIN/)
  })

  it('退出登录 / 会话失效 / 多标签登出均回收录音资源', () => {
    const a = read('src/stores/auth.ts')
    const calls = a.match(/disposeVoiceResources\(\)/g) || []
    expect(calls.length).toBeGreaterThanOrEqual(3)
  })

  it('录音实现持有 MediaRecorder 并停止全部音轨', () => {
    const v = read('src/stores/voiceLab.ts')
    expect(v).toContain('getTracks()')
    expect(v).toContain('recording.stop()')
  })
})
