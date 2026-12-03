import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import { http } from '../api/http'
import { clearSession, getToken, getUser, setToken, setUser } from '../api/session'
import { dialog, toast, toastTop } from './ui'
import type { User } from '../types'

/** 统一后端响应字段：后端返回 token，兼容 access_token 别名 */
function pickToken(data: any): string | null {
  return data?.token ?? data?.access_token ?? null
}

/* ===== 权限矩阵：public 公开浏览 / user 需登录 / admin 需管理员（与原型 ZX_PAGE_LEVEL 一致） ===== */
const USER_PAGES = ['voice', 'test', 'report', 'recommend', 'create', 'create-chat', 'plan', 'lyrics', 'compose', 'arrange', 'sing', 'studio', 'projects', 'favorites', 'albums', 'history', 'playlist', 'profile']
const ADMIN_ONLY_PAGES = ['admin', 'users', 'models', 'agents', 'tasks', 'gpu', 'rights', 'billing', 'sys']
const PAGE_LEVEL: Record<string, 'public' | 'user' | 'admin'> = {}
USER_PAGES.forEach((p) => { PAGE_LEVEL[p] = 'user' })
ADMIN_ONLY_PAGES.forEach((p) => { PAGE_LEVEL[p] = 'admin' })
/** 个人数据类页面：未登录时连入口都不出现（原型 ZX_PERSONAL_PAGES） */
export const PERSONAL_PAGES = new Set(['favorites', 'albums', 'history', 'projects', 'playlist', 'profile'])

export const pageLevel = (p: string) => PAGE_LEVEL[p] || 'public'

/**
 * 单一认证状态真源（Pinia AuthStore）。
 *
 * 过渡期说明：登录弹窗 UI 由 public/login-modal.js 的 createZhixianAuth 提供
 * （视觉 1:1 锁定组件），认证请求与状态统一收敛到本 Store；引擎仍从同一
 * localStorage 会话读取登录态，登录/退出时双向同步（引擎退出正式链路时移除）。
 */
export const useAuthStore = defineStore('auth', () => {
  const user = ref<User | null>(getUser())
  const ready = ref(false)
  const isLoggedIn = computed(() => !!user.value)
  const isAdmin = computed(() => user.value?.role === 'admin')

  /** 页面可见性（原型 zxCanSee） */
  function canSee(p: string) {
    const l = pageLevel(p)
    return l === 'public' || (l === 'user' && isLoggedIn.value) || (l === 'admin' && isAdmin.value)
  }

  /** 引擎桥：登录/退出后同步引擎登录态（过渡期） */
  function syncEngine() {
    const engine = (window as any).__ZX_ENGINE__
    if (engine && typeof engine.setUser === 'function') engine.setUser(user.value)
  }

  async function bootstrap() {
    if (!getToken()) {
      user.value = null
      ready.value = true
      return
    }
    try {
      const { data } = await http.get('/auth/me')
      user.value = data?.user ?? null
      setUser(user.value)
    } catch {
      user.value = null
      clearSession()
    } finally {
      ready.value = true
    }
  }

  async function doLogin(username: string, password: string) {
    const { data } = await http.post('/auth/login', { username, password })
    setToken(pickToken(data), data?.user ?? null)
    user.value = data?.user ?? null
    syncEngine()
    toast('欢迎回来，' + (user.value!.display_name || user.value!.username))
    return user.value
  }

  async function doRegister(username: string, password: string, email?: string) {
    const body: Record<string, unknown> = { username, password }
    if (email) body.email = email
    const { data } = await http.post('/auth/register', body)
    setToken(pickToken(data), data?.user ?? null)
    user.value = data?.user ?? null
    syncEngine()
    toast('注册成功，已自动登录')
    return user.value
  }

  async function logout() {
    try {
      await http.post('/auth/logout')
    } catch {
      /* 退出失败也要清本地态 */
    }
    clearSession()
    user.value = null
    syncEngine()
    toast('已退出登录')
    if (location.hash.slice(1) !== 'home') location.hash = 'home'
  }

  /* ===== 登录弹窗（原型 zxAuthDialog 的 Vue 层移植，UI 组件为锁定的 login-modal.js） ===== */
  let authModal: { open: (m: string) => void; destroy?: () => void } | null = null

  function openAuthDialog(mode: 'login' | 'register' = 'login') {
    const creator = (window as any).createZhixianAuth
    if (typeof creator === 'function') {
      try { if (authModal?.destroy) authModal.destroy() } catch {}
      const modal = creator({
        onLogin: async ({ username, password }: { username: string; password: string }) => {
          await doLogin(username, password)
        },
        onRegister: async ({ username, password, email }: { username: string; password: string; email?: string }) => {
          await doRegister(username, password, email)
        },
      })
      authModal = modal
      ;(window as any).__zxAuthModal = modal
      modal.open(mode === 'login' ? 'login' : 'register')
      return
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

  /** 会话失效提示（原型 zxOnUnauthorized 的 Vue 层部分；引擎页面走引擎内部实现） */
  function onUnauthorized() {
    try {
      const dlg = document.getElementById('dialog') as HTMLDialogElement | null
      if (dlg?.open) dlg.close()
    } catch {}
    try { (window as any).__zxAuthModal?.close?.() } catch {}
    toastTop('登录已失效，请重新登录')
  }

  return {
    user, ready, isLoggedIn, isAdmin,
    canSee, bootstrap, doLogin, doRegister, logout,
    openAuthDialog, onUnauthorized,
  }
})
