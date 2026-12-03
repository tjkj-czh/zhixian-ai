import { describe, expect, it } from 'vitest'
import { createHash } from 'node:crypto'
import { execFileSync } from 'node:child_process'
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { PAGES, routes } from '../src/router'

const read = (p: string) => readFileSync(resolve(process.cwd(), p), 'utf8')
const sha = (p: string) => createHash('sha256').update(readFileSync(resolve(process.cwd(), p))).digest('hex')

/** 视觉基线哈希：public/style.css 一旦被改动，1:1 迁移即失效，必须立刻失败 */
const STYLE_SHA = '8bc09eb443e95a81b0e285c68f612e4f76e6cd4fc56e9e9bb3516a8fefaa035e'

describe('视觉基线不可变', () => {
  it('public/style.css 与基线哈希完全一致', () => {
    expect(sha('public/style.css')).toBe(STYLE_SHA)
  })

  it('index.html 仍以 link 原样引用 style.css，且保留 Vue 挂载根节点', () => {
    const html = read('index.html')
    expect(html).toContain('<link rel="stylesheet" href="/style.css?v=20261214">')
    // Vue 挂载到 #vue-root，#app 容器由 RouterView → EngineLayout 在运行时提供，
    // 保持与静态原型一致的 DOM 结构（引擎向 #app 写入 DOM，样式 1:1）。
    expect(html).toContain('<div id="vue-root"></div>')
    expect(read('src/components/EngineLayout.vue')).toContain('id="app"')
    expect(html).toContain('<dialog class="dialog" id="dialog"></dialog>')
  })

  it('admin.html 同样原样引用 style.css', () => {
    const html = read('admin.html')
    expect(html).toContain('<link rel="stylesheet" href="/style.css?v=20261214">')
    expect(html).toContain('data-default-page="admin"')
  })
})

describe('视图引擎派生一致性', () => {
  const engine = read('src/engine/prototype.js')

  // 引擎绑定的是「原型提交版本」，不是工作区里的 app.js ——
  // 其他功能会以补丁形式改写工作区 app.js 注入接线，那些代码不属于原型视图。
  const headAppJsSha = () => {
    const buf = execFileSync('git', ['-C', resolve(process.cwd(), '..'), 'show', 'HEAD:frontend/public/app.js'], {
      maxBuffer: 64 * 1024 * 1024,
    })
    return createHash('sha256').update(buf).digest('hex')
  }

  it('源 SHA 与 Git HEAD 的 public/app.js 完全对应', () => {
    expect(engine).toContain(headAppJsSha())
  })

  it('包含全部页面模板生成函数', () => {
    const required = [
      'function v2render()',
      'function v2home()',
      'function v2explore()',
      'function v2library()',
      'function v2discover()',
      'function v2playlist()',
      'function v2player(',
      'function v2searchPage()',
      'function v2profile()',
      'function v2create()',
      'function workbenchContent()',
      'const v2header=',
      'const v2sidebar=',
      'const v2cards=',
      'const v2songlist=',
      'const v2hero=',
    ]
    for (const key of required) expect(engine).toContain(key)
  })

  it('导出状态桥接接口', () => {
    expect(engine).toContain('window.__ZX_ENGINE__ = {')
    expect(engine).toContain('setUser: (u) =>')
  })
})

describe('路由与权限元信息', () => {
  it('页面数量与原型页面表一致', () => {
    expect(PAGES.length).toBe(37)
  })

  it('管理页全部要求管理员', () => {
    const adminPages = ['admin', 'users', 'models', 'agents', 'tasks', 'gpu', 'rights', 'billing', 'sys']
    for (const page of adminPages) {
      const record = routes.find((r) => r.path === '/' + page)
      expect(record, page).toBeTruthy()
      expect(record?.meta?.requiresAdmin, page).toBe(true)
      expect(record?.meta?.requiresAuth, page).toBe(true)
    }
  })

  it('声音 / 创作 / 个人页要求登录', () => {
    for (const page of ['voice', 'test', 'report', 'recommend', 'create', 'plan', 'lyrics', 'compose', 'arrange', 'sing', 'studio', 'projects', 'library', 'favorites', 'albums', 'history', 'playlist', 'profile', 'member']) {
      const record = routes.find((r) => r.path === '/' + page)
      expect(record?.meta?.requiresAuth, page).toBe(true)
      expect(record?.meta?.requiresAdmin, page).toBeFalsy()
    }
  })

  it('公共页不要求登录', () => {
    for (const page of ['home', 'explore', 'landing', 'home-compact', 'discover', 'search', 'player', 'player-night']) {
      const record = routes.find((r) => r.path === '/' + page)
      expect(record?.meta?.requiresAuth, page).toBe(false)
    }
  })
})
