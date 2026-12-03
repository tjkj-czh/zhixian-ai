import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import { http } from '../api/http'
import { clearSession, getToken, getUser, setToken, setUser } from '../api/session'
import type { User } from '../types'

/** 统一后端响应字段：后端返回 token，兼容 access_token 别名 */
function pickToken(data: any): string | null {
  return data?.token ?? data?.access_token ?? null
}

/**
 * 单一认证状态真源（Pinia AuthStore）。
 *
 * 会话令牌与用户身份统一由 api/session 模块管理；不在这里直接读写
 * localStorage。刷新会话由 HttpOnly Refresh Cookie 恢复（后端 /auth/me），
 * 前端角色/菜单仅用于展示，真实授权由后端统一认证依赖完成。
 */
export const useAuthStore = defineStore('auth', () => {
  const user = ref<User | null>(getUser())
  const ready = ref(false)
  const isLoggedIn = computed(() => !!user.value)
  const isAdmin = computed(() => user.value?.role === 'admin')

  /**
   * 用真实后端恢复会话；失败即视为未登录，不保留任何本地角色缓存。
   *
   * 无本地 Access Token 时必须跳过 /auth/me：未登录探测注定返回 401，
   * 其响应若迟到至用户登录成功之后到达，401 拦截器会 clearSession()
   * 把刚写入的会话清掉，表现为「登录成功却提示登录已失效」的竞态。
   * 引擎侧 zxBootstrapAuth() 同样以「无 token 即返回」为准，保持一致。
   */
  async function bootstrap() {
    if (!getToken()) {
      user.value = null
      ready.value = true
      return
    }
    try {
      const { data } = await http.get('/auth/me')
      const next = data?.user ?? null
      user.value = next
      setUser(next) // 同步用户身份到单一真源，不影响 token（由引擎兼容层持有）
    } catch {
      user.value = null
      clearSession()
    } finally {
      ready.value = true
    }
  }

  async function login(username: string, password: string) {
    const { data } = await http.post('/auth/login', { username, password })
    const token = pickToken(data)
    setToken(token, data?.user ?? null)
    user.value = data?.user ?? null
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
  }

  return { user, ready, isLoggedIn, isAdmin, bootstrap, login, logout }
})
