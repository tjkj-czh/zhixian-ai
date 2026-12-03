import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import { http, onUnauthorized } from '../api/http'
import { clearSession, getToken, getUser, setToken, setUser } from '../api/session'
import { dialog, toast, toastTop } from './ui'
import { disposeVoiceResources } from './voiceLab'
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
 * 单一认证状态真源（P0-04/P0-05 完成）。
 *
 * 生命周期闭环：注册 → 登录（内存 Access Token + HttpOnly Refresh Cookie）
 * → 页面刷新 → /auth/refresh Cookie 恢复会话 → Access Token 过期 →
 * Axios 401 单飞自动刷新 → 继续业务 → 服务端注销（/auth/logout 撤销会话）。
 *
 * 多标签页同步：BroadcastChannel 广播登录/登出，其它标签页重新引导或清理。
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

  /* ===== 多标签页会话同步（P0-05）===== */
  let bc: BroadcastChannel | null = null
  function setupChannel() {
    try {
      bc = new BroadcastChannel('zx-auth')
      bc.onmessage = (ev) => {
        const msg = ev.data as { type: string }
        if (msg?.type === 'zx-logout') {
          clearSession()
          disposeVoiceResources()
          user.value = null
        } else if (msg?.type === 'zx-login') {
          // 其它标签页刚登录：本页通过共享 Cookie 重新引导会话
          void bootstrap(true)
        }
      }
    } catch { /* 浏览器不支持时静默降级 */ }
  }
  function broadcast(type: 'zx-login' | 'zx-logout') {
    try { bc?.postMessage({ type }) } catch { /* ignore */ }
  }

  /** 会话恢复：内存无 Token 时用 HttpOnly Refresh Cookie 换取新 Access Token */
  async function bootstrap(silent = false) {
    if (!getToken()) {
      try {
        const { data } = await http.post('/auth/refresh')
        const t = pickToken(data)
        if (!t) throw new Error('no token')
        setToken(t, data?.user ?? null)
        setUser(data?.user ?? null)
      } catch {
        user.value = null
        ready.value = true
        return
      }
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
    if (!silent) ready.value = true
  }

  async function doLogin(username: string, password: string) {
    const { data } = await http.post('/auth/login', { username, password })
    setToken(pickToken(data), data?.user ?? null)
    user.value = data?.user ?? null
    broadcast('zx-login')
    toast('欢迎回来，' + (user.value!.display_name || user.value!.username))
    return user.value
  }

  async function doRegister(username: string, password: string, email?: string) {
    const body: Record<string, unknown> = { username, password }
    if (email) body.email = email
    const { data } = await http.post('/auth/register', body)
    setToken(pickToken(data), data?.user ?? null)
    user.value = data?.user ?? null
    broadcast('zx-login')
    toast('注册成功，已自动登录')
    return user.value
  }

  async function logout() {
    try {
      // 服务端注销：撤销 Refresh 会话并清除 Cookie（P0-05 必须真实调用）
      await http.post('/auth/logout')
    } catch {
      /* 网络异常时也要清理本地态，但不得虚假提示服务端已注销成功 */
      toastTop('注销请求未送达，本地会话已清理')
    }
    clearSession()
    // P0-13：退出登录/账号切换必须回收麦克风与录音缓冲，避免资源泄漏到下一账号
    disposeVoiceResources()
    user.value = null
    broadcast('zx-logout')
    toast('已退出登录')
    if (location.hash.slice(1) !== 'home') location.hash = 'home'
  }

  /* ===== 登录弹窗（原型 zxAuthDialog 的 Vue 层移植，UI 组件为锁定的 login-modal.js） ===== */
  let authModal: { open: (m: string) => void; destroy?: () => void } | null = null

  function openAuthDialog(mode: 'login' | 'register' = 'login') {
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

  /** 会话失效提示（Axios 单飞刷新失败后的统一出口） */
  function showUnauthorized() {
    try {
      const dlg = document.getElementById('dialog') as HTMLDialogElement | null
      if (dlg?.open) dlg.close()
    } catch { /* ignore */ }
    try { (window as any).__zxAuthModal?.close?.() } catch { /* ignore */ }
    toastTop('登录已失效，请重新登录')
    // P0-13：会话失效同样要回收录音资源（用户可能正在录音时被踢下线）
    disposeVoiceResources()
    user.value = null
  }

  setupChannel()
  onUnauthorized(showUnauthorized)

  return {
    user, ready, isLoggedIn, isAdmin,
    canSee, bootstrap, doLogin, doRegister, logout,
    openAuthDialog, showUnauthorized,
  }
})
