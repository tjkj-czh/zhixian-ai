import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import {
  acceptAuth, announceSession, authHttp, onSessionNotice, onUnauthorized, refreshCookie,
} from '../api/http'
import { clearSession, getToken, isCurrent, sessionUser, snapshot, withSessionCookie } from '../api/session'
import { dialog, toast, toastTop } from './ui'
import type { AuthResult } from '../types'

/* ===== 权限矩阵：public 公开浏览 / user 需登录 / admin 需管理员（与原型 ZX_PAGE_LEVEL 一致） ===== */
const USER_PAGES = ['voice', 'test', 'report', 'recommend', 'create', 'create-chat', 'plan', 'lyrics', 'compose', 'arrange', 'sing', 'studio', 'projects', 'favorites', 'albums', 'history', 'playlist', 'profile']
const ADMIN_ONLY_PAGES = ['admin', 'users', 'models', 'agents', 'tasks', 'gpu', 'rights', 'billing', 'sys']
const PAGE_LEVEL: Record<string, 'public' | 'user' | 'admin'> = {}
USER_PAGES.forEach((p) => { PAGE_LEVEL[p] = 'user' })
ADMIN_ONLY_PAGES.forEach((p) => { PAGE_LEVEL[p] = 'admin' })
/** 个人数据类页面：未登录时连入口都不出现（原型 ZX_PERSONAL_PAGES） */
export const PERSONAL_PAGES = new Set(['favorites', 'albums', 'history', 'projects', 'playlist', 'profile'])

export const pageLevel = (p: string) => PAGE_LEVEL[p] || 'public'

export const useAuthStore = defineStore('auth', () => {
  const user = sessionUser
  const ready = ref(false)
  const isLoggedIn = computed(() => Boolean(user.value))
  const isAdmin = computed(() => user.value?.role === 'admin')

  function canSee(p: string) {
    const level = pageLevel(p)
    return level === 'public' || (level === 'user' && isLoggedIn.value) || (level === 'admin' && isAdmin.value)
  }

  let boot: Promise<void> | undefined
  function bootstrap() {
    if (boot) return boot
    const initial = snapshot()
    boot = withSessionCookie(async () => {
      if (!isCurrent(initial) || getToken()) return
      try {
        const data = await refreshCookie()
        if (isCurrent(initial)) acceptAuth(data)
      } catch { /* A visitor without a valid cookie remains signed out. */ }
    }).finally(() => { ready.value = true })
    return boot
  }

  function signIn(route: 'login' | 'register', body: object) {
    return withSessionCookie(async () => {
      const { data } = await authHttp.post<AuthResult>('/auth/' + route, body)
      acceptAuth(data)
      announceSession({ type: 'login', data })
      return data.user
    })
  }

  async function doLogin(username: string, password: string) {
    const signedIn = await signIn('login', { username, password })
    toast('欢迎回来，' + (signedIn.display_name || signedIn.username))
    return signedIn
  }

  async function doRegister(username: string, password: string, email?: string) {
    const signedIn = await signIn('register', { username, password, email: email || undefined })
    toast('注册成功，已自动登录')
    return signedIn
  }

  async function logout() {
    const previous = snapshot()
    const access = getToken()
    clearSession()
    if (previous.sessionId) announceSession({ type: 'logout', sessionId: previous.sessionId })
    if (location.hash.slice(1) !== 'home') location.hash = 'home'
    if (!previous.sessionId) return
    try {
      await withSessionCookie(() => authHttp.post('/auth/logout', null, { headers: {
        'X-ZX-Session': previous.sessionId,
        ...(access ? { Authorization: 'Bearer ' + access } : {}),
      } }))
      if (!isLoggedIn.value) toast('已退出登录')
    } catch {
      if (!isLoggedIn.value) toastTop('服务端注销未确认，本地会话已清理')
    }
  }

  /* ===== 登录弹窗（原型 zxAuthDialog 的 Vue 层移植，UI 组件为锁定的 login-modal.js） ===== */
  let authModal: { open: (m: string) => void; element: HTMLDialogElement; destroy: () => void } | null = null

  function openAuthDialog(mode: 'login' | 'register' = 'login') {
    if (authModal?.element.open) return authModal.element
    const creator = (window as any).createZhixianAuth
    if (typeof creator === 'function') {
      try { if (authModal?.destroy) authModal.destroy() } catch { /* ignore */ }
      const modal = creator({
        onLogin: async ({ username, password }: { username: string; password: string }) => {
          await doLogin(username, password)
        },
        onRegister: async ({ username, password, email }: { username: string; password: string; email?: string }) => {
          await doRegister(username, password, email)
        },
      })
      authModal = modal
      modal.open(mode === 'login' ? 'login' : 'register')
      return modal.element
    }
    // 回退：组件脚本未就绪（与原型回退表单逐字一致）
    const isLogin = mode === 'login'
    dialog(isLogin ? '登录知弦' : '注册知弦', `<form id="zxAuthForm" data-mode="${mode}">
  <div class="field"><label>用户名</label><input name="username" required minlength="2" maxlength="64" autocomplete="username" placeholder="2–64 个字符"></div>
  ${isLogin ? '' : '<div class="field"><label>邮箱（可选）</label><input name="email" type="email" autocomplete="email" placeholder="用于找回账号"></div>'}
  <div class="field"><label>密码</label><input name="password" type="password" required minlength="6" autocomplete="${isLogin ? 'current-password' : 'new-password'}" placeholder="至少 6 位"></div>
  ${isLogin ? '' : '<div class="field"><label>确认密码</label><input name="password2" type="password" required minlength="6" autocomplete="new-password" placeholder="再输入一次"></div>'}
  <div class="notice" id="zxAuthErr" hidden></div>
  <div class="row between" style="margin-top:1.1em">
    <button type="button" class="ghost" data-action="auth-switch" data-mode="${isLogin ? 'register' : 'login'}">${isLogin ? '没有账号？去注册' : '已有账号？去登录'}</button>
    <button type="submit" class="primary">${isLogin ? '登录' : '注册并登录'}</button>
  </div></form>`)
  }

  function showUnauthorized() {
    const dlg = document.getElementById('dialog') as HTMLDialogElement | null
    if (dlg?.open) dlg.close()
    authModal?.destroy?.()
    authModal = null
    toastTop('登录已失效，请重新登录')
  }

  const loggedOut = new Set<string>()
  onSessionNotice((message) => {
    const current = snapshot()
    if (message.type === 'logout') {
      loggedOut.add(message.sessionId)
      if (current.sessionId === message.sessionId) clearSession()
    } else if (message.type === 'login') {
      if (!loggedOut.has(message.data.session_id)) acceptAuth(message.data)
    }
  })
  onUnauthorized(showUnauthorized)

  return { user, ready, isLoggedIn, isAdmin, canSee, bootstrap, doLogin, doRegister, logout, openAuthDialog, showUnauthorized }
})
