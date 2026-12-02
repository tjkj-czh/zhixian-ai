import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import { http } from '../api/http'
import type { User } from '../types'

export const useAuthStore = defineStore('auth', () => {
  const user = ref<User | null>(null)
  const ready = ref(false)
  const isLoggedIn = computed(() => !!user.value)
  const isAdmin = computed(() => user.value?.role === 'admin')

  /** 用真实后端恢复会话；失败即视为未登录，不保留任何本地角色缓存 */
  async function bootstrap() {
    try {
      const { data } = await http.get('/auth/me')
      user.value = data?.user ?? null
    } catch {
      user.value = null
    } finally {
      ready.value = true
    }
  }

  async function login(username: string, password: string) {
    const { data } = await http.post('/auth/login', { username, password })
    if (data?.access_token) localStorage.setItem('zx-token', data.access_token)
    user.value = data?.user ?? null
    return user.value
  }

  async function logout() {
    try {
      await http.post('/auth/logout')
    } catch {
      /* 退出失败也要清本地态 */
    }
    localStorage.removeItem('zx-token')
    localStorage.removeItem('zx-user')
    user.value = null
  }

  return { user, ready, isLoggedIn, isAdmin, bootstrap, login, logout }
})
